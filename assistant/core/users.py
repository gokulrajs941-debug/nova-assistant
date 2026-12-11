"""People who use Nova on this PC: first-run setup and the login (face, or a backup PIN).

Everything stays in data/user on this PC:
    users.json            name, PIN hash + salt, theme, when added
    faces/<id>.npy        one face template per person (face/recognizer.py)

The PIN is never stored, only a slow salted hash (PBKDF2, 200k rounds), and 5 wrong PINs
lock the PIN pad for 30 seconds, so nobody can just try all 10,000.
"""
import hashlib
import hmac
import os
import re
import time

from assistant.actions.productivity import load, save

ROUNDS = 200_000
MAX_TRIES, WAIT = 5, 30


def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), ROUNDS).hex()


def user_id(name):
    """'Gokul Raj' -> 'gokul_raj' (also the face template's file name)"""
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")[:30]


# who is logged in, for the rest of Nova (the brain's prompt, "register my face", happy birthday...)
ME = {"id": None, "name": None}


def me_name(default="there"):
    return ME["name"] or default


class Users:
    def __init__(self):
        self.data = load("users", {"people": {}})
        self.tries, self.blocked_until = 0, 0.0
        self._current = None                # who is logged in right now

    @property
    def current(self):
        return self._current

    @current.setter
    def current(self, uid):
        self._current = uid
        p = self.data["people"].get(uid) if uid else None
        ME["id"], ME["name"] = (uid, p["name"]) if p else (None, None)

    def save(self):
        save("users", self.data)

    def people(self):
        return {uid: {"name": p["name"], "theme": p.get("theme", "aurora")} for uid, p in self.data["people"].items()}

    def needs_setup(self):
        return not self.data["people"]

    def add(self, name, pin):
        name = " ".join(name.split())[:40]
        uid = user_id(name)
        if not uid:
            return None, "Please type a name."
        if not re.fullmatch(r"\d{4,8}", pin or ""):
            return None, "The PIN needs 4 to 8 digits."
        if uid in self.data["people"]:
            return None, f"{name} is already set up."
        salt = os.urandom(16).hex()
        self.data["people"][uid] = {"name": name, "salt": salt, "pin": _hash(pin, salt),
                                    "theme": "aurora", "added": time.strftime("%Y-%m-%d")}
        self.save()
        return uid, "ok"

    def check_pin(self, uid, pin):
        """(ok, message)"""
        now = time.time()
        if now < self.blocked_until:
            return False, f"Too many wrong PINs. Try again in {int(self.blocked_until - now) + 1} seconds."
        p = self.data["people"].get(uid)
        if p and hmac.compare_digest(_hash(str(pin), p["salt"]), p["pin"]):
            self.tries, self.current = 0, uid
            return True, f"Welcome back, {p['name']}."
        self.tries += 1
        if self.tries >= MAX_TRIES:
            self.tries, self.blocked_until = 0, now + WAIT
            return False, f"Too many wrong PINs. Wait {WAIT} seconds."
        return False, "That PIN isn't right."

    def face_ok(self, uid):
        if uid in self.data["people"]:
            self.current = uid
            return True
        return False

    def set(self, uid, key, value):
        if uid in self.data["people"] and key in ("theme",):
            self.data["people"][uid][key] = value
            self.save()

    def remove(self, uid):
        from assistant.face.recognizer import FACES_DIR
        self.data["people"].pop(uid, None)
        (FACES_DIR / f"{uid}.npy").unlink(missing_ok=True)
        self.save()
