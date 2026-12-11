"""Small Windows helpers: key presses, typing text, running commands."""
import ctypes
import subprocess
import time
from ctypes import wintypes

user32 = ctypes.windll.user32

KEYEVENTF_KEYUP = 0x2
KEYEVENTF_UNICODE = 0x4

VK = {
    "win": 0x5B, "alt": 0x12, "ctrl": 0x11, "shift": 0x10, "tab": 0x09, "enter": 0x0D,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "f4": 0x73, "f11": 0x7A, "d": 0x44, "m": 0x4D,
    "play_pause": 0xB3, "next": 0xB0, "prev": 0xB1, "stop": 0xB2,
    "vol_mute": 0xAD, "vol_down": 0xAE, "vol_up": 0xAF,
}


def press(*keys):
    """press("win", "d") -> holds win, taps d, lets go"""
    codes = [VK[k] for k in keys]
    for c in codes:
        user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.05)


# SendInput with unicode chars, so any text types correctly whatever the keyboard layout
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("i",)
    _fields_ = [("type", wintypes.DWORD), ("i", _I)]


def type_text(text):
    for ch in text:
        for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            inp = INPUT(type=1)
            inp.ki = KEYBDINPUT(0, ord(ch), flags, 0, None)
            user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        time.sleep(0.005)


def sh(cmd, timeout=20):
    """run a command, return its output as text (no console window popping up)"""
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str),
                       creationflags=subprocess.CREATE_NO_WINDOW, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def powershell(script, timeout=30):
    return sh(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout)
