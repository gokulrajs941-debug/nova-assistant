"""Short-term memory of the conversation (Nova 2.0, 17 Dec).

Alexa-style follow-ups. Nova keeps the last few turns for a couple of minutes, so I can say:

    "what's the weather in london"  ->  "and tomorrow?"      -> weather in london tomorrow
                                    ->  "what about paris?"  -> weather in paris
    "turn the volume up"            ->  "a bit more"         -> turn the volume up
    "open notepad"                  ->  "close it"           -> close notepad
    "open spotify"                  ->  "do that again"      -> open spotify

resolve() only rewrites the text into a normal command. The intent model / plugins do the rest,
so nothing new has to be trained. When nothing fits it returns None and the text goes through as it was.
Everything stays in memory, nothing is saved to disk.
"""
import re
import time

KEEP_SECONDS = 120        # older than this and "it" probably isn't about the last thing any more
KEEP_TURNS = 6

DAYS = (r"today|tonight|tomorrow|tomorrow morning|tomorrow night|the weekend|this weekend|next week|"
        r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|yesterday")
DAY = re.compile(rf"\b(on\s+)?({DAYS})\b", re.I)

# "and tomorrow?", "what about paris", "how about in tamil", "and for apple?"
WHAT_ABOUT = re.compile(r"^(and|so|ok|okay)?\s*(what|how)\s+about\s+(.+)$|^and\s+(.+)$", re.I)

# "turn it up", "a bit more", "louder", "lower it", "up a little"
UP = r"up|louder|higher|brighter|more|increase|raise"
DOWN = r"down|quieter|lower|dimmer|darker|less|decrease|softer|reduce"
NUDGE = re.compile(rf"^(please\s+)?((turn|make|put|move|bring|go)\s+)?(it\s+|that\s+)?(a\s+)?(bit|little|tiny bit|lot)?\s*"
                   rf"(?P<dir>{UP}|{DOWN})(\s+it)?(\s+(a\s+)?(bit|little|lot|more|again|please|than that))*$", re.I)
# "make it 40", "set it to 60 percent", "put that on 20"
SET_TO = re.compile(r"^(please\s+)?(make|set|put|turn)\s+(it|that)\s+(to|on|at)?\s*(?P<n>\d{1,3})\s*(%|percent)?$", re.I)

AGAIN = re.compile(r"^(please\s+)?(do (it|that|this) again|again|one more time|once more|same again|"
                   r"do the same( thing)?( again)?|repeat that( command)?)(\s+please)?$", re.I)

# "close it", "search that on youtube", "look it up", "play it again" - the verbs where "it"
# means the thing from last time. "what time is it" / "is it raining" don't have one of these
VERBS = (r"open|close|quit|kill|restart|play|pause|stop|search|google|look|find|show|define|translate|"
         r"spell|minimi[sz]e|maximi[sz]e|snap|pin|read|youtube|wiki|tell me about")
IT = re.compile(rf"\b({VERBS})\b(\s+\w+)?\s+(it|that|this|them)\b|\b(about|for|on)\s+(it|that)\b", re.I)

# which slot is "the thing" last time, first one found wins
THING_SLOTS = ("app", "website", "file", "folder", "music", "video", "word", "query", "topic", "dish",
               "company", "team", "city", "place", "person", "contact", "lang")
VOLUME_LIKE = {"volume": "volume", "brightness": "brightness"}


def words(text):
    return re.sub(r"[^\w\s%']", " ", text.lower()).split()


class Context:
    def __init__(self, keep=KEEP_SECONDS, risky=lambda intent: False):
        self.keep = keep
        self.risky = risky          # app.py's risky_intent - "do that again" never repeats a shutdown
        self.turns = []             # dicts: text, intent, slots, reply, at

    # ---- remembering ----
    def add(self, text, intent, slots=None, reply=""):
        intent = intent.split(":", 1)[1] if intent.startswith(("confirm:", "fix:")) else intent
        self.turns.append({"text": text, "intent": intent, "slots": dict(slots or {}),
                           "reply": reply or "", "at": time.time()})
        self.turns = self.turns[-KEEP_TURNS:]

    def last(self):
        """the last real task (not a plan / steps line), if it's recent enough"""
        for t in reversed(self.turns):
            if time.time() - t["at"] > self.keep:
                return None
            if t["intent"] not in ("plan", "plan?", "steps", "unknown"):
                return t
        return None

    def clear(self):
        self.turns = []

    def recent(self, n=3):
        """the last few turns as plain lines, for the brain's prompt"""
        out = []
        for t in self.turns[-n:]:
            if time.time() - t["at"] <= self.keep and t["reply"]:
                out.append(f"User: {t['text']}\nNova: {t['reply']}")
        return "\n".join(out)

    # ---- the rewriting ----
    def resolve(self, text):
        """follow-up text -> a full command, or None if it doesn't need the last turn"""
        last = self.last()
        if not last or not text.strip():
            return None
        t = text.strip().rstrip("?.!").strip()
        for rule in (self.again, self.nudge, self.set_to, self.what_about, self.pronoun):
            out = rule(t, last)
            if out and out.lower() != t.lower():
                return out
        return None

    def again(self, t, last):
        if AGAIN.match(t) and not self.risky(last["intent"]) and last["intent"] != "repeat":
            return last["text"]

    def nudge(self, t, last):
        m = NUDGE.match(t)
        what = VOLUME_LIKE.get(last["intent"])
        if not m or not what:
            return None
        d = m.group("dir").lower()
        if d in ("more", "less"):           # "a bit more" = same way as last time
            was_down = bool(re.search(rf"\b({DOWN})\b", last["text"], re.I))
            d = "down" if was_down == (d == "more") else "up"
        up = re.fullmatch(UP, d) is not None
        return f"turn the {what} {'up' if up else 'down'}"

    def set_to(self, t, last):
        m = SET_TO.match(t)
        what = VOLUME_LIKE.get(last["intent"])
        if m and what:
            return f"set the {what} to {m.group('n')} percent"

    def what_about(self, t, last):
        m = WHAT_ABOUT.match(t)
        if not m:
            return None
        bit = (m.group(3) or m.group(4) or "").strip()
        if not bit or len(bit.split()) > 5:
            return None
        old = last["text"]
        if DAY.fullmatch(bit) or DAY.fullmatch(re.sub(r"^(for|on)\s+", "", bit)):     # "and tomorrow?"
            day = DAY.search(bit).group(2)
            if day.lower().endswith("day") and day.lower() not in ("today", "yesterday"):
                day = "on " + day             # "weather in london on friday"
            return DAY.sub(day, old, count=1) if DAY.search(old) else f"{old} {day}"
        # "what about paris" -> swap the thing I asked about last time
        plain = re.sub(r"^(in|for|at|on|with|to|of)\s+", "", bit, flags=re.I)
        thing = self.thing(last)
        if thing and re.search(rf"\b{re.escape(thing)}\b", old, re.I):
            return re.sub(rf"\b{re.escape(thing)}\b", plain, old, count=1, flags=re.I)
        if last["intent"] in ("weather", "time_date", "directions") or bit != plain:
            prep = bit.split()[0] if bit != plain else "in"
            return f"{DAY.sub('', old).strip()} {prep} {plain}" + (f" {DAY.search(old).group(2)}" if DAY.search(old) else "")
        return None

    def pronoun(self, t, last):
        thing = self.thing(last)
        if not thing or len(t.split()) > 7 or not IT.search(t):
            return None
        t = re.sub(r"\blook (it|that) up\b", "look up it", t, flags=re.I)     # "look it up" -> "look up <thing>"
        return IT.sub(lambda m: m.group(0)[: m.group(0).lower().rfind(m.group(3) or m.group(5))] + thing, t, count=1)

    @staticmethod
    def thing(last):
        slots = last["slots"]
        for key in THING_SLOTS:
            v = slots.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
        return None
