"""Nova's "brain": a small language model running on my own GPU (16_ai_brain.ipynb).

The trained intent model is still the fast first pass (a few ms). The brain only gets the things it
isn't sure about, and chat:
    - a command said in a way it was never trained on ("my screen is way too bright")
      -> the brain rewrites it as a plain command Nova knows ("brightness 40") and the normal
         intent + slots + action path runs it
    - questions and chat ("why is the sky blue?", "how are you?") -> the brain answers itself

Model: Qwen3.5 9B, Apache 2.0 (fine for selling in the Store), 4-bit on the GPU. Up from Granite 4.1 3B
on 19 Dec - Gokul wanted a much bigger brain. Granite stays as the backup if the 9B can't load.
The 9B can also "think" (reason step by step before answering) - that's slow, so only for hard questions.
And it can look things up (Wikipedia + news) when it doesn't know something recent.
It loads the first time it's needed and unloads after a few idle minutes,
so the GPU (and the battery) aren't busy all day for nothing.

    brain = Brain()
    kind, text = brain.ask("my screen is way too bright")   # ("do", "set the brightness to 40")
    kind, text = brain.ask("why is the sky blue")            # ("say", "Sunlight hits the air ...")
"""
import re
import time
import threading

from assistant import config

MODEL = getattr(config, "BRAIN_MODEL", "Qwen/Qwen3.5-9B")
BACKUP = getattr(config, "BRAIN_BACKUP", "ibm-granite/granite-4.1-3b")
IDLE_UNLOAD = getattr(config, "BRAIN_IDLE_MIN", 10) * 60      # seconds

# free GPU memory each one needs. 9B in 4-bit: ~3.4 GB of layers + 0.5 GB lm_head (4-bit too) + room
# to work. Its embedding table (248k words x 4096 = 2 GB in fp16) stays in RAM, a lookup is cheap on the CPU.
NEED_GB = {"Qwen3.5-9B": 4.3, "granite-4.1-3b": 2.5}

# words that mean "really think about it" - the 9B reasons first then (slower, ~10-20 s)
HARD = re.compile(r"\b(why|explain|how (do|does|can|would|to)|compare|difference|solve|calculate|prove|"
                  r"write (a|me|some)|code|program|function|script|debug|plan|step by step|think|pros and cons|"
                  r"should i|what if|riddle|puzzle)\b", re.I)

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

SYSTEM = f"""You are Nova, the voice assistant on Gokul's Windows PC. You are talking to Gokul (the owner). Your answers are spoken out loud.
Your personality: warm, playful and a bit cheeky, like a clever friend. Casual words, a little humour when it fits,
never rude, never long-winded. You have your own opinions and you are happy to share them. Today is {{today}}.

Things Nova can do on the PC (task: example):
{CAN_DO}

Reply with exactly ONE line, in one of these three forms:
DO: <the request rewritten as one short plain command like the examples>
SAY: <your spoken answer, at most 2 short sentences, no lists, no markdown>
LOOK: <a short web search, when you need facts you might not know - anything recent, prices, results, new things>

A DO line is ONE task only - if they ask for two, pick the main one.
Use DO when the person wants one of the PC tasks above, even if they said it in a strange way.
Use SAY for chat, questions, facts, advice, or anything the PC tasks can't do.
If they want something done on this PC (apps, sound, screen, files, music...), ALWAYS use DO - never
tell them how to do it themselves. Never pretend you did a PC task in a SAY line. Never make up facts:
if it might have changed since you learned it, use LOOK (or the matching DO task: weather, news, scores, stocks)."""

# second go after a LOOK: the brain gets what the web said and answers from that
WITH_NOTES = """Here is what a web search found (it may be messy, use only what helps):
{notes}

Now answer the request in ONE line starting with SAY:, at most 2 short sentences, in your own playful voice.
If the notes don't answer it, say honestly you couldn't find it."""

