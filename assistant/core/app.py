"""Nova, all the pieces joined up (12).

    mic -> wake word CNN (CPU, every 100 ms) -> Whisper double-check "did I really hear Nova?"
        -> beep -> record the command (Silero VAD) -> Whisper (GPU) -> intent + slots
        -> action -> spoken reply

    nova = Nova()
    nova.run()                    # the mic loop, Ctrl+C to stop
    nova.handle_text("open chrome")   # skip the audio part (typing, tests)

Things around the edges:
- "are you sure?" tasks (shutdown, empty bin, email...) wait for a yes / no as the next command
- reminders and timers that come due get spoken (and a toast)
- the wake word is ignored while Nova is talking, so it doesn't wake itself up
- if face lock is on, risky tasks need my face (blink + turn) first
- on_event(kind, data) is for the hologram UI later: state / heard / reply
- follow-ups (17 Dec): after a reply Nova keeps listening a few seconds without "Nova", and
  "and tomorrow?" / "turn it up" / "close it" are filled in from the last turn (core/context.py)
"""
import re
import time
import queue
from datetime import datetime
import threading
from pathlib import Path

import numpy as np

from assistant import config

SR = 16000
CHUNK = 1600                 # 100 ms, what the wake word detector wants

ONLY_NOVA = re.compile(r"^(\W*(hey\s+)?(nova|no\s?va|no\s?wa|norwa|noah)\W*)+$", re.I)
YES = re.compile(r"\b(yes|yeah|yep|sure|ok|okay|go ahead|do it|confirm|please do)\b")
NO = re.compile(r"\b(no|nope|cancel|stop|don't|do not|never mind|leave it)\b")


def beep(freq=880, sec=0.12):
    import sounddevice as sd
    t = np.arange(int(sec * SR)) / SR
    sd.play((0.2 * np.sin(2 * np.pi * freq * t)).astype(np.float32), SR)




def risky_intent(intent):
    """shut down, lock, empty bin, anything that asks first - never run on a guess"""
    from assistant.actions import ACTIONS
    a = ACTIONS.get(intent)
    return intent in ("power", "lock", "empty_bin") or bool(a and getattr(a, "confirm", False))

def looks_like_loop(text):
    """Whisper on noise sometimes writes one word over and over ("no, no, no, no...")"""
    words = re.findall(r"[a-z']+", text.lower())
    if len(words) < 8:
        return False
    top = max(words.count(w) for w in set(words))
    return top / len(words) > 0.6

class VadFeeder:
    """mic chunks are 1600 samples, silero wants exactly 512 - keeps the leftover"""
    def __init__(self, vad):
        self.vad, self.left = vad, np.zeros(0, dtype=np.float32)

    def push(self, x):
        self.left = np.concatenate([self.left, x])
        while len(self.left) >= 512:
            clip = self.vad.push(self.left[:512])
            self.left = self.left[512:]
            if clip is not None:
                return clip
        return None


# "register / save / learn / add my face" - Whisper also wrote "restore" / "resture" for register
FACE_REGISTER = re.compile(r"\b(register|registered|restore|resture|resistor|save|learn|add|enroll|remember)\b.{0,20}\bface\b", re.I)


