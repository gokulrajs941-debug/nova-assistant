"""The plugin task registry + small helpers every pack uses."""
import os
import re
import subprocess
import time
from dataclasses import dataclass, field

TASKS = {}


@dataclass
class Task:
    name: str
    fn: callable
    says: list = field(default_factory=list)     # example sentences - what the finder matches against
    group: str = "misc"
    confirm: bool = False
    question: str = ""
    does: tuple = ()        # what it actually does, e.g. ("keys", "vscode", "ctrl+`") - the checker uses it
    safe: bool = False      # only reads / works something out, so the checker may really run it


def task(name, *says, group="misc", confirm=False, question="", does=None, safe=None):
    def wrap(fn):
        if name in TASKS:
            raise ValueError(f"two plugin tasks called {name}")
        is_safe = fn.__globals__.get("SAFE", False) if safe is None else safe     # a pack can say SAFE = True
        TASKS[name] = Task(name, fn, list(says), group, confirm, question,
                           tuple(does) if does else ("code", fn.__module__, fn.__qualname__), is_safe)
        return fn
    return wrap


def add(name, fn, says, group, confirm=False, question="", does=None, safe=False):
    """same as @task but for tasks made in a loop (settings pages, folders...)"""
    task(name, *says, group=group, confirm=confirm, question=question, does=does, safe=safe)(fn)


def shell_folder(name, fallback):
    """where Windows really keeps a user folder - OneDrive often moves them (and renames: "Screenshots 1")"""
    import winreg
    from pathlib import Path
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, name)[0]))
    except OSError:
        return Path.home() / fallback


SCREENSHOTS = "{B7BEDE81-DF94-4682-A7D8-57A52620B86F}"


def run(name, text, confirmed=False):
    """-> (reply, needs_confirm), same shape as actions.run"""
    t = TASKS.get(name)
    if t is None:
        return "Sorry, I can't do that yet.", False
    if t.confirm and not confirmed:
        return t.question or "Are you sure?", True
    try:
        return t.fn(text), False
    except Exception as e:      # one broken plugin never takes Nova down
        return f"Sorry, that didn't work. {type(e).__name__}: {e}", False


# ---------------------------------------------------------------- helpers

def start(target):
    """open a file / folder / ms-settings: page / url with whatever Windows uses for it"""
    os.startfile(target)


def launch(*cmd):
    subprocess.Popen(list(cmd), creationflags=subprocess.CREATE_NO_WINDOW)


def run_cmd(cmd, timeout=20):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str),
                       creationflags=subprocess.CREATE_NO_WINDOW, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip()


def powershell(script, timeout=30):
    return run_cmd(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout)


WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
         "forty": 40, "fifty": 50, "hundred": 100, "a": 1, "an": 1, "a couple": 2, "a few": 3}


def numbers(text):
    """every number in what I said, words too: "two and 3.5" -> [2, 3.5]"""
    out = []
    for w in re.findall(r"-?\d+(?:[.,]\d+)?|\b(?:" + "|".join(k for k in WORDS if " " not in k and len(k) > 2) + r")\b",
                        text.lower()):
        w = w.replace(",", "")
        out.append(WORDS[w] if w in WORDS else float(w) if "." in w else int(w))
    return out


def nice(x):
    """12.0 -> "12", 3.14159 -> "3.14", 1234567 -> "1,234,567" """
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    if isinstance(x, int):
        return f"{x:,}"
    return f"{x:,.2f}".rstrip("0").rstrip(".") if abs(x) >= 0.01 else f"{x:.3g}"


def after(text, *words):
    """the bit after a keyword: after("spell necessary", "spell") -> "necessary" """
    for w in words:
        m = re.search(rf"\b{w}\b\s*(.+)", text, re.I)
        if m:
            return m.group(1).strip(" .?!")
    return ""