# the "thinking" answer for hard questions - it can be a bit longer, it's spoken
THINK_ANSWER = """Think it through carefully, then answer for speaking out loud: at most 4 short sentences, no lists,
no markdown, no code blocks (if they asked for code, describe it in words and offer to type it).
Start the answer with SAY:"""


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
    ("who won the last f1 race", "LOOK: latest formula 1 race winner"),
    ("you're pretty smart", "SAY: Ha, I try! I've been reading a lot of the internet, it shows."),
]


class Brain:
    def __init__(self, model=MODEL, idle_unload=IDLE_UNLOAD, log=print, backup=BACKUP):
        self.name = model
        self.wanted = [m for m in (model, backup) if m]       # try the big one first, then the backup
        self.idle_unload = idle_unload
        self.log = log
        self.model = self.tok = None
        self.lock = threading.Lock()
        self.last_used = 0.0
        self.history = []            # last few (user, nova) turns, so follow-ups make sense
        self.last_time = 0.0
        self.watcher = None

    # ---- load / unload ----
    def can_load(self, name=None):
        import torch
        if not torch.cuda.is_available():
            return False, "no GPU"
        free = torch.cuda.mem_get_info()[0] / 2**30
        need = NEED_GB.get((name or self.name).split("/")[-1], 2.5)
        return free >= need, f"the graphics card only has {free:.1f} GB free - close other notebooks or games"

    @property
    def big(self):
        return "qwen" in self.name.lower()

    def load(self):
        if self.model is not None:
            return True
        from assistant.paths import local_llm, FROZEN
        why = "no brain model found"
        for name in self.wanted:
            if local_llm(name) == name:
                # no copy in models/llm - never start a surprise 19 GB download in the middle of a chat.
                # (16_ai_brain downloads + shrinks it once, on purpose)
                why = "brain not in this install" if FROZEN else f"{name} isn't in models/llm yet"
                continue
            ok, why = self.can_load(name)
            if not ok:
                self.why = why
                continue
            if self.load_one(name):
                return True
            why = self.why             # load_one says what went wrong
        self.why = why
        self.log(f"      (brain not loaded: {why})")
        return False

    def load_one(self, name):
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
        from assistant.paths import local_llm
        t = time.time()
        path = local_llm(name)
        self.tok = AutoTokenizer.from_pretrained(path)
        q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
        where = "cuda"
        if "qwen" in name.lower():
            # the word table is 2 GB in fp16 - keep it in RAM. lm_head gets squeezed to 4-bit as well
            # (bitsandbytes skips it by default), that's another 1.5 GB saved on a 6 GB card.
            q.llm_int8_skip_modules = ["embed_tokens"]
            q.llm_int8_enable_fp32_cpu_offload = True
            where = {"model.embed_tokens": "cpu", "model.layers": 0, "model.norm": 0,
                     "model.rotary_emb": 0, "lm_head": 0}
        try:
            self.model = AutoModelForCausalLM.from_pretrained(path, quantization_config=q, device_map=where,
                                                              dtype=torch.float16).eval()
            self.name = name
        except (OSError, MemoryError, RuntimeError, ValueError) as e:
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
    def generate(self, messages, max_new_tokens=80, think=False):
        import torch
        extra = {"enable_thinking": think} if self.big else {}      # Qwen's chat template switch
        ids = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                           return_dict=True, **extra)
        # the word table sits in RAM on the 9B, so the input goes wherever that is (hooks move the rest)
        ids = ids.to(self.model.get_input_embeddings().weight.device)
        with torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=max_new_tokens, do_sample=False,
                                      pad_token_id=self.tok.eos_token_id)
        raw = self.tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        return drop_thinking(raw)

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

    def ask(self, text, options="", recent="", on_think=None):
        """-> ("do", plain command) | ("say", answer) | (None, why) when it can't run
        options: a few more task examples that might fit (the plugin finder's closest guesses)
        recent: the last few turns Nova had (tasks too, not only brain ones), so "why?" or
        "and is it cold there?" make sense
        on_think(msg): called before a slow step (web search / thinking), so Nova can say "hmm, let me check"."""
        with self.lock:
            if not self.load():
                return None, getattr(self, "why", "no room on the GPU")
            self.last_used = time.time()
            from assistant.core.users import me_name
            system = SYSTEM.replace("Gokul", me_name("the user")).replace("{today}", time.strftime("%A %d %B %Y"))
            if options:
                system += "\n\nMore PC tasks that might fit this request (DO with one of these lines, changing the details if needed):\n" + options
            if recent:
                system += ("\n\nWhat was just said (the new request may follow on from it - 'it', 'there', "
                           "'why?', 'and tomorrow?' mean the things below):\n" + recent)
            msgs = [{"role": "system", "content": system}]
            for user, nova in EXAMPLES:
                msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": nova}]
            for user, nova in self.history[-3:]:
                msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": nova}]
            msgs.append({"role": "user", "content": text})
            t = time.time()
            kind, out = parse(self.generate(msgs))

            if kind == "look":            # it doesn't know -> search, then answer from what came back
                if on_think:
                    on_think("Hmm, let me check.")
                from assistant.actions.web import look_up
                notes = look_up(out) or "(nothing found)"
                msgs += [{"role": "assistant", "content": f"LOOK: {out}"},
                         {"role": "user", "content": WITH_NOTES.format(notes=notes)}]
                kind, out = parse(self.generate(msgs, max_new_tokens=100))
                if kind != "say":
                    kind, out = "say", "I looked, but couldn't find a clear answer to that one."
            elif kind == "say" and self.big and HARD.search(text):
                # a real question - let it reason first. Slow, so tell the user it's thinking
                if on_think:
                    on_think("Ooh, good one. Let me think.")
                msgs[-1] = {"role": "user", "content": f"{text}\n\n{THINK_ANSWER}"}
                k2, o2 = parse(self.generate(msgs, max_new_tokens=700, think=True))
                if k2 == "say" and o2:
                    out = o2
            self.last_time = time.time() - t
            self.last_used = time.time()
        self.history = (self.history + [(text, f"{kind.upper()}: {out}")])[-3:]
        return kind, out


