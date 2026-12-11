"""PC control tasks - everything that runs locally, no internet needed.

open/close apps, volume, brightness, lock, power, screenshot, battery/cpu/ram, folders, wifi,
bluetooth, recycle bin, windows, typing, dark mode, wallpaper, coin/dice, media keys,
time/date, calculator, cancel, chat.
"""
import os
import re
import ast
import json
import glob
import math
import random
import ctypes
import operator
import datetime
import subprocess
from pathlib import Path

import psutil
from rapidfuzz import process, fuzz

from .base import action
from .winutil import press, type_text, sh, powershell

HOME = Path.home()


def number(text, default=None):
    m = re.search(r"\d+", text or "")
    return int(m.group()) if m else default


def has(text, *words):
    # lower() - Whisper writes "Increase the brightness." with a capital, which used to match nothing (10 Dec)
    text = text.lower()
    return any(re.search(rf"\b{w}\b", text) for w in words)


# ---------------------------------------------------------------- apps

# things Whisper / I say -> what Windows calls them
APP_ALIASES = {
    "chrome": "google chrome", "vs code": "visual studio code", "code": "visual studio code",
    "word": "word", "excel": "excel", "powerpoint": "powerpoint", "edge": "microsoft edge",
    "teams": "microsoft teams", "explorer": "file explorer",
}
# built-ins that aren't always in the start menu list
APP_COMMANDS = {
    "file explorer": "explorer.exe", "settings": "ms-settings:", "calculator": "calc.exe",
    "notepad": "notepad.exe", "paint": "mspaint.exe", "task manager": "taskmgr.exe",
    "camera": "microsoft.windows.camera:", "command prompt": "cmd.exe",
}
# for closing: spoken name -> process name
PROCESS_NAMES = {
    "google chrome": "chrome.exe", "visual studio code": "Code.exe", "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE", "powerpoint": "POWERPNT.EXE", "microsoft edge": "msedge.exe",
    "notepad": "Notepad.exe", "calculator": "CalculatorApp.exe", "spotify": "Spotify.exe",
    "whatsapp": "WhatsApp.exe", "telegram": "Telegram.exe", "discord": "Discord.exe",
    "microsoft teams": "ms-teams.exe", "zoom": "Zoom.exe", "paint": "mspaint.exe",
    "vlc media player": "vlc.exe", "task manager": "Taskmgr.exe", "settings": "SystemSettings.exe",
}
NEVER_CLOSE = {"explorer.exe", "python.exe", "pythonw.exe", "svchost.exe", "csrss.exe", "winlogon.exe", "dwm.exe"}

_start_apps = None


def start_apps():
    """every app in the start menu, name -> AppID. One PowerShell call, cached."""
    global _start_apps
    if _start_apps is None:
        out = powershell("Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress")
        try:
            rows = json.loads(out)
            _start_apps = {r["Name"].lower(): r["AppID"] for r in rows if r.get("Name")}
        except json.JSONDecodeError:
            _start_apps = {}
    return _start_apps


def find_app(name):
    """fuzzy match a spoken app name. returns (display name, how to launch) or None"""
    name = APP_ALIASES.get(name.lower().strip(), name.lower().strip())
    if name in APP_COMMANDS:
        return name, APP_COMMANDS[name]
    apps = start_apps()
    hit = process.extractOne(name, list(apps), scorer=fuzz.WRatio, score_cutoff=80)
    if hit:
        return hit[0], "shell:AppsFolder\\" + apps[hit[0]]
    hit = process.extractOne(name, list(APP_COMMANDS), scorer=fuzz.WRatio, score_cutoff=80)
    if hit:
        return hit[0], APP_COMMANDS[hit[0]]
    return None


@action("open_app")
def open_app(text, slots):
    name = slots.get("app")
    if not name:
        return "Which app should I open?"
    found = find_app(name)
    if not found:
        return f"I couldn't find an app called {name}."
    title, target = found
    if target.startswith("shell:"):
        subprocess.Popen(["explorer.exe", target])
    else:
        os.startfile(target)
    return f"Opening {title}."


