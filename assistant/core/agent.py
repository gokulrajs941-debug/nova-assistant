"""Nova thinking on its own (Phase 13, 11 Dec).

Four things, all on this PC, nothing sent anywhere:
1. plans    - one request -> a few steps. "open spotify and then show the weather" runs both;
              "get my pc ready for study" asks the brain for a short plan, reads it out, and waits for a yes.
2. checking - after each step I look at the reply. A task that says "VS Code isn't open" gets its app
              opened and is tried once more; a crash is tried once more; risky steps are never run in a plan.
3. notices  - a background check every minute: low battery, disk almost full, memory full for a while,
              processor maxed out for 5 minutes, graphics card too hot (14 Dec).
              Each one is said once, not every minute.
4. habits   - every command I give is noted with the time (data/user/habits.jsonl). If I did the same
              thing around this time on 3+ different days in the last 2 weeks, Nova offers it.
"""
import json
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta

from assistant.actions.productivity import USER_DIR, load, save

# "get my pc ready for study", "set up for gaming", "movie mode", "my morning routine"
GOAL = re.compile(r"\b(get|make|set)\b.{0,25}\b(ready|set ?up)\b|\bset up for\b|\broutine\b|\b\w+ mode\b|\bprepare\b.{0,20}\bfor\b",
                  re.I)
SPLIT = re.compile(r",?\s+and then\s+|,?\s+then\s+|,?\s+and also\s+|,?\s+after that\s+|\s+and\s+|;\s*", re.I)
FAILED = re.compile(r"^Sorry, that didn't work")
NOT_OPEN = re.compile(r"isn't open\.\s*Say:\s*(.+?)\.?$")
# never inside a plan or a habit offer, whatever the brain says - these I say myself, on their own
RISKY = re.compile(r"\b(shut ?down|turn off the (pc|computer|laptop)|restart|reboot|log ?off|sign out|lock|sleep|"
                   r"hibernate|delete|remove|empty|clear|format|uninstall|send|email|message|whatsapp|call|kill|close)\b", re.I)


def risky(intent, text):
    from assistant.actions import ACTIONS
    a = ACTIONS.get(intent)
    return bool(RISKY.search(text)) or intent in ("power", "lock", "empty_bin") or bool(a and getattr(a, "confirm", False))


NEVER_LEARN = {"unknown", "chat", "cancel", "time", "date", "greeting", "thanks", "who_am_i", "register_face"}

PLAN_PROMPT = """Turn the person's goal into a short plan of PC tasks for Nova.
Reply with 2 to 5 lines, each exactly: DO: <one short plain command>
Use only commands like these examples:
{options}
No other text. Never plan anything that deletes, shuts down, restarts, locks or sends messages."""


