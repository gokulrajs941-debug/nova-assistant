"""Productivity tasks - reminders, timers/alarms, notes, to-do, email, WhatsApp, calendar.

Everything is stored locally as small JSON files in data/user/ - no accounts, no cloud.
Reminders and timers are checked by a background thread (Scheduler); when one is due it pops up
a Windows notification and beeps. Later main.py will also make Nova say it out loud.

Email and WhatsApp never send by themselves: they open a ready-made draft and I press send.
Names -> email / phone come from data/user/contacts.json.
"""
import os
import re
import json
import time
import threading
import datetime as dt
import webbrowser
from pathlib import Path
from urllib.parse import quote

from rapidfuzz import process, fuzz

from .base import action
from .pc import has
from .winutil import powershell

from assistant.paths import USER as USER_DIR
USER_DIR.mkdir(parents=True, exist_ok=True)


def load(name, default):
    path = USER_DIR / f"{name}.json"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(name, data):
    tmp = USER_DIR / f"{name}.json.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, USER_DIR / f"{name}.json")    # write-then-rename so a crash can't half-write it


def say_time(t):
    now = dt.datetime.now()
    day = "today" if t.date() == now.date() else "tomorrow" if t.date() == now.date() + dt.timedelta(1) \
        else t.strftime("on %A")
    return f"{t.strftime('%I:%M %p').lstrip('0')} {day}"


# ---------------------------------------------------------------- understanding times

WORD_NUMS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty five": 45,
             "half an": 0.5, "half": 0.5, "couple of": 2, "few": 3}
UNITS = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600, "day": 86400}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PARTS_OF_DAY = {"morning": 9, "afternoon": 14, "evening": 18, "tonight": 20, "night": 20, "noon": 12,
                "midday": 12, "midnight": 0}


def parse_duration(text):
    """'5 minutes' / 'an hour and 30 minutes' / '90 seconds' -> seconds, or None"""
    total = 0
    pattern = r"(\d+(?:\.\d+)?|half an|half|a couple of|couple of|a few|few|an|a|one|two|three|four|five|six|" \
              r"seven|eight|nine|ten|fifteen|twenty|thirty|forty five)\s+(second|sec|minute|min|hour|hr|day)s?"
    for num, unit in re.findall(pattern, text):
        num = num.replace("a couple of", "couple of").replace("a few", "few")
        n = float(num) if num[0].isdigit() else WORD_NUMS[num]
        total += n * UNITS[unit]
    if re.search(r"\band a half\b", text):
        unit = re.search(r"(minute|hour)s? and a half", text)
        total += UNITS[unit.group(1)] / 2 if unit else 0
    return total or None


def parse_when(text, now=None):
    """'in 10 minutes', 'at 6 pm', 'at 7 30', 'tomorrow morning', 'on friday at 9', 'tonight' -> datetime"""
    now = now or dt.datetime.now()
    text = text.lower()

    m = re.search(r"\bin\s+(.+)", text)
    if m:
        secs = parse_duration(m.group(1))
        if secs:
            return now + dt.timedelta(seconds=secs)

    day = now.date()
    if "tomorrow" in text:
        day += dt.timedelta(1)
    for i, name in enumerate(DAYS):
        if re.search(rf"\b{name}\b", text):
            ahead = (i - now.weekday()) % 7 or 7
            day = now.date() + dt.timedelta(ahead)
    if "weekend" in text and now.weekday() < 5:
        day = now.date() + dt.timedelta(5 - now.weekday())     # saturday

    hour = minute = None
    m = re.search(r"\b(?:at\s+)?(\d{1,2})(?:[:.\s](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|o'?clock)?\b", text)
    if m and (m.group(2) or m.group(3) or re.search(r"\bat\s+\d", text)):
        hour, minute = int(m.group(1)), int(m.group(2) or 0)
        ampm = (m.group(3) or "").replace(".", "")
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        elif not ampm and hour < 12:
            # "at 6" - guess: evening words or a time that's already gone today -> pm
            if re.search(r"evening|tonight|night|afternoon", text) or \
                    (day == now.date() and dt.datetime.combine(day, dt.time(hour, minute)) <= now and hour + 12 < 24):
                hour += 12
    else:
        for word, h in PARTS_OF_DAY.items():
            if re.search(rf"\b{word}\b", text):
                hour, minute = h, 0
                break

    if hour is None:
        if day != now.date():
            hour, minute = 9, 0           # "on friday" with no time -> 9 am
        else:
            return None
    when = dt.datetime.combine(day, dt.time(hour % 24, minute))
    if when <= now and day == now.date():
        when += dt.timedelta(1)           # "at 7" when it's already 8 -> tomorrow
    return when