@action("close_app")
def close_app(text, slots):
    name = slots.get("app")
    if not name:
        return "Which app should I close?"
    name = APP_ALIASES.get(name, name)
    exe = PROCESS_NAMES.get(name)
    running = {p.info["name"] for p in psutil.process_iter(["name"]) if p.info["name"]}
    if exe is None:
        # guess from running processes: "spotify" -> Spotify.exe
        stems = {Path(n).stem.lower(): n for n in running if n not in NEVER_CLOSE}
        hit = process.extractOne(name.replace(" ", ""), list(stems), scorer=fuzz.WRatio, score_cutoff=85)
        exe = stems[hit[0]] if hit else None
    if exe is None or exe.lower() not in {n.lower() for n in running}:
        return f"{name.capitalize()} isn't open."
    sh(["taskkill", "/IM", exe])          # no /F, so the app can ask to save
    return f"Closing {name}."


# ---------------------------------------------------------------- volume / brightness

def _speakers():
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def get_volume():
    return round(_speakers().GetMasterVolumeLevelScalar() * 100)


def set_volume(level):
    v = _speakers()
    v.SetMute(0, None)
    v.SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100, None)


@action("volume")
def volume(text, slots):
    v = _speakers()
    level = number(slots.get("level"))
    if has(text, "unmute"):
        v.SetMute(0, None)
        return "Sound is back on."
    if has(text, "mute", "silent", "silence"):
        v.SetMute(1, None)
        return "Muted."
    now = get_volume()
    up = has(text, "up", "louder", "increase", "raise")
    down = has(text, "down", "quieter", "lower", "decrease", "softer")
    if level is not None and (has(text, "to") or not (up or down)):
        set_volume(level)                      # "volume 40", "lower the volume to 20"
    elif up:
        set_volume(now + (level or 10))        # "volume up", "louder by 20"
    elif down:
        set_volume(now - (level or 10))
    else:
        return f"Volume is at {now} percent."
    return f"Volume {get_volume()} percent."


@action("brightness")
def brightness(text, slots):
    import screen_brightness_control as sbc
    level = number(slots.get("level"))
    now = sbc.get_brightness(display=0)[0]
    if level is not None:
        new = level
    elif has(text, "up", "brighter", "increase", "raise", "dark"):   # "screen's too dark" -> brighter
        new = now + 20
    elif has(text, "down", "dim", "lower", "decrease", "bright"):     # "it's too bright" -> dimmer
        new = now - 20
    else:
        return f"Brightness is at {now} percent."
    new = max(5, min(100, new))
    sbc.set_brightness(new, display=0)
    return f"Brightness {new} percent."


# ---------------------------------------------------------------- lock / power

@action("lock_pc")
def lock_pc(text, slots):
    ctypes.windll.user32.LockWorkStation()
    return "Locking."


