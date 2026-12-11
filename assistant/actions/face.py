"""Face tasks 31-33 (11): who am I, register a face, lock when I leave."""
import re
import ctypes

from .base import action
from .productivity import load, save, notify

_state = {"cam": None, "guard": None}
SAY = print          # main.py swaps this for the speaker, so "blink" etc. get said out loud


def camera():
    from assistant.face.guard import Camera
    if _state["cam"] is None:
        _state["cam"] = Camera()
    return _state["cam"]


def lock(why):
    ctypes.windll.user32.LockWorkStation()


def stranger_alert(path):
    notify("Nova", f"Someone I don't know was at your PC. Photo saved: {path.name}")


@action("who_am_i")
def who_am_i(text, slots):
    from assistant.face.guard import verify, models
    if not models()[1].known():
        return "I don't know your face yet. Say: register my face."
    name, why = verify(camera(), on_prompt=SAY)
    if name:
        return f"Hi {name.title()}, it's you."
    return {"no camera": "I can't open the camera.",
            "no face": "I can't see anyone.",
            "more than one face": "I can see more than one face. Just one person, please.",
            "not live": "I know that face, but it didn't blink or move. I can't verify a photo.",
            }.get(why, "Sorry, I don't recognise you.")


@action("register_face", confirm=True, question="I need to check it's you first. Ready? Say yes.")
def register_face(text, slots):
    from assistant.face.guard import verify, grab_faces, models
    person = re.sub(r"'s$", "", (slots.get("person") or "").strip().lower())    # "gokul's face" -> gokul
    if not person and re.search(r"\bmy\b|\bme\b", text.lower()):
        from assistant import config
        from assistant.core.users import ME
        person = ME["id"] or config.OWNER_NAME        # "register my face" -> whoever is logged in
    if not person:
        return "Whose face should I learn? Say something like: register Priya."
    if models()[1].known():
        owner, why = verify(camera(), on_prompt=SAY)       # only a verified, live owner can add people
        if not owner:
            return "Sorry, only someone I already know can add a new face."
    # nobody registered yet (fresh install): the first face is the owner, like setting up a phone
    SAY(f"Okay. {person.title()}, look at the camera and move your head a little.")
    crops = grab_faces(camera(), n=20)
    if len(crops) < 10:
        return "I couldn't get a clear look. Try again with one face in front of the camera."
    models()[1].enroll(person, crops)
    return f"Done. I'll recognise {person.title()} from now on."


@action("face_lock")
def face_lock(text, slots):
    from assistant.face.guard import FaceGuard
    t = f"{slots.get('onoff', '')} {text}".lower()
    off = any(w in t for w in ["off", "stop", "disable", "don't", "deactivate"])
    settings = load("settings", {})
    guard = _state["guard"]
    if off:
        if guard:
            guard.stop()
            _state["guard"] = None
        settings["face_lock"] = False
        save("settings", settings)
        return "Okay, I won't lock the PC when you leave."
    from assistant.face.guard import models
    if not models()[1].known():
        return "I don't know your face yet. First say: register my face, and then your name."
    if guard is None:
        _state["guard"] = FaceGuard(camera(), on_lock=lock, on_stranger=stranger_alert)
        _state["guard"].start()
    settings["face_lock"] = True
    save("settings", settings)
    return "Face lock is on. I'll lock the PC if you're away for 20 seconds, or if a stranger sits down."