class Agent:
    def __init__(self, nova):
        self.nova = nova
        self.plan_waiting = None          # steps waiting for my yes
        self.habits = Habits()
        self.notices = Notices(nova)

    # ---------- 1. plans ----------
    def split(self, text):
        """ "open spotify and then show the weather" -> both steps, if each one is a real task. Else None"""
        parts = [p.strip(" ,.") for p in SPLIT.split(text) if p.strip(" ,.")]
        # every part a real command of 2+ words: "search for salt and pepper" stays one search
        if len(parts) < 2 or len(parts) > 6 or any(len(p.split()) < 2 for p in parts):
            return None
        routed = [(p, *self.nova.route(p)) for p in parts]
        if all(i not in ("unknown", "chat") for _, i, _ in routed):
            return [p for p, _, _ in routed]
        return None

    def wants_plan(self, text):
        return bool(GOAL.search(text))

    def can_plan(self):
        """the brain is loaded, or there's room to load it"""
        b = self.nova.brain
        if b is None:
            return False
        if b.model is not None:
            return True
        ok, why = b.can_load()
        if not ok:
            b.why = why
        return ok

    def make_plan(self, goal):
        """ask the brain for steps; keep only the ones that map to a real task"""
        brain = self.nova.brain
        if brain is None:
            return []
        from assistant.plugins import TASKS
        options = "\n".join(TASKS[n].says[0] for n, _ in self.nova.get_finder().top(goal, 12))
        lines = brain.plan(goal, PLAN_PROMPT.format(options=options))
        steps = []
        for line in lines:
            intent, conf = self.nova.route(line)
            if risky(intent, line):
                self.nova.log(f"      (left {line!r} out of the plan - risky)")
                continue
            if intent not in ("unknown", "chat") and line.lower() not in (s.lower() for s in steps):
                steps.append(line)
        return steps[:5]

    def offer_plan(self, goal):
        steps = self.make_plan(goal)
        if not steps:
            return None
        self.plan_waiting = (steps, time.time())
        said = ", then ".join(steps)
        self.nova.log(f"      plan for {goal!r}: {steps}")
        return f"Here's my plan: {said}. Shall I go ahead?"

    def answer_plan(self, text):
        """the yes / no after "Shall I go ahead?" -> reply, or None if it wasn't about the plan"""
        if not self.plan_waiting:
            return None
        steps, asked = self.plan_waiting[:2]
        again = len(self.plan_waiting) > 2
        self.plan_waiting = None
        if time.time() - asked > 60:
            return None                            # too old - treat this as a new command
        from assistant.core.app import YES, NO
        low = text.lower()
        if YES.search(low) and not NO.search(low):
            return self.run_steps(steps)
        if NO.search(low):
            return "Okay, I won't."
        # Whisper heard "go ahead" as "go her go her kid" (11 Dec) - a short mumble gets one more ask
        if len(low.split()) <= 5 and not again:
            self.plan_waiting = (steps, time.time(), "asked again")
            return "Sorry, was that a yes? Say yes or no."
        if again:
            return "Okay, I won't."
        return None                                # a real new command - run it instead

    def run_steps(self, steps):
        done, skipped, failed = [], [], []
        for step in steps:
            ok, reply = self.run_step(step)
            self.nova.log(f"      step {step!r}: {reply}")
            (done if ok is True else skipped if ok == "skip" else failed).append(step)
            time.sleep(0.4)                       # let a window open before the next key press
        out = f"Done {len(done)} of {len(steps)}."
        if skipped:
            out += f" I didn't do {', '.join(skipped)}, it needs your OK - say it on its own."
        if failed:
            out += f" {', '.join(failed)} didn't work."
        return out

    def run_step(self, step):
        """one step, checked. -> (True | False | "skip", reply)"""
        nova = self.nova
        intent, conf = nova.route(step)
        if intent in ("unknown", "chat"):
            return False, "no task for that"
        if risky(intent, step):
            return "skip", "risky"
        slots = nova.slots(step, intent) if not intent.startswith("p:") else {}
        reply, ask = nova.run_action(intent, step, slots, confirmed=False)
        if ask:                                    # risky - never inside a plan
            return "skip", reply
        reply, ok = self.check(intent, step, slots, reply)
        self.habits.note(intent, step)
        return ok, reply

    # ---------- 2. checking my own work ----------
    def check(self, intent, text, slots, reply):
        """look at what the task said, fix it once if I can. -> (reply, ok)"""
        nova = self.nova
        m = NOT_OPEN.search(reply or "")
        if m:                                      # "VS Code isn't open. Say: open vs code."
            opener = m.group(1)
            o_intent, _ = nova.route(opener)
            if o_intent not in ("unknown", "chat"):
                nova.log(f"      (app wasn't open - {opener!r} first, then trying again)")
                nova.run_action(o_intent, opener, nova.slots(opener, o_intent) if not o_intent.startswith("p:") else {})
                time.sleep(4)                      # apps take a moment to show a window
                reply, _ = nova.run_action(intent, text, slots)
        elif FAILED.search(reply or ""):
            nova.log("      (that failed - one more try)")
            time.sleep(1)
            reply, _ = nova.run_action(intent, text, slots)
        ok = not (FAILED.search(reply or "") or NOT_OPEN.search(reply or ""))
        return reply, ok

    def fix_offer(self, intent, text, reply):
        """a normal command whose app isn't open: offer to open it, instead of just saying so"""
        m = NOT_OPEN.search(reply or "")
        if not m:
            return None
        return (m.group(1), text)


class Habits:
    """what I do and when. One line per command in data/user/habits.jsonl - never leaves the PC."""

    def __init__(self, path=None):
        self.path = path or USER_DIR / "habits.jsonl"
        self.offered = {}          # key -> date offered, so each offer is made once a day

    def note(self, intent, text, when=None):
        if intent in NEVER_LEARN or risky(intent, text):
            return
        when = when or datetime.now()
        row = {"t": when.isoformat(timespec="minutes"), "intent": intent, "text": text.lower().strip(" .!?")}
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def rows(self, days=14, now=None):
        now = now or datetime.now()
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                r["when"] = datetime.fromisoformat(r["t"])
            except (ValueError, KeyError):
                continue
            if now - r["when"] <= timedelta(days=days):
                out.append(r)
        return out

    def usual(self, now=None, min_days=3, window=30):
        """commands done within +-30 min of this time on 3+ different days, not done yet today"""
        now = now or datetime.now()
        minute = now.hour * 60 + now.minute
        days, today = defaultdict(set), set()
        for r in self.rows(now=now):
            w, key = r["when"], (r["intent"], r["text"])
            if w.date() == now.date():
                today.add(key)
                continue
            if abs(w.hour * 60 + w.minute - minute) <= window:
                days[key].add(w.date())
        found = [(len(d), k) for k, d in days.items() if len(d) >= min_days and k not in today
                 and self.offered.get(k) != now.date()]
        found.sort(reverse=True)
        return [k for _, k in found]

    def summary(self, now=None):
        """for "what are my habits" """
        now = now or datetime.now()
        by = defaultdict(lambda: [set(), []])
        for r in self.rows(now=now):
            k = r["text"]
            by[k][0].add(r["when"].date())
            by[k][1].append(r["when"].hour)
        top = sorted(by.items(), key=lambda kv: -len(kv[1][0]))[:3]
        top = [(t, d, h) for t, (d, h) in top if len(d) >= 2]
        if not top:
            return "I haven't spotted any habits yet - give it a few days."
        parts = [f"{t} around {max(set(h), key=h.count)}:00 on {len(d)} days" for t, d, h in top]
        return "You usually " + "; ".join(parts) + "."