@action("power", confirm=True, question="Are you sure? Say yes to go ahead.")
def power(text, slots):
    what = (slots.get("action") or text).lower()
    if "restart" in what or "reboot" in what:
        sh(["shutdown", "/r", "/t", "5"])
        return "Restarting in 5 seconds."
    if "hibernate" in what:
        sh(["shutdown", "/h"])
        return "Hibernating."
    if "sleep" in what:
        sh("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        return "Going to sleep."
    sh(["shutdown", "/s", "/t", "5"])
    return "Shutting down in 5 seconds."


# ---------------------------------------------------------------- screenshot / status / folders

@action("screenshot")
def screenshot(text, slots):
    from PIL import ImageGrab
    folder = HOME / "Pictures" / "Screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"nova_{datetime.datetime.now():%Y%m%d_%H%M%S}.png"
    ImageGrab.grab(all_screens=True).save(path)
    return f"Screenshot saved in Pictures, Screenshots."


@action("system_status")
def system_status(text, slots):
    parts = []
    bat = psutil.sensors_battery()
    want_pc = has(text, "cpu", "ram", "memory", "computer", "system")
    if bat and (has(text, "battery", "charging") or not want_pc):
        plug = "charging" if bat.power_plugged else "on battery"
        parts.append(f"battery {round(bat.percent)} percent, {plug}")
    if want_pc or not parts:
        parts.append(f"cpu {round(psutil.cpu_percent(interval=0.5))} percent")
        parts.append(f"memory {round(psutil.virtual_memory().percent)} percent used")
    out = ", ".join(parts).replace("cpu", "CPU") + "."
    return out[0].upper() + out[1:]


FOLDERS = {
    "downloads": HOME / "Downloads", "documents": HOME / "Documents", "desktop": HOME / "Desktop",
    "pictures": HOME / "Pictures", "music": HOME / "Music", "videos": HOME / "Videos",
    "d drive": Path("D:/"),
    "c drive": Path("C:/"), "recycle bin": "shell:RecycleBinFolder",
}
if Path("D:/speech").exists():          # my own project folder - only on my PC, not on a customer's
    FOLDERS["speech"] = FOLDERS["project"] = Path("D:/speech")


@action("open_folder")
def open_folder(text, slots):
    name = slots.get("folder") or text
    hit = process.extractOne(name, list(FOLDERS), scorer=fuzz.partial_ratio, score_cutoff=70)
    if not hit:
        return f"I don't know where {name} is."
    target = FOLDERS[hit[0]]
    if isinstance(target, str):
        subprocess.Popen(["explorer.exe", target])
    else:
        os.startfile(target)
    return f"Opening {hit[0]}."


# ---------------------------------------------------------------- wifi / bluetooth

def wifi_state():
    out = sh(["netsh", "wlan", "show", "interfaces"])
    state = re.search(r"^\s*State\s*:\s*(\S+)", out, re.M)
    ssid = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
    return (state.group(1) if state else "unknown"), (ssid.group(1).strip() if ssid else None)


def saved_wifi():
    out = sh(["netsh", "wlan", "show", "profiles"])
    return re.findall(r"All User Profile\s*:\s*(.+)", out)


def is_off(text, slots):
    word = (slots.get("onoff") or text).lower()
    return has(word, "off", "disable", "disconnect", "kill")


@action("wifi")
def wifi(text, slots):
    state, ssid = wifi_state()
    if has(text, "is", "am i", "status") and not slots.get("onoff"):
        return f"Wi-Fi is connected to {ssid}." if state == "connected" else "Wi-Fi is not connected."
    if is_off(text, slots):
        sh(["netsh", "wlan", "disconnect"])
        return "Wi-Fi disconnected."
    if state == "connected":
        return f"Already connected to {ssid}."
    for name in saved_wifi():
        if "successfully" in sh(["netsh", "wlan", "connect", f"name={name.strip()}"]).lower():
            return f"Connecting to {name.strip()}."
    return "I couldn't find a saved Wi-Fi network to connect to."


@action("bluetooth")
def bluetooth(text, slots):
    # turning the radio on/off from python needs the WinRT radio API, which has no 3.15 wheel yet,
    # so for now open the right settings page
    os.startfile("ms-settings:bluetooth")
    return "Here are the Bluetooth settings."


# ---------------------------------------------------------------- bin / windows / typing

@action("empty_bin", confirm=True, question="Empty the recycle bin? This can't be undone. Say yes to go ahead.")
def empty_bin(text, slots):
    # flags: no confirmation box, no progress, no sound
    r = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)
    return "Recycle bin emptied." if r == 0 else "The recycle bin is already empty."


@action("window_control")
def window_control(text, slots):
    if has(text, "desktop", "everything", "all"):
        press("win", "d")
        return "Showing the desktop."
    if has(text, "minimi[sz]e"):
        press("win", "down")
        return "Minimised."
    if has(text, "maximi[sz]e", "bigger"):
        press("win", "up")
        return "Maximised."
    if has(text, "full screen", "fullscreen"):
        press("f11")
        return "Full screen."
    if has(text, "left"):
        press("win", "left")
        return "Snapped left."
    if has(text, "right"):
        press("win", "right")
        return "Snapped right."
    if has(text, "close"):
        press("alt", "f4")
        return "Closed."
    if has(text, "split"):
        press("win", "left")
        return "Snapped left, pick the other window for the right side."
    press("alt", "tab")
    return "Switched window."


@action("type_text")
def type_words(text, slots):
    words = slots.get("dictation")
    if not words:
        return "What should I type?"
    type_text(words)
    return "Typed it."


# ---------------------------------------------------------------- dark mode / wallpaper

THEME_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def set_dark(dark):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, THEME_KEY, 0, winreg.KEY_SET_VALUE) as k:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, 0 if dark else 1)


def is_dark():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, THEME_KEY) as k:
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0


@action("dark_mode")
def dark_mode(text, slots):
    if has(text, "night light", "blue light"):
        os.startfile("ms-settings:nightlight")
        return "Here's the night light setting."
    dark = not (is_off(text, slots) or has(text, "light mode", "light theme"))
    set_dark(dark)
    return "Dark mode on." if dark else "Light mode on."


def get_wallpaper():
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.SystemParametersInfoW(0x73, 512, buf, 0)
    return buf.value


def set_wallpaper(path):
    ctypes.windll.user32.SystemParametersInfoW(20, 0, str(path), 3)