class Nova:
    def __init__(self, speak=True, on_event=None, log=print):
        from assistant.asr.transcriber import Transcriber, strip_wake_word
        from assistant.wake_word.detector import WakeWordDetector
        from assistant.wake_word.verify import WhisperCheck
        from assistant.nlu.intent import IntentClassifier
        from assistant.nlu.slots import SlotTagger
        from assistant.tts.speaker import Speaker
        from assistant.actions import run
        from assistant.actions import productivity, face

        self.log = self.tee(log)     # print + a log file per day (data/user/logs), so a run can be checked later
        self.on_event = on_event or (lambda kind, data: None)
        t = time.time()
        self.asr = Transcriber()
        self.strip = strip_wake_word
        self.checker = WhisperCheck(asr=self.asr.asr)       # same Whisper, loaded once
        self.wake = WakeWordDetector()
        self.nlu, self.slots = IntentClassifier(), SlotTagger()
        self.finder_lock = threading.Lock()
        self.finder = None             # plugin task finder, built on first use (or by start() in the background)
        self.speaker = Speaker() if speak else None
        self.run_action = run
        self.pending = None           # (intent, text, slots) waiting for a yes / no
        self.retried = False          # already gave one extra listen after a lone "Nova"
        from assistant.core.learning import Learning
        self.learn = Learning()       # mistakes + my corrections, for the weekly retrain
        self.last_heard = None        # what I said last time, in case I correct it
        self.asking = None            # (intent, text) when a task asked me something ("how long?")
        from assistant import config
        from assistant.nlu.brain import Brain
        self.brain = Brain(log=self.log) if getattr(config, "USE_BRAIN", False) else None   # loads on first use
        self.history = []             # (heard, intent, reply) - handy for testing
        from assistant.core.context import Context
        self.context = Context(risky=risky_intent)     # the last few turns, for "and tomorrow?" / "close it"
        self.turn_slots = {}          # slots of the turn being handled, so the context gets them too
        self.follow_up = False        # listening after a reply, no wake word said
        self.follow_ups = 0           # how many in a row, so it doesn't go on forever
        self.noisy = False            # TV / music on - no follow-up listening then
        self.pending_at = 0           # when I asked "are you sure?" - an old question doesn't eat a new command
        from assistant.core.agent import Agent
        self.agent = Agent(self)      # plans, checking my own work, notices, habits

        face.SAY = self.say
        self.face = face
        self.scheduler = productivity.Scheduler(on_due=self.reminder_due)
        self.notify = productivity.notify
        self.log(f"Nova ready in {time.time() - t:.1f} s | whisper {self.asr.name} on {self.asr.device}")

    # ---- talking ----
    @staticmethod
    def tee(log):
        from assistant.paths import USER
        folder = USER / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        def both(text):
            log(text)
            try:
                with open(folder / time.strftime("nova_%Y-%m-%d.log"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%H:%M:%S ") + str(text) + "\n")
            except OSError:
                pass
        return both

    def say(self, text):
        self.log(f"Nova: {text}")
        self.on_event("reply", text)
        if self.speaker:
            self.on_event("state", "speaking")
            self.speaker.say(text, wait=True)
        self.on_event("state", "idle")

    def reminder_due(self, item):
        what = "Timer's done" if item.get("kind") == "timer" else "Reminder"
        self.notify("Nova", item["text"])
        self.say(f"{what}: {item['text']}" if item["text"] else what)

    # ---- the brain part, text in -> reply out ----
    def handle_text(self, text):
        """text in -> reply said out loud (and returned)"""
        reply = self.think(text)
        if reply:
            self.say(reply)
        return reply

    def think(self, text):
        """text in -> reply out, nothing spoken (the UI's typed commands use this directly)"""
        before = self.history[-1] if self.history else None
        reply = self._think(text)
        turn = self.history[-1] if self.history else None
        # (a nested think() after a dropped yes / no may have added this turn already)
        if turn is not None and turn is not before and turn is not getattr(self, "_remembered", None):
            self._remembered = turn
            self.context.add(turn[0], turn[1], self.turn_slots, turn[2])
        return reply

    def _think(self, text):
        text = self.strip(text.strip())
        self.turn_slots = {}
        if not text:
            return None
        self.log(f"You:  {text}")
        if getattr(self, "locked", False):       # the window's login isn't done yet (core/users.py)
            return "I'm locked. Look at the camera or type your PIN on the screen."
        self.on_event("heard", text)
        self.on_event("state", "thinking")

        if self.pending and time.time() - self.pending_at > 45:
            self.pending = None                # nobody answered - this is a new command, not a yes / no
        if self.pending:                      # last thing I said was "are you sure?"
            intent, old_text, slots = self.pending
            self.pending = None
            low = text.lower()
            if not YES.search(low) and not NO.search(low):
                self.log(f"      (not a yes or no - dropping the {intent} question, new command)")
                return self.think(text)            # "clean temp files" after "are you sure?" is a new command
            if YES.search(low) and not NO.search(low):
                self.turn_slots = slots if intent != "agent:open_then" else slots["slots"]
                if intent == "agent:open_then":    # "VS Code isn't open - shall I open it?" -> yes
                    reply, _ = self.agent.check(slots["intent"], old_text, slots["slots"], slots["reply"])
                else:
                    reply = self.do(intent, old_text, slots, confirmed=True)
                    self.agent.habits.note(intent, old_text)
            else:
                reply = "Okay, I won't."
            self.history.append((text, f"confirm:{intent}", reply))
            return reply

        plan_reply = self.agent.answer_plan(text)      # yes / no to "here's my plan, shall I?"
        if plan_reply:
            self.history.append((text, "plan", plan_reply))
            return plan_reply

        if self.asking:                      # answer to "how long should the timer be?"
            intent, old = self.asking
            self.asking = None
            if self.nlu(text)[0] in ("unknown", intent):
                self.log(f"      (answer to the question, so: {old} {text})")
                return self._think(f"{old} {text}")

        full = self.context.resolve(text)        # "and tomorrow?" -> "what's the weather in london tomorrow"
        if full:
            self.log(f"      (follow-up: {text!r} -> {full!r})")
            text = full

        fix = self.learn.correction(text)
        if fix and self.last_heard:          # "no, I meant open chrome"
            intent, conf = self.nlu(fix)
            if intent != "unknown":
                slots = self.slots(fix, intent)
                self.turn_slots = slots
                self.learn.save_fix(self.last_heard, intent, slots)
                self.log(f"      fix: {self.last_heard!r} should have been {intent}")
                self.last_heard = None
                reply = self.do(intent, fix, slots)
                self.history.append((text, f"fix:{intent}", reply))
                return f"Got it, I'll remember that. {reply}"

        steps = self.agent.split(text)                 # "open spotify and then show the weather"
        if steps:
            self.log(f"      steps: {steps}")
            reply = self.agent.run_steps(steps)
            self.history.append((text, "steps", reply))
            return reply

        intent, conf = self.route(text)
        if self.agent.wants_plan(text) and conf < 0.8 and self.brain is not None and not self.agent.can_plan():
            reply = f"Plans need my brain, and it can't load right now: {self.brain.why}."
            self.history.append((text, "plan?", reply))
            return reply
        # finder scores sit lower than the trained model's, so plugins get their own bar
        if risky_intent(intent) and conf < (0.65 if intent.startswith("p:") else 0.6):    # "turn off the computer" is 0.66
            # "get my pc ready for study" was power 0.51 with the brain off (11 Dec) - never guess on these
            self.log(f"      ({intent} {conf:.2f} is too unsure for a risky task - treating it as unknown)")
            intent, conf = "unknown", conf
        # a goal wins when the trained model isn't sure ("get my pc ready for study" was power 0.51)
        if (intent in ("unknown", "chat") or conf < 0.8) and self.brain is not None and self.agent.wants_plan(text):
            reply = self.agent.offer_plan(text)        # "get my pc ready for study" -> a plan, then a yes
            if reply:
                self.history.append((text, "plan?", reply))
                return reply
        if FACE_REGISTER.search(text):     # the intent model mixes "register my face" up with who_am_i (11 Dec)
            intent, conf = "register_face", 1.0
        slots = self.slots(text, intent) if intent != "unknown" and not intent.startswith("p:") else {}
        self.turn_slots = slots
        self.log(f"      -> {intent} ({conf:.2f}) {slots}")
        self.last_heard = text
        if intent == "unknown":
            self.learn.save_unknown(text, *self.nlu.best(text))
            reply = self.ask_brain(text) or "Sorry, I didn't get that."
        else:
            reply = self.do(intent, text, slots)
            offer = self.agent.fix_offer(intent, text, reply)
            if offer and not self.pending:          # "VS Code isn't open" -> offer to open it and carry on
                self.pending = ("agent:open_then", text, {"intent": intent, "slots": slots, "reply": reply})
                self.pending_at = time.time()
                reply = reply.split(" Say:")[0] + " Shall I open it and do that?"
            elif not self.pending and not reply.startswith("Sorry"):
                self.agent.habits.note(intent, text)
            if intent == "chat" and reply == "I'm here.":      # no ready-made answer -> let the brain talk
                reply = self.ask_brain(text) or reply
            if reply.endswith("?") and not self.pending:
                self.asking = (intent, text)     # the task wants more info, next thing I say is the answer
        self.history.append((text, intent, reply))
        return reply

    # ---- which task: the 50 trained ones, or a plugin ----
    def get_finder(self):
        with self.finder_lock:             # start() builds it in the background - don't build it twice
            return self._build_finder()

    def _build_finder(self):
        if self.finder is None:
            from assistant.plugins.finder import Finder
            t = time.time()
            self.finder = Finder()
            self.log(f"      (task finder ready: {len(self.finder.labels)} example sentences, {time.time() - t:.1f} s)")
        return self.finder

    def route(self, text):
        """-> (intent, conf). intent is "p:<task>" when a plugin fits better than the trained model.
        Rules picked on 40 new phrasings + the 114 real test sentences (11 Dec, PROJECT_NOTES):
        a plugin wins when its examples are about as close as the closest core sentence - but if the
        trained model is really sure (90%+), the plugin has to be clearly closer."""
        intent, conf = self.nlu(text)
        f = self.get_finder()
        scores = f.scores(text)
        core = float(scores[f.labels == "core"].max()) if (f.labels == "core").any() else 0.0
        best = f.top(text, 1)
        if not best:
            return intent, conf
        name, ps = best[0]
        if ps < 0.5:
            return intent, conf
        if len(text.split()) <= 1 and ps < 0.95:     # a bare "Close" pressed Ctrl+W on GOKUL's screen (11 Dec)
            return intent, conf
        sure = intent not in ("unknown", "chat") and conf >= 0.9
        if (sure and ps >= max(core + 0.15, 0.6)) or (not sure and ps >= core):
            self.log(f"      (plugin {name} {ps:.2f} beat {intent} {conf:.2f}, closest core sentence {core:.2f})")
            return "p:" + name, ps
        return intent, conf

    def do(self, intent, text, slots, confirmed=False):
        if intent in config.FACE_CHECK_FOR and self.face_lock_on() and not confirmed:
            name, why = self.face_verify()
            if not name:
                return "I need to see your face for that, and I couldn't verify you."
        reply, ask = self.run_action(intent, text, slots, confirmed=confirmed)
        if ask:
            self.pending = (intent, text, slots)
            self.pending_at = time.time()
        return reply

    # ---- things Nova starts itself ----
    def notice(self, msg):
        """battery low, disk full... a toast, and said out loud"""
        self.notify("Nova", msg)
        self.say(msg)

    def offer_habit(self):
        """ "You usually open spotify around now" - once a day per habit, only when nothing is waiting"""
        if self.pending or self.agent.plan_waiting:
            return
        usual = self.agent.habits.usual()
        if not usual:
            return
        intent, text = usual[0]
        self.agent.habits.offered[(intent, text)] = datetime.now().date()
        slots = self.slots(text, intent) if not intent.startswith("p:") else {}
        self.pending, self.pending_at = (intent, text, slots), time.time()
        self.say(f"You usually say '{text}' around now. Want me to? Just say: Nova, yes.")

    # ---- face ----
    def face_lock_on(self):
        from assistant.actions.productivity import load
        return load("settings", {}).get("face_lock", False)

    def face_verify(self):
        from assistant.face.guard import verify
        self.on_event("state", "face_scan")
        name, why = verify(self.face.camera(), on_prompt=self.say)
        self.on_event("face", {"name": name, "why": why})
        return name, why

    # ---- audio ----
    def ask_brain(self, text):
        """the small language model, for things the intent model doesn't know. None if it can't run"""
        if self.brain is None:
            return None
        # the 5 closest plugin tasks go in the prompt, so the brain can pick one of them too
        from assistant.plugins import TASKS
        options = "\n".join(TASKS[n].says[0] for n, _ in self.get_finder().top(text, 5))
        kind, out = self.brain.ask(text, options, recent=self.context.recent(),
                                    on_think=self.say)     # "hmm, let me check" before a slow answer
        if kind is None:
            if not getattr(self, "told_no_room", False):     # say it once, not every time
                self.told_no_room = True
                why = "the computer's memory is full" if "RAM" in str(out) else "the graphics card is full"
                return f"I didn't get that, and my brain can't load right now because {why}. Closing other apps helps."
            return None
        self.log(f"      brain {self.brain.last_time:.1f} s: {kind} {out!r}")
        if kind == "do":                       # it rewrote my request as a plain command
            intent, conf = self.route(out)
            if intent == "unknown" and " and " in out:       # "open spotify and play a song" -> do the first part
                out = out.split(" and ")[0]
                intent, conf = self.route(out)
            if intent not in ("unknown", "chat"):
                slots = self.slots(out, intent) if not intent.startswith("p:") else {}
                self.log(f"      -> {intent} ({conf:.2f}) {slots}")
                if intent in ("brightness", "volume"):     # keep my own words for the up/down words: "dark" -> brighter
                    out = f"{out} ({text})"
                return self.do(intent, out, slots)
            return None
        return out if kind == "say" else None

    def start(self):
        """background bits: reminders, and face lock if it was on last time"""
        self.scheduler.start()
        self.agent.notices.start()
        threading.Thread(target=self.get_finder, daemon=True).start()     # ~4 s, so not on the first command
        if self.learn.retrain_due():
            threading.Thread(target=self.weekly_retrain, daemon=True).start()
        if self.face_lock_on():
            self.face.face_lock("turn on face lock", {"onoff": "on"})

    def weekly_retrain(self):
        result = self.learn.retrain(log=self.log)
        self.log(f"weekly retrain: {result}")
        if result == "kept the new model":
            from assistant.nlu.intent import IntentClassifier
            self.nlu = IntentClassifier()

    def stop(self):
        self.scheduler.stop()
        self.agent.notices.stop_flag.set()
        if self.face._state.get("guard"):
            self.face._state["guard"].stop()
        if self.speaker:
            self.speaker.stop()

    def listen(self, chunks, realtime=True):
        """the main loop over 100 ms audio chunks (from the mic, or from a file when testing).
        returns when chunks runs out"""
        from assistant.audio.vad import VoiceDetector
        audio, state, pending, feeder, cmd_start = [], "wake", None, None, 0
        quiet_until, n = 0, 0
        misses, noisy = [], False
        new_feeder = lambda: VadFeeder(VoiceDetector(warmup=0, hangover=0.8, max_len=10))
        for x in chunks:
            audio.append(x)
            audio = audio[-100:]                       # last 10 s is plenty
            n += len(x)

            if self.speaker and self.speaker.speaking:
                quiet_until = n + int(0.5 * SR)       # don't wake myself up
                continue
            if n < quiet_until:
                continue

            self.noisy = noisy
            if state == "wake":
                if noisy and n - misses[-1] > 60 * SR:
                    noisy = False
                    self.wake.strict(False)
                    self.log("      (room is quiet again - wake word back to normal)")
                if self.wake.push(x) and pending is None:
                    pending = (n + self.checker.delay, n)
                if pending and n >= pending[0]:
                    ok, heard = self.checker.check(np.concatenate(audio[-30:]))
                    if not ok:
                        self.log(f"[{n / SR:6.1f} s] (wake word fired, Whisper heard {heard[:30]!r} - ignored)")
                        # TV / music in the room: 3 false fires inside 30 s -> stricter wake word until it's
                        # been quiet (no false fire) for 60 s. Saves a Whisper run every 2 s (11 Dec log: ~40 in 7 min)
                        misses = [t for t in misses if n - t < 30 * SR] + [n]
                        if len(misses) >= 3 and not noisy:
                            noisy = True
                            self.wake.strict(True)
                            self.log("      (noisy room - wake word stricter for now)")
                        self.learn.save_wake(np.concatenate(audio[-30:])[-int(2.5 * SR):], SR, heard)
                    if ok:
                        if realtime:
                            beep()
                        self.on_event("state", "listening")
                        self.log(f"[{n / SR:6.1f} s] Nova -> listening")
                        feeder = new_feeder()
                        since = np.concatenate(audio)
                        since = since[len(since) - (n - pending[1]) + int(0.3 * SR):]   # 0.3 s after the fire
                        clip = feeder.push(since)
                        state, cmd_start = "command", n
                        if clip is not None:
                            state = self.command(clip)
                    pending = None
                if state in ("confirm", "followup"):
                    feeder, state, cmd_start = new_feeder(), "command", n

            elif state == "command":
                clip = feeder.push(x)
                if clip is not None:
                    state = self.command(clip)
                    if state in ("confirm", "followup"):   # listen for the yes / no / next thing right away
                        feeder, state, cmd_start = new_feeder(), "command", n
                elif n - cmd_start > self.wait_for() * SR and not feeder.vad.speaking:
                    self.log("      (follow-up window closed)" if self.follow_up else "      (no command heard)")
                    self.follow_up = False
                    self.follow_ups = 0
                    self.on_event("state", "idle")
                    state = "wake"
        return self.history

    def wait_for(self):
        """seconds to wait for speech: normal after "Nova", shorter in a follow-up window"""
        return getattr(config, "FOLLOW_UP_SECONDS", 5) if self.follow_up else 6

    def after_reply(self):
        """what the loop does after I answered: wait for a yes / no, keep listening, or go back to the wake word"""
        if self.pending:
            self.follow_up = False
            return "confirm"
        if (getattr(config, "FOLLOW_UP", True) and not self.noisy and not getattr(self, "locked", False)
                and self.follow_ups < getattr(config, "FOLLOW_UP_MAX", 4)):
            self.follow_up = True
            self.follow_ups += 1
            self.log(f"      (listening for a follow-up, {self.wait_for()} s)")
            self.on_event("state", "listening")
            return "followup"
        self.follow_up = False
        self.follow_ups = 0
        self.on_event("state", "idle")
        return "wake"

    def for_me(self, text):
        """in a follow-up window nobody said "Nova", so the TV or someone else talking could get in here.
        Only take it when it clearly follows on, or it's a clear command"""
        text = self.strip(text.strip())
        if len(text.split()) == 0:
            return False
        if self.pending or self.asking or self.agent.plan_waiting or self.context.resolve(text):
            return True
        intent, conf = self.route(text)
        last = self.context.turns[-1] if self.context.turns else None
        if intent in ("unknown", "chat"):
            # still talking with the brain ("why?", "tell me more") - only if the last turn was a chat too
            return bool(last) and last["intent"] in ("chat", "unknown") and len(text.split()) >= 2
        if risky_intent(intent) or intent in getattr(config, "FOLLOW_UP_NEEDS_WAKE", ()):
            return False                    # shut down, lock, typing... need the wake word, always
        return conf >= getattr(config, "FOLLOW_UP_MIN_CONF", 0.75)

    def command(self, clip):
        self.on_event("state", "thinking")
        text = self.asr(clip)
        self.log(f"      whisper {self.asr.last_time:.2f} s")
        if self.follow_up:
            self.follow_up = False
            said_nova = not self.strip(text) or ONLY_NOVA.match(text)     # "Nova" again -> same as waking me up
            if not said_nova and (looks_like_loop(text) or not self.for_me(text)):
                self.log(f"      (follow-up: heard {text[:40]!r}, doesn't look like it's for me - ignored)")
                self.follow_ups = 0
                self.on_event("state", "idle")
                return "wake"
        rest = self.strip(text)
        # one odd word that isn't a command ("nouveau", "Noro") is a mis-heard Nova too
        waiting = self.pending or self.agent.plan_waiting or self.asking     # a lone "Yes." IS the answer then (11 Dec)
        lone_word = (len(rest.split()) == 1 and self.nlu(rest)[0] == "unknown" and not waiting
                     and not self.context.resolve(rest))           # "louder" / "again" after a reply is fine
        if not rest or ONLY_NOVA.match(text) or lone_word:
            # just "Nova" again (I said it twice, or paused) - keep listening once more.
            # (Whisper sometimes hallucinates "NOVA, NOVA, NOVA..." on noise, same thing)
            if self.retried:
                self.log(f"      (only heard {text[:30]!r}, giving up)")
                self.retried = False
                self.on_event("state", "idle")
                return "wake"
            self.log(f"      (only heard {text[:30]!r}, still listening)")
            self.retried = True
            return "confirm"
        self.retried = False
        if looks_like_loop(text):
            self.log(f"      (Whisper got stuck repeating {text[:30]!r} - ignored)")
            self.on_event("state", "idle")
            return "wake"
        self.handle_text(text)
        # a yes / no is expected straight after "are you sure?", and after any other reply I keep
        # listening a few seconds, so "and tomorrow?" works without saying Nova again
        return self.after_reply()

    def mic(self):
        import sounddevice as sd
        q = queue.Queue()

        quiet = [0.0]

        def callback(indata, frames, t, status):
            # drop what the mic hears while I'm talking (and half a second after), right here -
            # otherwise it waits in the queue and I hear my own reply as the next command
            if self.speaker and self.speaker.speaking:
                quiet[0] = time.time() + 0.5
                return
            if time.time() < quiet[0]:
                return
            q.put(indata[:, 0].copy())

        with sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=CHUNK, callback=callback):
            while True:
                yield q.get()

    def run(self):
        self.start()
        self.say("Hi, I'm listening.")
        try:
            self.listen(self.mic())
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()