def clipboard():
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    k.GlobalLock.restype = wintypes.LPVOID
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    u.GetClipboardData.restype = wintypes.HANDLE
    for _ in range(5):                       # another app can hold the clipboard for a moment
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return ""
    try:
        h = u.GetClipboardData(13)           # CF_UNICODETEXT
        if not h:
            return ""
        p = k.GlobalLock(h)
        text = ctypes.wstring_at(p) if p else ""
        k.GlobalUnlock(h)
        return text
    finally:
        u.CloseClipboard()


def set_clipboard(text):
    # Set-Clipboard handles unicode fine and saves me 30 lines of GlobalAlloc code
    p = subprocess.run(["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"], input=text, text=True,
                       encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
    return p.returncode == 0


# ---- keys: press("ctrl", "shift", "t") ----
VK = {"win": 0x5B, "alt": 0x12, "ctrl": 0x11, "shift": 0x10, "tab": 0x09, "enter": 0x0D, "esc": 0x1B,
      "space": 0x20, "back": 0x08, "delete": 0x2E, "home": 0x24, "end": 0x23, "pgup": 0x21, "pgdn": 0x22,
      "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "prtsc": 0x2C,
      "plus": 0xBB, "minus": 0xBD, "period": 0xBE, "comma": 0xBC, "semicolon": 0xBA,
      "`": 0xC0, "grave": 0xC0, "/": 0xBF, "\\": 0xDC, "'": 0xDE, "[": 0xDB, "]": 0xDD,
      "mute": 0xAD, "voldown": 0xAE, "volup": 0xAF, "playpause": 0xB3, "nexttrack": 0xB0,
      "prevtrack": 0xB1, "stoptrack": 0xB2, "browserback": 0xA6, "browserfwd": 0xA7, "browserrefresh": 0xA8}


def vk(key):
    if key in VK:
        return VK[key]
    if len(key) == 1 and key.isalnum():
        return ord(key.upper())
    if re.fullmatch(r"f\d{1,2}", key):
        return 0x6F + int(key[1:])
    raise ValueError(key)


def press_seq(spec):
    """chords one after another: "ctrl+k z" = Ctrl+K, let go, then Z (VS Code style)"""
    for chord in spec.split():
        press(*chord.split("+"))
        time.sleep(0.05)


def press(*keys):
    import ctypes
    u = ctypes.windll.user32
    codes = [vk(k) for k in keys]
    for c in codes:
        u.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        u.keybd_event(c, 0, 2, 0)
    time.sleep(0.05)


def focus(*names):
    """bring the first window whose title contains one of the names to the front -> True if found.
    Spotify / VLC only listen to their shortcuts when they're the window in front."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if not u.IsWindowVisible(hwnd):
            return True
        n = u.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(hwnd, buf, n + 1)
            if any(x.lower() in buf.value.lower() for x in names):
                found.append(hwnd)
                return False
        return True

    u.EnumWindows(each, 0)
    if not found:
        return False
    u.ShowWindow(found[0], 9)                  # restore if minimised
    press("alt")                               # Windows only lets you steal focus after a key press
    u.SetForegroundWindow(found[0])
    time.sleep(0.15)
    return True


def window_title():
    import ctypes
    u = ctypes.windll.user32
    h = u.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(h, buf, 512)
    return buf.value


def app_keys(app, titles, table, group, launch_hint=""):
    """a pack of shortcuts for one app: table = {name: (keys, reply, [sentences])}.
    The app's window is brought to the front first (shortcuts only go to the window in front)."""
    def make(keys, reply):
        def go(text):
            if not any(t.lower() in window_title().lower() for t in titles) and not focus(*titles):
                return f"{app} isn't open.{' ' + launch_hint if launch_hint else ''}"
            if isinstance(keys, str):
                press_seq(keys)          # "ctrl+k z"
            else:
                press(*keys)
            return reply
        return go

    for name, (keys, reply, says) in table.items():
        combo = keys if isinstance(keys, str) else "+".join(keys)
        add(name, make(keys, reply), says, group, does=("keys", app.lower(), combo))
