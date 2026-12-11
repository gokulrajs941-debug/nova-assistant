"""Camera jobs for Nova (11): "who am I", registering a face, and lock-when-I-leave.

    cam = Camera()
    name, why = verify(cam)                 # ("gokul", "ok") / (None, "photo?") ...
    crops = grab_faces(cam, 20)             # for Recognizer.enroll()

    guard = FaceGuard(cam, on_lock=lock, on_stranger=alert)
    guard.start()                           # checks once a second in the background
    guard.stop()

One Camera object is shared, with a lock, so the guard and "who am I" don't fight over the webcam.
"""
import time
import threading
from pathlib import Path

import cv2

from .detector import FaceFinder
from .recognizer import Recognizer
from .liveness import FaceMesh, Challenge

ROOT = Path(__file__).resolve().parents[2]
from assistant.paths import USER
INTRUDER_DIR = USER / "intruders"


class Camera:
    def __init__(self, index=0):
        self.index = index
        self.cam = None
        self.lock = threading.Lock()

    def read(self):
        with self.lock:
            if self.cam is None:
                self.cam = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
                self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                # the first second or two is dark while auto exposure settles. 5 frames wasn't enough:
                # the first face check after starting Nova failed on 11 Dec, every later one passed
                last, start = None, time.time()
                for n in range(90):
                    ok, f = self.cam.read()
                    if not ok:
                        break
                    level = float(f.mean())
                    if n >= 10 and last is not None and abs(level - last) < 1.5 and level > 40:
                        break
                    if time.time() - start > 3:
                        break
                    last = level
            ok, frame = self.cam.read()
            return frame if ok else None

    def close(self):
        with self.lock:
            if self.cam is not None:
                self.cam.release()
                self.cam = None


# loaded once, the first time they're needed
_models = {}

def models():
    if not _models:
        _models.update(finder=FaceFinder(), rec=Recognizer(), mesh=FaceMesh())
    return _models["finder"], _models["rec"], _models["mesh"]


# the hologram window sets these to show the scan live. frames only go to that window, never to disk.
ON_FRAME = None     # ON_FRAME(jpeg data url) about 4 times a second
ON_DONE = None      # ON_DONE(name or None) when the check ends


