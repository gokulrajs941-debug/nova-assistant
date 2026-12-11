"""The hologram screen's own features, by voice: colour themes, day/night mood, focus sessions,
a stopwatch, brain or sphere, the startup scene, and a short briefing.

The screen is drawn by the page (assistant/ui/nova.html). These tasks keep the real state here in Python
(focus timer, stopwatch time) and tell the page what to show through ui.bridge.
"""
import datetime as dt
import time

import psutil

from assistant.actions.productivity import load, save, scheduler, say_time
from assistant.ui import bridge

from .base import task

THEMES = ("aurora", "ice", "ember", "emerald")
FOCUS_TEXT = "Focus session done. Take a short break."
watch = {"start": None}


SOUNDS_LIKE = {"amber": "ember", "ambar": "ember", "ember": "ember", "emerald": "emerald", "ice": "ice", "aurora": "aurora"}


def which_theme(text):
    # Whisper often writes "amber" or "ambar" for ember
    return next((t for w, t in SOUNDS_LIKE.items() if w in text.lower()), None)


@task("nova_theme", "change your colours to ember", "ember theme for nova", "amber theme", "ambar theme", "amber mode", "make nova ice blue", "nova colours to emerald",
      "switch your colours to aurora", "change the hologram colours", "use the ice theme on your screen", group="nova")
def nova_theme(text):
    name = which_theme(text)
    if not name:
        return "I have four colour themes: aurora, ice, ember and emerald. Which one?"
    bridge.send("theme", name)
    return f"Switched to the {name} colours."


@task("nova_night", "night mood", "dim your screen nova", "go into night mood", "make your screen calmer for the night",
      group="nova")
def nova_night(text):
    bridge.send("mood", "night")
    return "Night mood on. I'll keep the light soft."


@task("nova_day", "day mood", "go back to day mood", "make your screen bright again nova", group="nova")
def nova_day(text):
    bridge.send("mood", "day")
    return "Day mood on."


@task("nova_mood_auto", "follow the clock for your mood", "set your mood automatically", "auto mood", group="nova")
def nova_mood_auto(text):
    bridge.send("mood", "auto")
    return "Okay, I'll go brighter in the day and softer at night by myself."


def drop_focus_timer():
    items = load("reminders", [])
    keep = [r for r in items if r.get("text") != FOCUS_TEXT]
    save("reminders", keep)
    return len(keep) != len(items)


@task("focus_start", "start focus", "start a focus session", "pomodoro", "start a pomodoro", "focus mode for 25 minutes",
      "help me focus", group="nova")
def focus_start(text):
    drop_focus_timer()
    scheduler.add(dt.datetime.now() + dt.timedelta(minutes=25), FOCUS_TEXT, kind="timer")
    bridge.send("focus", True, 25)
    end = dt.datetime.now() + dt.timedelta(minutes=25)
    return f"Focus on for 25 minutes, until {say_time(end)}. I'll tell you when to take a break."


@task("focus_stop", "stop focus", "end the focus session", "cancel focus", "stop the pomodoro", group="nova")
def focus_stop(text):
    had = drop_focus_timer()
    bridge.send("focus", False)
    return "Focus off." if had else "There's no focus session running."


def nice(secs):
    m, s = divmod(int(secs), 60)
    h, m = divmod(m, 60)
    return " ".join(f"{n} {u}{'s' if n != 1 else ''}" for n, u in [(h, "hour"), (m, "minute"), (s, "second")] if n) or "0 seconds"


@task("stopwatch_start", "start the stopwatch", "start a stopwatch", "start timing me", "time this for me", group="nova")
def stopwatch_start(text):
    watch["start"] = time.time()
    bridge.send("stopwatch", True, int(watch["start"] * 1000))
    return "Stopwatch started."


@task("stopwatch_stop", "stop the stopwatch", "stopwatch stop", "end the stopwatch", "stop timing", group="nova")
def stopwatch_stop(text):
    if not watch["start"]:
        return "The stopwatch isn't running."
    took = time.time() - watch["start"]
    watch["start"] = None
    bridge.send("stopwatch", False)
    return f"Stopwatch stopped at {nice(took)}."


@task("show_brain", "show the brain", "turn into a brain", "become the brain", "brain form", group="nova")
def show_brain(text):
    bridge.send("form", True)
    return "Switching to brain form."


@task("show_sphere", "show the sphere", "turn back into a sphere", "back to the sphere", "sphere form", group="nova")
def show_sphere(text):
    bridge.send("form", False)
    return "Back to the sphere."


@task("replay_intro", "replay your startup", "show the startup again", "play your intro", group="nova")
def replay_intro(text):
    if not bridge.send("intro"):
        return "The startup scene only plays in the hologram window."
    return "Here it is again."


@task("briefing", "brief me", "give me my briefing", "daily briefing", "what's my day like", "morning briefing",
      group="nova", safe=True)
def briefing(text):
    now = dt.datetime.now()
    part = "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening"
    bits = [f"{part}. It's {say_time(now)} on {now.strftime('%A %d %B').replace(' 0', ' ')}."]
    bat = psutil.sensors_battery()
    if bat:
        bits.append(f"Battery is at {round(bat.percent)} percent{' and charging' if bat.power_plugged else ''}.")
    nxt = sorted((r for r in load("reminders", []) if r.get("kind") == "reminder"), key=lambda r: r["when"])
    if nxt:
        when = dt.datetime.fromisoformat(nxt[0]["when"])
        what = nxt[0]["text"].removeprefix("Reminder: ")
        bits.append(f"Your next reminder is to {what} at {say_time(when)}.")
    todo = load("todo", [])
    bits.append(f"You have {len(todo)} thing{'s' if len(todo) != 1 else ''} on your list." if todo else "Your to-do list is clear.")
    if watch["start"]:
        bits.append("The stopwatch is running.")
    return " ".join(bits)