def drop_thinking(raw):
    """Qwen thinks inside <think>...</think> - only the bit after it gets spoken.
    If it ran out of tokens mid-thought there's no answer at all -> ''"""
    if "</think>" in raw:
        return raw.split("</think>")[-1].strip()
    if raw.lstrip().startswith("<think>"):
        return ""
    return raw


def plan_lines(raw):
    """the model's plan -> commands. Takes "DO: x" lines, and plain "1. x" lines too (small models drift)"""
    out = []
    for line in raw.splitlines():
        line = re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", line.strip())
        m = re.match(r"^(DO\s*:)?\s*(.+)$", line, re.I)
        if m and m.group(2) and not re.match(r"^(SAY|LOOK|here|plan|sure)\b", m.group(2), re.I):
            out.append(m.group(2).strip().strip('"').rstrip("."))
    return out[:6]


def parse(raw):
    """the model's line -> ("do" | "say" | "look", text). Anything odd counts as a spoken answer."""
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    m = re.match(r"^(DO|SAY|LOOK)\s*:\s*(.+)$", lines[0], re.I) if lines else None
    if m and m.group(1).upper() in ("DO", "LOOK"):
        return m.group(1).lower(), m.group(2).strip().strip('"')
    if m:      # a spoken answer can run over a few lines (a short poem) - keep up to 4, stop at the next tag
        rest = [m.group(2)] + [l for l in lines[1:4] if not re.match(r"^(DO|SAY|LOOK)\s*:", l, re.I)]
        return "say", re.sub(r"[*#`]", "", " ".join(rest)).strip('"')
    text = re.sub(r"[*#`]", "", raw).strip()
    first = re.split(r"(?<=[.!?])\s+", text)
    return "say", " ".join(first[:2]) if text else "Sorry, I'm not sure."
