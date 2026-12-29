"""Wellness (14 Dec): Nova looks after me a bit, not just the PC.

Water, breaks after a long sit, 20-20-20 eye rest, a bedtime nudge, and a daily "how are you feeling?".
Everything is a gentle reminder or a tip - Nova is not a doctor and never says it is.
All of it stays on this PC: settings in settings.json, my water + mood log in data/user/wellness.jsonl.

The reminders are all off until I say "turn on wellness reminders". The background part is Wellness.tick(),
called once a minute from the notices loop (core/agent.py). "Sitting" = using the keyboard / mouse
without a 5 minute gap, so stepping away resets it.

Posture (opt-in, "check my posture"): I sit up straight once so Nova learns how my face looks then
(size = how close I am, height in the frame = slouching, eye line = head tilt). After that it grabs one
webcam frame every few minutes and compares. Only those 3 numbers are kept, never a picture.
"""
import ctypes
import json
import re
import time
from datetime import datetime, timedelta

from assistant.actions.productivity import load, save, USER_DIR

from .base import task, numbers

LOG = USER_DIR / "wellness.jsonl"
DEFAULTS = {"water": False, "breaks": False, "eyes": False, "checkin": False, "bedtime": None, "posture": None}

WATER_EVERY = 90        # minutes of PC use between water nudges
SIT_LIMIT = 60          # minutes sat without a 5 minute gap
EYES_EVERY = 20         # the 20-20-20 rule
AWAY = 5 * 60           # seconds with no input = I got up
DAYTIME = (8, 22)       # no water nudges at 2 am

# my words -> 1..5
MOOD_WORDS = {"great": 5, "amazing": 5, "fantastic": 5, "happy": 5, "good": 4, "well": 4, "fine": 3, "okay": 3,
              "ok": 3, "alright": 3, "meh": 2, "tired": 2, "sleepy": 2, "low": 2, "bad": 1, "sad": 1,
              "stressed": 1, "awful": 1, "terrible": 1, "exhausted": 1}


def settings():
    return {**DEFAULTS, **load("settings", {}).get("wellness", {})}


def set_settings(**changes):
    s = load("settings", {})
    s["wellness"] = {**settings(), **changes}
    save("settings", s)


def note(kind, **extra):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "kind": kind, **extra}) + "\n")