def live_frame(frame, face):
    """a small mirrored square around the face (or the middle of the picture) as a jpeg data url"""
    import base64
    h, w = frame.shape[:2]
    if face:
        x, y, fw, fh = face["box"]
        side = int(max(fw, fh) * 1.8)
        cx, cy = x + fw // 2, y + fh // 2
    else:
        side, cx, cy = min(h, w), w // 2, h // 2
    side = min(side, h, w)
    x0 = max(0, min(w - side, cx - side // 2))
    y0 = max(0, min(h - side, cy - side // 2))
    crop = cv2.resize(cv2.flip(frame[y0:y0 + side, x0:x0 + side], 1), (320, 320))
    ok, jpg = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return "data:image/jpeg;base64," + base64.b64encode(jpg).decode() if ok else None


def verify(cam, on_prompt=print, show=False, need=0.35, min_frames=4):
    """who is it + are they real. on_prompt(text) gets "blink" etc. so Nova can say it.
    returns (name, "ok") or (None, reason)"""
    finder, rec, mesh = models()
    ch = Challenge()
    on_prompt(ch.prompt)
    said = ch.prompt
    names, start, sent = [], time.time(), 0.0
    try:
        return _check(cam, on_prompt, show, need, finder, rec, mesh, ch, said, names, start, sent, min_frames)
    finally:
        if ON_DONE:
            try:
                ON_DONE(getattr(verify, "result", None))
            except Exception:
                pass


def _check(cam, on_prompt, show, need, finder, rec, mesh, ch, said, names, start, sent, min_frames=4):
    verify.result = None
    scores = []
    verify.stats = {"names": names, "scores": scores}
    while ch.state == "waiting":
        frame = cam.read()
        if frame is None:
            return None, "no camera"
        faces = finder.find(frame)
        if len(faces) > 1:
            return None, "more than one face"
        if faces:
            name, score = rec.who(finder.crop(frame, faces[0]))
            names.append(name)
            scores.append(round(score, 2))
        if ON_FRAME and time.time() - sent > 0.25:
            sent = time.time()
            try:
                url = live_frame(frame, faces[0] if faces else None)
                if url:
                    ON_FRAME(url)
            except Exception:
                pass        # the window closing mid-scan shouldn't break the face check
        ch.push(mesh.measure(frame), time.time() - start)
        if ch.prompt != said and ch.state == "waiting":
            said = ch.prompt
            on_prompt(said)
        if show:
            view = cv2.flip(frame, 1)
            cv2.putText(view, ch.prompt, (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 255), 3)
            cv2.imshow("Nova - face check", cv2.resize(view, (960, 540)))
            cv2.waitKey(1)
    if show:
        cv2.destroyAllWindows()

    verify.last = ch            # keep the last challenge around for debugging (trace, steps)
    if not names:
        return None, "no face"
    # who: the known name seen most. The challenge makes you turn your head, and turned faces score low
    # (SFace likes a straight face), so most frames can be "unknown" even for the owner (11 Dec: the
    # old 70% rule failed GOKUL). A stranger almost never matches a single frame, so a few clear
    # matches with no other known name is enough - and liveness still has to pass.
    known = [n for n in names if n != "unknown"]
    best = max(set(known), key=known.count) if known else "unknown"
    others = len(known) - known.count(best)
    if best == "unknown" or known.count(best) < max(min_frames, need * len(names)) or others > known.count(best) // 3:
        return None, "don't know you"
    if ch.state != "passed":
        return None, "not live"           # right face but no blink / turn = photo or video
    verify.result = best
    return best, "ok"


def grab_faces(cam, n=20, seconds=10, every=0.3, live=None):
    """n face crops of whoever is in front of the camera (one face only).
    live(jpeg data url) gets a small picture ~4 times a second, for the setup screen"""
    finder, _, _ = models()
    crops, last, start, sent = [], 0, time.time(), 0.0
    while len(crops) < n and time.time() - start < seconds:
        frame = cam.read()
        if frame is None:
            break
        faces = finder.find(frame)
        if live and time.time() - sent > 0.25:
            sent = time.time()
            url = live_frame(frame, faces[0] if len(faces) == 1 else None)
            if url:
                live(url)
        if len(faces) == 1 and time.time() - last >= every:
            crops.append(finder.crop(frame, faces[0]))
            last = time.time()
    return crops


class FaceGuard:
    """lock-when-I-leave. Every `every` seconds: is a known face there?
    - nobody for `away` seconds -> on_lock()
    - only strangers for `stranger` seconds -> photo saved, on_stranger(path), on_lock()
    """

    def __init__(self, cam, on_lock, on_stranger=None, away=20, stranger=3, every=1.0):
        self.cam, self.on_lock, self.on_stranger = cam, on_lock, on_stranger or (lambda p: None)
        self.away, self.stranger, self.every = away, stranger, every
        self.thread, self.running = None, False
        self.last_seen = None        # last time a known face was there
        self.log = []                # (time, what) - handy for testing

    def check(self, frame, now):
        finder, rec, _ = models()
        faces = finder.find(frame) if frame is not None else []
        names = [rec.who(finder.crop(frame, f))[0] for f in faces]
        if self.last_seen is None:
            self.last_seen = now
        if any(n != "unknown" for n in names):
            self.last_seen, self.stranger_since = now, None
            return "known"
        if names:       # only strangers
            if getattr(self, "stranger_since", None) is None:
                self.stranger_since = now
            if now - self.stranger_since >= self.stranger:
                INTRUDER_DIR.mkdir(parents=True, exist_ok=True)
                path = INTRUDER_DIR / time.strftime("%Y%m%d_%H%M%S.jpg")
                cv2.imwrite(str(path), frame)
                self.on_stranger(path)
                self.lock_now(now, "stranger")
                return "stranger"
            return "stranger?"
        self.stranger_since = None
        if now - self.last_seen >= self.away:
            self.lock_now(now, "away")
            return "away"
        return "nobody"

    def lock_now(self, now, why):
        self.log.append((now, why))
        self.on_lock(why)
        self.last_seen, self.stranger_since = now, None     # don't lock again straight away

    def loop(self):
        while self.running:
            t = time.time()
            self.check(self.cam.read(), t)
            time.sleep(max(0, self.every - (time.time() - t)))

    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self.loop, daemon=True)
            self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=3)
        self.cam.close()