@action("wallpaper")
def wallpaper(text, slots):
    pics = glob.glob(r"C:\Windows\Web\Wallpaper\**\*.jpg", recursive=True)
    pics += glob.glob(str(HOME / "Pictures" / "Wallpapers" / "*.jp*g"))
    current = get_wallpaper()
    pics = [p for p in pics if os.path.normcase(p) != os.path.normcase(current)]
    if not pics:
        return "I couldn't find any wallpapers."
    set_wallpaper(random.choice(pics))
    return "Wallpaper changed."


# ---------------------------------------------------------------- small stuff

@action("random_pick")
def random_pick(text, slots):
    if has(text, "coin", "heads", "tails"):
        return random.choice(["Heads.", "Tails."])
    if has(text, "dice", "die"):
        return f"You rolled a {random.randint(1, 6)}."
    if has(text, "yes or no"):
        return random.choice(["Yes.", "No."])
    nums = [int(n) for n in re.findall(r"\d+", text)]
    lo, hi = (min(nums), max(nums)) if len(nums) >= 2 else (1, nums[0] if nums else 100)
    return f"{random.randint(lo, hi)}."


@action("media_control")
def media_control(text, slots):
    if has(text, "next", "skip"):
        press("next")
        return "Next."
    if has(text, "previous", "back", "last", "again"):
        press("prev")
        return "Previous."
    if has(text, "stop"):
        press("stop")
        return "Stopped."
    press("play_pause")
    return "Okay."


@action("time_date")
def time_date(text, slots):
    now = datetime.datetime.now()
    if has(text, "date", "day", "month", "today"):
        return now.strftime("It's %A, %d %B %Y.").replace(" 0", " ")
    return now.strftime("It's %I:%M %p.").replace("It's 0", "It's ")


# safe calculator: words -> python expression -> walk the AST (no eval)
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.USub: operator.neg, ast.Mod: operator.mod}


def _calc(node):
    if isinstance(node, ast.Expression):
        return _calc(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        if isinstance(node.op, ast.Pow) and abs(_calc(node.right)) > 100:
            raise ValueError("too big")
        return OPS[type(node.op)](_calc(node.left), _calc(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_calc(node.operand))
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "sqrt":
        return math.sqrt(_calc(node.args[0]))
    raise ValueError("can't do that")


def words_to_math(s):
    s = s.lower().replace(",", "")
    s = re.sub(r"(the )?square root of (\d+(\.\d+)?)", r"sqrt(\2)", s)
    s = re.sub(r"(\d+(\.\d+)?) percent of", r"\1 / 100 *", s)
    s = re.sub(r"divide (\d+(\.\d+)?) by", r"\1 /", s)
    for words, sym in [("to the power of", "**"), ("multiplied by", "*"), ("divided by", "/"), ("times", "*"),
                       ("plus", "+"), ("minus", "-"), ("over", "/"), ("x", "*"), ("squared", "** 2"),
                       ("cubed", "** 3"), ("mod", "%")]:
        s = re.sub(rf"\b{words}\b", f" {sym} ", s)
    return re.sub(r"[^0-9+\-*/%().sqrt ]", " ", s).strip()


@action("calculator")
def calculator(text, slots):
    expr = words_to_math(slots.get("expr") or re.sub(r"^.*?(what is|what's|calculate|work out|solve)\s+", "", text))
    value = _calc(ast.parse(expr, mode="eval"))
    value = round(value, 4)
    value = int(value) if value == int(value) else value
    return f"{value:,}." if isinstance(value, int) else f"{value}."


@action("cancel")
def cancel(text, slots):
    return "Okay."


JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I told my computer I needed a break. It said, no problem, I'll go to sleep.",
    "Why was the computer cold? It left its Windows open.",
    "There are 10 kinds of people. Those who understand binary and those who don't.",
    "Why did the neural network break up? It found someone with better weights.",
]


@action("chat")
def chat(text, slots):
    if has(text, "joke", "jokes", "laugh", "funny"):
        return random.choice(JOKES)
    if has(text, "your name", "who are you"):
        return "I'm Nova, your assistant."
    if has(text, "who made you", "who built you", "who created you"):
        return "Gokul built me, step by step."
    if has(text, "what can you do", "help"):
        return "I can open apps, control the volume and brightness, search the web, set reminders, and a lot more. Just ask."
    if has(text, "thank", "thanks"):
        return "You're welcome."
    if has(text, "how are you", "what's up"):
        return "All good, ready when you are."
    if has(text, "morning", "evening", "afternoon", "hello", "hi"):
        return "Hello!"
    if has(text, "awesome", "great", "love you"):
        return "Thank you!"
    return "I'm here."