# ---------------------------------------------------------------- the scheduler

def notify(title, message):
    """Windows toast notification + a beep. Uses PowerShell's own app id so it shows on Windows 11."""
    import winsound
    title, message = title.replace("'", "''"), message.replace("'", "''")
    script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$x = $t.GetElementsByTagName('text')
$x.Item(0).AppendChild($t.CreateTextNode('{title}')) > $null
$x.Item(1).AppendChild($t.CreateTextNode('{message}')) > $null
$id = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($t))
"""
    threading.Thread(target=powershell, args=(script,), daemon=True).start()
    for _ in range(3):
        winsound.Beep(880, 250)
        time.sleep(0.1)


class Scheduler:
    """checks data/user/reminders.json every second. on_due(item) is called when one is due."""

    def __init__(self, on_due=None):
        self.on_due = on_due or (lambda item: notify("Nova", item["text"]))
        self.lock = threading.Lock()
        self.thread = None
        self.running = False

    def add(self, when, text, kind="reminder"):
        with self.lock:
            items = load("reminders", [])
            stamp = when.isoformat(timespec="seconds")
            if any(r["when"] == stamp and r["kind"] == kind for r in items):
                return          # same alarm twice (I repeated myself) - keep one
            items.append({"when": when.isoformat(timespec="seconds"), "text": text, "kind": kind})
            save("reminders", items)

    def pending(self):
        return sorted(load("reminders", []), key=lambda r: r["when"])

    def tick(self):
        now = dt.datetime.now()
        with self.lock:
            items = load("reminders", [])
            due = [r for r in items if dt.datetime.fromisoformat(r["when"]) <= now]
            if due:
                save("reminders", [r for r in items if r not in due])
        for r in due:
            self.on_due(r)

    def _loop(self):
        while self.running:
            try:
                self.tick()
            except Exception as e:            # keep the thread alive whatever happens
                print("scheduler:", e)
            time.sleep(1)

    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()
        return self

    def stop(self):
        self.running = False


scheduler = Scheduler()     # main.py calls scheduler.start(); the actions only add to the file


# ---------------------------------------------------------------- reminders / timers

@action("reminder")
def reminder(text, slots):
    task = slots.get("task")
    if not task:
        m = re.search(r"\bto\s+(.+?)(\s+(at|in|on|tomorrow|tonight)\b.*)?$", text)
        task = m.group(1) if m else None
    if not task:
        return "What should I remind you about?"
    when = parse_when(slots.get("time") or text)
    if when is None:
        when = dt.datetime.now() + dt.timedelta(hours=1)
        scheduler.add(when, f"Reminder: {task}")
        return f"I'll remind you to {task} in an hour. Tell me a time if you want a different one."
    scheduler.add(when, f"Reminder: {task}")
    return f"Okay, I'll remind you to {task} at {say_time(when)}."


@action("timer")
def timer(text, slots):
    if has(text, "alarm", "wake me"):
        when = parse_when(slots.get("time") or text)
        if when is None:
            return "What time should the alarm be?"
        scheduler.add(when, "Alarm! Time to get up." if "wake" in text else "Alarm.", kind="alarm")
        return f"Alarm set for {say_time(when)}."
    secs = parse_duration(slots.get("duration") or text)
    if not secs:
        return "How long should the timer be?"
    scheduler.add(dt.datetime.now() + dt.timedelta(seconds=secs), "Time's up!", kind="timer")
    mins, s = divmod(int(secs), 60)
    h, mins = divmod(mins, 60)
    nice = " ".join(f"{n} {u}{'s' if n != 1 else ''}" for n, u in [(h, "hour"), (mins, "minute"), (s, "second")] if n)
    return f"Timer set for {nice}."


# ---------------------------------------------------------------- notes / to-do

@action("voice_note")
def voice_note(text, slots):
    note = slots.get("note")
    if not note:
        m = re.search(r"\b(note that|note|write this down|down)\s+(.+)$", text)
        note = m.group(2) if m and m.group(2) not in ("please", "now") else None
    if not note:
        return "What should I write down?"
    notes = load("notes", [])
    notes.append({"time": dt.datetime.now().isoformat(timespec="minutes"), "text": note})
    save("notes", notes)
    return "Noted."


@action("read_notes")
def read_notes(text, slots):
    notes = load("notes", [])
    if not notes:
        return "You don't have any notes yet."
    last = notes[-1:] if has(text, "last", "latest") else notes[-3:]
    said = ". ".join(n["text"] for n in reversed(last))
    more = f" You have {len(notes)} notes in total." if len(notes) > len(last) else ""
    return f"Your latest notes: {said}.{more}"


@action("todo")
def todo(text, slots):
    items = load("todo", [])
    task = slots.get("task")
    if task and has(text, "done", "finished", "completed", "remove", "delete", "tick off", "cross off"):
        hit = process.extractOne(task, [i["text"] for i in items], scorer=fuzz.WRatio, score_cutoff=70)
        if not hit:
            return f"{task} isn't on your list."
        items = [i for i in items if i["text"] != hit[0]]
        save("todo", items)
        return f"Ticked off {hit[0]}."
    if task:
        items.append({"text": task, "added": dt.date.today().isoformat()})
        save("todo", items)
        return f"Added {task} to your list."
    if not items:
        return "Your to-do list is empty."
    return f"You have {len(items)} thing{'s' if len(items) != 1 else ''} to do: " + ", ".join(i["text"] for i in items) + "."


# ---------------------------------------------------------------- email / whatsapp

def find_contact(name, need):
    """contacts.json: {"mum": {"email": ..., "phone": "+44..."}, ...} -> the value or None"""
    contacts = load("contacts", {})
    if not name or not contacts:
        return None, None
    hit = process.extractOne(name.lower().replace("my ", ""), list(contacts), scorer=fuzz.WRatio, score_cutoff=80)
    if not hit:
        return None, None
    return hit[0], contacts[hit[0]].get(need)


@action("send_email")
def send_email(text, slots):
    who = slots.get("contact")
    name, email = find_contact(who, "email")
    if not email:
        return f"I don't have an email address for {who or 'them'}. Add it to data/user/contacts.json."
    body = slots.get("message") or ""
    subject = body[:40] if body else ""
    os.startfile(f"mailto:{email}?subject={quote(subject)}&body={quote(body)}")
    return f"I've opened an email to {name}. Check it and press send."


@action("whatsapp")
def whatsapp(text, slots):
    who = slots.get("contact")
    name, phone = find_contact(who, "phone")
    if not phone:
        return f"I don't have a number for {who or 'them'}. Add it to data/user/contacts.json."
    msg = slots.get("message") or ""
    phone = re.sub(r"[^\d]", "", phone)
    webbrowser.open(f"whatsapp://send?phone={phone}&text={quote(msg)}")
    return f"Message to {name} is ready in WhatsApp. Press enter to send it."


# ---------------------------------------------------------------- calendar

def day_from(text):
    now = dt.date.today()
    if "tomorrow" in text:
        return now + dt.timedelta(1)
    for i, name in enumerate(DAYS):
        if re.search(rf"\b{name}\b", text):
            return now + dt.timedelta((i - now.weekday()) % 7 or 7)
    return now


@action("calendar")
def calendar(text, slots):
    events = load("calendar", [])
    if has(text, "add", "schedule", "put", "book", "create"):
        when = parse_when(" ".join(filter(None, [slots.get("day"), slots.get("time")])) or text)
        if when is None:
            return "When is the meeting?"
        what = "Meeting"
        m = re.search(r"\b(?:add|schedule|book|put)\s+(?:a|an)?\s*(.+?)\s+(?:on|at|tomorrow|today|this|next)\b", text)
        if m:
            what = m.group(1).strip().capitalize()
        events.append({"when": when.isoformat(timespec="minutes"), "what": what})
        save("calendar", events)
        scheduler.add(when - dt.timedelta(minutes=10), f"{what} in 10 minutes")
        return f"Added {what.lower()} at {say_time(when)}. I'll remind you 10 minutes before."
    week = has(text, "week")
    start = day_from((slots.get("day") or "") + " " + text) if not week else dt.date.today()
    end = start + dt.timedelta(7 if week else 1)
    todays = sorted((e for e in events if start <= dt.datetime.fromisoformat(e["when"]).date() < end),
                    key=lambda e: e["when"])
    label = "this week" if week else "today" if start == dt.date.today() else \
        "tomorrow" if start == dt.date.today() + dt.timedelta(1) else start.strftime("on %A")
    if not todays:
        return f"Nothing on your calendar {label}."
    said = ", ".join(f"{e['what']} at {dt.datetime.fromisoformat(e['when']).strftime('%I:%M %p').lstrip('0')}"
                     for e in todays)
    return f"{label.capitalize()} you have {said}."