def rows(kind, days=7):
    if not LOG.exists():
        return []
    since = (datetime.now() - timedelta(days=days)).isoformat()
    out = []
    with open(LOG, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue         # half-written line from a crash, skip it
            if r.get("kind") == kind and r["at"] >= since:
                out.append(r)
    return out


def idle_seconds():
    """time since the last key press / mouse move (Windows keeps this for the screensaver)"""
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000


def parse_bedtime(text):
    """ "11 pm" -> "23:00", "10:30" -> "22:30" (a bedtime without am/pm is the evening one)"""
    m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", text.lower())
    if not m:
        n = numbers(text)
        if not n:
            return None
        h, mins, half = int(n[0]), 0, None
    else:
        h, mins, half = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").replace(".", "")
    if h > 23 or mins > 59:
        return None
    if half == "pm" and h < 12 or (not half and 6 <= h < 12):
        h += 12
    if h == 12 and half != "pm":          # "bedtime at 12" is midnight, not lunch
        h = 0
    return f"{h:02d}:{mins:02d}"


def nice_clock(hhmm):
    h, m = map(int, hhmm.split(":"))
    return f"{h % 12 or 12}{f':{m:02d}' if m else ''} {'pm' if h >= 12 else 'am'}"


# ---------------------------------------------------------------- posture

POSTURE_EVERY = 3       # minutes between webcam looks
POSTURE_NAG = 30        # minutes between "sit up" nudges
_finder = {}


def face_numbers(frame):
    """one frame -> {"size", "height", "tilt"} for the single face in it, or None"""
    import math
    if frame is None:
        return None
    if "f" not in _finder:
        from assistant.face.detector import FaceFinder
        _finder["f"] = FaceFinder()
    faces = _finder["f"].find(frame)
    if len(faces) != 1:
        return None           # nobody, or someone else is in the shot too - skip this look
    x, y, w, h = faces[0]["box"]
    fh = frame.shape[0]
    tilt = 0.0
    if faces[0]["eyes"]:
        (x1, y1), (x2, y2) = faces[0]["eyes"]
        tilt = abs(math.degrees(math.atan2(y2 - y1, x2 - x1)))
        tilt = min(tilt, 180 - tilt)
    return {"size": h / fh, "height": (y + h / 2) / fh, "tilt": tilt}


def posture_problem(now, good):
    """compare with how I looked sitting up straight -> what's wrong, or None"""
    if now["size"] > good["size"] * 1.3:
        return "close"            # leaning in towards the screen
    if now["height"] > good["height"] + 0.12:
        return "slouch"           # face has dropped in the frame
    if now["tilt"] > good["tilt"] + 15:
        return "tilt"
    return None


POSTURE_TIPS = {"close": "You're leaning in close to the screen. Sit back a little.",
                "slouch": "Looks like you're slouching. Sit up tall and relax your shoulders.",
                "tilt": "Your head's tilted to one side. Straighten up, your neck will thank you."}


def look_once():
    """one webcam frame. If face lock isn't using the camera I close it again, so the light goes off"""
    from assistant.actions import face
    cam = face.camera()
    frame = cam.read()
    guard = face._state.get("guard")
    if not (guard and guard.running):
        cam.close()
    return frame


class Wellness:
    """the once-a-minute part. tick() -> list of (message, speak). Eye rest is a toast only - every
    20 minutes out loud would drive me mad."""

    def __init__(self):
        self.sat_since = None
        self.last = {}            # what -> when it was last said
        self.done_today = {}      # what -> date (bedtime, check-in)
        self.bad_posture = 0      # webcam looks in a row that weren't good

    def due(self, what, every, now):
        last = self.last.get(what)
        return last is None or now - last >= timedelta(minutes=every)

    def tick(self, now=None, idle=None, focus=False):
        now = now or datetime.now()
        idle = idle_seconds() if idle is None else idle
        s = settings()
        out = []

        if idle >= AWAY:                          # I'm away from the desk - that's a break already
            self.sat_since = None
            for k in ("breaks", "eyes"):
                self.last.pop(k, None)
            return out
        if self.sat_since is None:
            self.sat_since = now
            for k in ("water", "eyes", "breaks"):
                self.last.setdefault(k, now)          # first nudge comes after a full stretch, not straight away

        today = now.date()
        if s["checkin"] and self.done_today.get("checkin") != today and now.hour >= 9 and not rows_today("mood", now):
            self.done_today["checkin"] = today
            out.append(("Hi! How are you feeling today, from 1 to 5? Just say: Nova, I feel 4.", True))

        if s["bedtime"]:
            bed = datetime.combine(today, datetime.strptime(s["bedtime"], "%H:%M").time())
            if bed <= now < bed + timedelta(hours=2) and self.done_today.get("bedtime") != today:
                self.done_today["bedtime"] = today
                out.append((f"It's {nice_clock(s['bedtime'])}, your bedtime. Good time to wrap up and get some sleep.", True))

        if s["posture"] and self.due("posture_look", POSTURE_EVERY, now):
            self.last["posture_look"] = now
            out += self.check_posture(s["posture"], now)

        if focus:                                 # don't break up a focus session, it ends with its own break
            return out

        if s["breaks"] and now - self.sat_since >= timedelta(minutes=SIT_LIMIT) and self.due("breaks", SIT_LIMIT, now):
            self.last["breaks"] = now
            mins = int((now - self.sat_since).total_seconds() // 60)
            out.append((f"You've been sitting for {mins} minutes. Stand up and stretch for a couple of minutes.", True))
        elif s["water"] and DAYTIME[0] <= now.hour < DAYTIME[1] and self.due("water", WATER_EVERY, now):
            self.last["water"] = now
            out.append(("Time for some water. Say 'I drank water' and I'll keep count.", True))
        elif s["eyes"] and self.due("eyes", EYES_EVERY, now):
            self.last["eyes"] = now
            out.append(("Eye rest: look at something far away for 20 seconds.", False))
        return out

    def check_posture(self, good, now, frame_numbers=None):
        """frame_numbers is only for testing - normally it's a real webcam frame"""
        m = frame_numbers if frame_numbers is not None else face_numbers(look_once())
        if m is None:
            return []                  # can't see me properly, try again next time
        problem = posture_problem(m, good)
        self.bad_posture = self.bad_posture + 1 if problem else 0
        # 2 bad looks in a row, so leaning in for a second to read something doesn't count
        if self.bad_posture >= 2 and self.due("posture", POSTURE_NAG, now):
            self.last["posture"] = now
            self.bad_posture = 0
            return [(POSTURE_TIPS[problem], True)]
        return []


def rows_today(kind, now=None):
    today = (now or datetime.now()).date().isoformat()
    return [r for r in rows(kind, days=1) if r["at"].startswith(today)]


# ---------------------------------------------------------------- voice tasks

@task("wellness_on", "turn on wellness reminders", "start my health reminders", "remind me to look after myself",
      "remind me to drink water and take breaks", group="wellness")
def wellness_on(text):
    set_settings(water=True, breaks=True, checkin=True)
    return ("Wellness reminders are on. I'll remind you to drink water, take a break after an hour of sitting, "
            "and ask how you're feeling once a day. Say 'remind me to rest my eyes' or 'set my bedtime to 11 pm' for more.")


@task("wellness_off", "turn off wellness reminders", "stop the health reminders", "no more water and break reminders",
      group="wellness")
def wellness_off(text):
    set_settings(**DEFAULTS)
    return "All wellness reminders are off."


@task("eye_rest_on", "remind me to rest my eyes", "turn on eye rest reminders", "twenty twenty twenty rule",
      group="wellness")
def eye_rest_on(text):
    set_settings(eyes=True)
    return "Okay. Every 20 minutes I'll pop up a quiet note to look at something far away for 20 seconds."


@task("eye_rest_off", "turn off eye rest reminders", "stop the eye reminders", group="wellness")
def eye_rest_off(text):
    set_settings(eyes=False)
    return "Eye rest reminders are off."


@task("set_bedtime", "set my bedtime to 11 pm", "remind me to go to sleep at 11", "my bedtime is 10:30",
      "bedtime reminder", group="wellness")
def set_bedtime(text):
    if re.search(r"\b(no|turn off|stop|cancel)\b", text.lower()):
        set_settings(bedtime=None)
        return "Bedtime reminder is off."
    t = parse_bedtime(text)
    if not t:
        return "What time do you want to go to bed? Say something like: set my bedtime to 11 pm."
    set_settings(bedtime=t)
    return f"Got it. At {nice_clock(t)} I'll remind you it's time to wrap up."


@task("drank_water", "i drank water", "i drank a glass of water", "log a glass of water", "i had some water",
      group="wellness")
def drank_water(text):
    n = numbers(text)
    glasses = int(n[0]) if n and 0 < n[0] < 10 else 1
    for _ in range(glasses):
        note("water")
    total = len(rows_today("water"))
    return f"Nice. That's {total} glass{'es' if total != 1 else ''} today."


@task("water_today", "how much water have i had today", "how many glasses of water today", "my water count",
      group="wellness", safe=True)
def water_today(text):
    total = len(rows_today("water"))
    if not total:
        return "You haven't logged any water today. Say 'I drank water' after a glass."
    return f"{total} glass{'es' if total != 1 else ''} of water today."


@task("log_mood", "i feel 4 out of 5", "i'm feeling good today", "log my mood", "i'm feeling tired today",
      "my mood today is 3", group="wellness")
def log_mood(text):
    words = re.findall(r"[a-z]+", text.lower())
    score = next((MOOD_WORDS[w] for w in words if w in MOOD_WORDS), None)
    n = [x for x in numbers(text) if 1 <= x <= 5]
    if n:
        score = int(n[0])
    if score is None:
        return "How are you feeling, from 1 to 5? Say something like: I feel 4."
    note("mood", value=score)
    if score >= 4:
        return "Glad to hear it. Saved."
    if score == 3:
        return "Okay, saved. Hope the day picks up."
    return "Sorry it's a rough one. Saved. A short walk, some water or a chat with a friend can help."


@task("mood_week", "how have i been feeling this week", "my mood this week", "show my mood history",
      group="wellness", safe=True)
def mood_week(text):
    moods = rows("mood", days=7)
    if not moods:
        return "No mood check-ins this week yet. Say 'I feel' and a number from 1 to 5."
    avg = sum(r["value"] for r in moods) / len(moods)
    msg = f"{len(moods)} check-in{'s' if len(moods) != 1 else ''} this week, about {avg:.1f} out of 5 on average."
    low_days = {r["at"][:10] for r in moods if r["value"] <= 2}
    if len(low_days) >= 4:
        # wellness, not a diagnosis - just a kind nudge
        msg += " It's been a heavy week. Talking to someone you trust can really help."
    return msg


@task("wellness_status", "which wellness reminders are on", "show my wellness settings", "what health reminders do i have",
      group="wellness", safe=True)
def wellness_status(text):
    s = settings()
    on = [name for key, name in (("water", "water"), ("breaks", "breaks"), ("eyes", "eye rest"),
                                 ("checkin", "the daily check-in")) if s[key]]
    if s["bedtime"]:
        on.append(f"bedtime at {nice_clock(s['bedtime'])}")
    if s["posture"]:
        on.append("posture checks")
    if not on:
        return "No wellness reminders are on. Say 'turn on wellness reminders' to start."
    return "On right now: " + (on[0] if len(on) == 1 else ", ".join(on[:-1]) + " and " + on[-1]) + "."


@task("posture_on", "check my posture", "watch my posture", "turn on posture reminders", "tell me when i slouch",
      group="wellness")
def posture_on(text):
    import statistics
    from assistant.actions.face import camera
    cam = camera()
    looks = []
    for _ in range(12):                 # ~3 seconds of me sitting up straight
        m = face_numbers(cam.read())
        if m:
            looks.append(m)
        time.sleep(0.25)
    look_once()                         # closes the camera again if face lock isn't on
    if len(looks) < 5:
        return "I couldn't see your face clearly. Sit in front of the camera with some light and say it again."
    good = {k: round(statistics.median(m[k] for m in looks), 4) for k in ("size", "height", "tilt")}
    set_settings(posture=good)
    return ("Got it, that's your good posture. I'll take a quick look with the camera every few minutes "
            "and tell you if you're slouching or leaning in. No pictures are saved. Say 'stop checking my posture' to turn it off.")


@task("posture_off", "stop checking my posture", "turn off posture reminders", "don't watch my posture", group="wellness")
def posture_off(text):
    set_settings(posture=None)
    return "Posture checks are off. The camera won't be used for that any more."
