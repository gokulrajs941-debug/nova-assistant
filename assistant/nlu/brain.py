"""Nova's "brain": a small language model running on my own GPU (16_ai_brain.ipynb).

The trained intent model is still the fast first pass (a few ms). The brain only gets the things it
isn't sure about, and chat:
    - a command said in a way it was never trained on ("my screen is way too bright")
      -> the brain rewrites it as a plain command Nova knows ("brightness 40") and the normal
         intent + slots + action path runs it
    - questions and chat ("why is the sky blue?", "how are you?") -> the brain answers itself

Model: IBM Granite 4.1 3B instruct, Apache 2.0 (fine for selling in the Store), 4-bit on the GPU.
Everything runs offline. It loads the first time it's needed and unloads after a few idle minutes,
so the GPU (and the battery) aren't busy all day for nothing.

    brain = Brain()
    kind, text = brain.ask("my screen is way too bright")   # ("do", "set the brightness to 40")
    kind, text = brain.ask("why is the sky blue")            # ("say", "Sunlight hits the air ...")
"""
import re
import time
import threading

from assistant import config

MODEL = getattr(config, "BRAIN_MODEL", "ibm-granite/granite-4.1-3b")
IDLE_UNLOAD = getattr(config, "BRAIN_IDLE_MIN", 10) * 60      # seconds
NEED_GB = 2.5           # free GPU memory needed to load it (4-bit 3B uses ~2.2 GB)

# what Nova can do, one plain example each - the brain rewrites requests into lines like these
CAN_DO = """\
open an app: open chrome / close an app: close notepad / open a folder: open downloads
open a website: open amazon / google search: search google for python tips / youtube: search youtube for lofi music
play music: play a r rahman / pause, next song: pause the music / volume: set the volume to 30
brightness: set the brightness to 40 / dark mode: turn on dark mode / wifi or bluetooth: turn off bluetooth
screenshot: take a screenshot / lock the pc: lock the pc / shut down or restart: shut down the pc
empty the recycle bin: empty the bin / pc status: how much battery and ram / internet speed: test the internet speed
time or date: what time is it / timer: set a timer for 5 minutes / alarm: set an alarm for 7 am
reminder: remind me to call mom at 6 pm / to do list: add buy milk to my to do list / notes: make a note the wifi password is on the router
read notes: read my notes / calendar: what's on my calendar today / weather: weather in london
news: top headlines / sports score: india cricket score / stock price: apple stock price
currency: convert 100 pounds to rupees / calculator: what's 25 times 17 / define a word: define resilient
translate: say thank you in tamil / wikipedia: tell me about mahatma gandhi / recipe: how to make pancakes
directions: directions to manchester / find a file: find my resume / type text: type hello world
email: email priya / whatsapp: message dad on whatsapp / window: snap the window to the left
wallpaper: change the wallpaper / random: flip a coin / face: who am i / face lock: turn on face lock"""

SYSTEM = f"""You are Nova, a friendly voice assistant on Gokul's Windows PC. You are talking to Gokul (the owner). Your answers are spoken out loud.

Things Nova can do on the PC (task: example):
{CAN_DO}

Reply with exactly ONE line, in one of these two forms:
DO: <the request rewritten as one short plain command like the examples>
SAY: <your spoken answer, at most 2 short sentences, no lists, no markdown>

A DO line is ONE task only - if they ask for two, pick the main one.
Use DO when the person wants one of the PC tasks above, even if they said it in a strange way.
Use SAY for chat, questions, facts, advice, or anything the PC tasks can't do.
If they want something done on this PC (apps, sound, screen, files, music...), ALWAYS use DO - never
tell them how to do it themselves. Never pretend you did a PC task in a SAY line. If you don't know something current (today's news,
prices, scores), use the matching DO task instead of guessing."""


# a few worked examples - small models follow examples much better than rules
EXAMPLES = [
    ("i can barely hear you", "DO: turn the volume up"),
    ("the screen is so dark", "DO: turn the brightness up"),
    ("open chrome and search for cats", "DO: search google for cats"),
    ("fire up photoshop", "DO: open photoshop"),
    ("do i need an umbrella in paris today", "DO: weather in paris"),
    ("what's the capital of australia", "SAY: Canberra."),
    ("i'm feeling a bit tired", "SAY: Maybe take a short break and drink some water. Want me to set a timer for ten minutes?"),
    ("whats happening in the world", "DO: top headlines"),
]


