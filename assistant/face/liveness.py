"""Is it a real face in front of the camera, or a photo / phone screen? (11)

A photo can't blink and doesn't turn its head when asked. So:

    mesh = FaceMesh()
    m = mesh.measure(frame)          # {"blink": 0..1, "turn": -1..1} or None if no face

    ch = Challenge()                 # blink + turn a random way, in a random order
    print(ch.prompt)                 # "blink" / "turn your head left" ...
    ch.push(m, t)                    # call every frame -> "waiting" / "passed" / "failed"

blink = MediaPipe face landmarker's eyeBlinkLeft/Right blendshapes (already 0 = open, 1 = shut,
so no EAR maths needed). turn = where the nose tip sits between the two outer eye corners:
0 = straight, + = turned to my left, - = to my right (camera image, not mirrored).
"""
import os
import random

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models", "face")

BLINK_SHUT = 0.45      # eyes count as shut above this
BLINK_OPEN = 0.25      # ... and open again below this
TURN = 0.10            # how far from my straight pose counts as turned
TIME_LIMIT = 12.0      # seconds for the whole challenge (8 was too short live, 10 Dec)


class FaceMesh:
    def __init__(self, model_dir=MODEL_DIR):
        opts = vision.FaceLandmarkerOptions(
            base_options=mpt.BaseOptions(model_asset_path=os.path.join(model_dir, "face_landmarker.task")),
            output_face_blendshapes=True, num_faces=1)
        self.landmarker = vision.FaceLandmarker.create_from_options(opts)

    def measure(self, frame_bgr):
        rgb = np.ascontiguousarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
        r = self.landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        if not r.face_landmarks:
            return None
        b = {c.category_name: c.score for c in r.face_blendshapes[0]}
        p = r.face_landmarks[0]
        # 1 = nose tip, 33 / 263 = outer eye corners
        span = p[263].x - p[33].x
        turn = (p[1].x - p[33].x) / span - 0.5 if abs(span) > 1e-6 else 0.0
        return {"blink": (b["eyeBlinkLeft"] + b["eyeBlinkRight"]) / 2, "turn": float(turn)}


class Challenge:
    STEPS = {"blink": "blink", "left": "turn your head left", "right": "turn your head right"}

    def __init__(self, steps=None, time_limit=TIME_LIMIT, rng=random):
        if steps is None:
            steps = ["blink", rng.choice(["left", "right"])]
            rng.shuffle(steps)
        self.steps = list(steps)
        self.time_limit = time_limit
        self.start = None
        self.base = []          # first few "turn" values = how I normally sit
        self.shut = False
        self.done = []
        self.state = "waiting"
        self.trace = []         # (t, blink, turn) per frame, to see what happened afterwards

    @property
    def prompt(self):
        if self.state != "waiting":
            return self.state
        return self.STEPS[self.steps[len(self.done)]]

    def push(self, m, t):
        """m = FaceMesh.measure() of this frame (None = no face), t = time in seconds"""
        if self.state != "waiting":
            return self.state
        if self.start is None:
            self.start = t
        if t - self.start > self.time_limit:
            self.state = "failed"
            return self.state
        if m is None:
            return self.state
        self.trace.append((round(t - self.start, 2), round(m["blink"], 2), round(m["turn"], 3)))

        if len(self.base) < 5:
            self.base.append(m["turn"])
        straight = float(np.median(self.base))
        step = self.steps[len(self.done)]

        if step == "blink":
            if m["blink"] > BLINK_SHUT:
                self.shut = True
            elif self.shut and m["blink"] < BLINK_OPEN:     # shut, then open again = one blink
                self.done.append(step)
        elif len(self.base) >= 5:
            turned = m["turn"] - straight
            if (step == "left" and turned > TURN) or (step == "right" and turned < -TURN):
                self.done.append(step)
                self.shut = False

        if len(self.done) == len(self.steps):
            self.state = "passed"
        return self.state