class Notices:
    """the background check. Speaks only when something changes, not every minute."""

    def __init__(self, nova, every=60):
        self.nova = nova
        self.every = every
        self.said = {}                 # what -> level / date last said
        self.ram_high = 0
        self.cpu_high = 0              # minutes in a row the processor was maxed out
        self.gpu_hot = 0
        self.ticks = 0
        self.stop_flag = threading.Event()

    def on(self):
        return load("settings", {}).get("notices", True)

    def check(self, battery=None, disk=None, ram=None, cpu=None, gpu_temp=None):
        """-> list of things to say. The arguments are only for testing (fake readings)"""
        import psutil
        out = []
        b = battery if battery is not None else psutil.sensors_battery()
        if b is not None and not b.power_plugged:
            level = 5 if b.percent <= 5 else 10 if b.percent <= 10 else 20 if b.percent <= 20 else None
            if level and self.said.get("battery") != level:
                self.said["battery"] = level
                out.append(f"Battery's at {int(b.percent)} percent. Time to plug in.")
        elif b is not None:
            self.said.pop("battery", None)               # plugged in - warn again next time it runs low
        d = disk if disk is not None else psutil.disk_usage("C:\\")
        free_gb = d.free / 1e9
        if (free_gb < 10 or d.percent > 95) and self.said.get("disk") != datetime.now().date():
            self.said["disk"] = datetime.now().date()
            out.append(f"Your C drive only has {free_gb:.0f} gigabytes free. Say 'clean temp files' and I'll help.")
        r = ram if ram is not None else psutil.virtual_memory().percent
        self.ram_high = self.ram_high + 1 if r >= 92 else 0
        if self.ram_high == 3 and self.said.get("ram") != datetime.now().date():
            self.said["ram"] = datetime.now().date()
            out.append(f"Memory has been {r:.0f} percent full for a few minutes. {self.biggest_app()}")
        out += self.check_heat(b, cpu, gpu_temp)
        return out

    def check_heat(self, battery, cpu=None, gpu_temp=None):
        """PC health (14 Dec): processor stuck near 100%, graphics card running hot. Once a day each"""
        import psutil
        from assistant.plugins.pc_health import LIMITS, read_gpu
        out = []
        today = datetime.now().date()
        c = cpu if cpu is not None else psutil.cpu_percent(interval=None)
        self.cpu_high = self.cpu_high + 1 if c >= LIMITS["cpu"] else 0
        if self.cpu_high == 5 and self.said.get("cpu") != today:
            self.said["cpu"] = today
            out.append(f"The processor has been flat out for 5 minutes. {self.top_cpu_app()}")
        # nvidia-smi wakes a sleeping laptop GPU, so on battery I only look every 5 minutes
        self.ticks += 1
        plugged = battery is None or battery.power_plugged
        if gpu_temp is None and (plugged or self.ticks % 5 == 0):
            g = read_gpu()
            gpu_temp = g["temp"] if g else None
        if gpu_temp is not None:
            self.gpu_hot = self.gpu_hot + 1 if gpu_temp >= LIMITS["gpu_temp"] else 0
            if self.gpu_hot == 3 and self.said.get("gpu") != today:
                self.said["gpu"] = today
                out.append(f"The graphics card is running hot, {gpu_temp} degrees. Keep the vents clear, "
                           "or close the game for a bit.")
        return out

    def top_cpu_app(self):
        import psutil
        from assistant.plugins.pc_info import top_cpu_app
        try:
            return top_cpu_app("")          # "chrome.exe is using the most, 40 percent."
        except (ValueError, psutil.Error):
            return ""

    def biggest_app(self):
        import psutil
        try:
            p = max(psutil.process_iter(["name", "memory_info"]), key=lambda p: p.info["memory_info"].rss if p.info["memory_info"] else 0)
            return f"{p.info['name'].removesuffix('.exe')} is using the most."
        except (ValueError, psutil.Error):
            return ""

    def loop(self):
        from assistant.plugins.wellness import Wellness
        from assistant.plugins.screen import FOCUS_TEXT
        wellness = Wellness()
        while not self.stop_flag.wait(self.every):
            try:
                # wellness has its own on / off ("turn on wellness reminders"), so it runs even with notices off
                focus = any(r.get("text") == FOCUS_TEXT for r in load("reminders", []))
                for msg, loud in wellness.tick(focus=focus):
                    if loud:
                        self.nova.notice(msg)
                    else:
                        self.nova.notify("Nova", msg)       # eye rest: just a toast
                if not self.on():
                    continue
                for msg in self.check():
                    self.nova.notice(msg)
                self.nova.offer_habit()
            except Exception as e:                       # a notice must never kill Nova
                self.nova.log(f"      (notice check failed: {e})")

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start()