class Brain:
    def __init__(self, model=MODEL, idle_unload=IDLE_UNLOAD, log=print):
        self.name = model
        self.idle_unload = idle_unload
        self.log = log
        self.model = self.tok = None
        self.lock = threading.Lock()
        self.last_used = 0.0
        self.history = []            # last few (user, nova) turns, so follow-ups make sense
        self.last_time = 0.0
        self.watcher = None

    # ---- load / unload ----
    def can_load(self):
        import torch
        if not torch.cuda.is_available():
            return False, "no GPU"
        free = torch.cuda.mem_get_info()[0] / 2**30
        return free >= NEED_GB, f"the graphics card only has {free:.1f} GB free - close other notebooks or games"

    def load(self):
        if self.model is not None:
            return True
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
        from assistant.paths import local_llm
        from assistant.paths import FROZEN
        if FROZEN and local_llm(self.name) == self.name:
            self.log("      (brain not in this install - skipped, no surprise 7 GB download)")
            return False
        ok, why = self.can_load()
        if not ok:
            self.log(f"      (brain not loaded: {why})")
            return False
        t = time.time()
        path = local_llm(self.name)
        self.tok = AutoTokenizer.from_pretrained(path)
        q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
        try:
            self.model = AutoModelForCausalLM.from_pretrained(path, quantization_config=q, device_map="cuda",
                                                              dtype=torch.float16).eval()
        except (OSError, MemoryError, RuntimeError) as e:
            # 11 Dec: "paging file is too small" (os error 1455) - RAM was full of other notebooks' kernels
            # and C: had no room left to grow the paging file. Don't crash Nova, just carry on without the brain.
            import gc
            self.model = None
            gc.collect()
            torch.cuda.empty_cache()
            low_ram = "1455" in str(e) or isinstance(e, MemoryError) or "paging file" in str(e)
            self.why = ("not enough free memory (RAM) - close other notebooks or apps" if low_ram
                        else f"{type(e).__name__}: {str(e)[:120]}")
            self.log(f"      (brain not loaded: {self.why})")
            return False
        self.log(f"      (brain loaded in {time.time() - t:.1f} s, "
                 f"{torch.cuda.memory_allocated() / 2**30:.1f} GB on the GPU in this process)")
        if self.idle_unload and self.watcher is None:
            self.watcher = threading.Thread(target=self.watch, daemon=True)
            self.watcher.start()
        return True

    def unload(self):
        import torch
        with self.lock:
            if self.model is None:
                return
            self.model = self.tok = None
            import gc
            gc.collect()
            torch.cuda.empty_cache()
        self.log("      (brain unloaded - idle)")

    def watch(self):
        while True:
            time.sleep(30)
            if self.model is not None and time.time() - self.last_used > self.idle_unload:
                self.unload()

    # ---- thinking ----
    def generate(self, messages, max_new_tokens=80):
        import torch
        ids = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                           return_dict=True).to(self.model.device)
        with torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=max_new_tokens, do_sample=False,
                                      pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()

    def plan(self, goal, prompt):
        """a goal ("get my pc ready for study") -> a few plain commands. [] when it can't run"""
        with self.lock:
            if not self.load():
                return []
            self.last_used = time.time()
            msgs = [{"role": "system", "content": prompt},
                    {"role": "user", "content": "get my pc ready for a meeting"},
                    {"role": "assistant", "content": "DO: open teams\nDO: turn the volume up\nDO: turn on do not disturb"},
                    {"role": "user", "content": goal}]
            t = time.time()
            raw = self.generate(msgs, max_new_tokens=90)
            self.last_time = time.time() - t
        return plan_lines(raw)

    def ask(self, text, options=""):
        """-> ("do", plain command) | ("say", answer) | (None, why) when it can't run
        options: a few more task examples that might fit (the plugin finder's closest guesses)"""
        with self.lock:
            if not self.load():
                return None, getattr(self, "why", "no room on the GPU")
            self.last_used = time.time()
            from assistant.core.users import me_name
            system = SYSTEM.replace("Gokul", me_name("the user"))      # whoever is logged in (Store version)
            if options:
                system += "\n\nMore PC tasks that might fit this request (DO with one of these lines, changing the details if needed):\n" + options
            msgs = [{"role": "system", "content": system}]
            for user, nova in EXAMPLES:
                msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": nova}]
            for user, nova in self.history[-3:]:
                msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": nova}]
            msgs.append({"role": "user", "content": text})
            t = time.time()
            raw = self.generate(msgs)
            self.last_time = time.time() - t
            self.last_used = time.time()
        kind, out = parse(raw)
        self.history = (self.history + [(text, f"{kind.upper()}: {out}")])[-3:]
        return kind, out


def plan_lines(raw):
    """the model's plan -> commands. Takes "DO: x" lines, and plain "1. x" lines too (small models drift)"""
    out = []
    for line in raw.splitlines():
        line = re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", line.strip())
        m = re.match(r"^(DO\s*:)?\s*(.+)$", line, re.I)
        if m and m.group(2) and not re.match(r"^(SAY|here|plan|sure)\b", m.group(2), re.I):
            out.append(m.group(2).strip().strip('"').rstrip("."))
    return out[:6]


def parse(raw):
    """the model's line -> ("do" | "say", text). Anything odd counts as a spoken answer."""
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    m = re.match(r"^(DO|SAY)\s*:\s*(.+)$", lines[0], re.I) if lines else None
    if m and m.group(1).upper() == "DO":
        return "do", m.group(2).strip().strip('"')
    if m:      # a spoken answer can run over a few lines (a short poem) - keep up to 4, stop at the next tag
        rest = [m.group(2)] + [l for l in lines[1:4] if not re.match(r"^(DO|SAY)\s*:", l, re.I)]
        return "say", " ".join(rest).strip('"')
    text = re.sub(r"[*#`]", "", raw).strip()
    first = re.split(r"(?<=[.!?])\s+", text)
    return "say", " ".join(first[:2]) if text else "Sorry, I'm not sure."
