"""Who is this? (10)

    rec = Recognizer()
    name, score = rec.who(crop)           # crop from FaceFinder.crop(); "unknown" below the threshold
    rec.enroll("priya", crops)            # task 32, register a new face - no retraining needed

models/face/recognition.json says which embedder (sface / facenet / siamese) and the threshold.
sface (OpenCV Zoo, Apache 2.0) is the one Nova ships with - FaceNet's VGGFace2 weights are research only,
so they can't go in the Store version (11 Dec).
Templates (one averaged embedding per person) live in data/user/faces/<name>.npy.
"""
import os
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "face"
from assistant.paths import USER
FACES_DIR = USER / "faces"


class Recognizer:
    def __init__(self, model_dir=MODEL_DIR, faces_dir=FACES_DIR):
        with open(Path(model_dir) / "recognition.json") as f:
            self.cfg = json.load(f)
        self.use = self.cfg["use"]
        self.threshold = self.cfg["threshold"]
        self.faces_dir = Path(faces_dir)
        self.faces_dir.mkdir(parents=True, exist_ok=True)

        if self.use == "sface":
            self.model = cv2.dnn.readNetFromONNX(str(Path(model_dir) / "face_recognition_sface_2021dec.onnx"))
        elif self.use == "facenet":
            import torch
            from facenet_pytorch import InceptionResnetV1
            self.torch = torch
            self.model = InceptionResnetV1(pretrained=None).eval()
            weights = torch.load(Path(model_dir) / "facenet_vggface2.pt", map_location="cpu")
            weights = {k: v for k, v in weights.items() if not k.startswith("logits")}   # classifier head, not needed
            self.model.load_state_dict(weights)
            from assistant.device import best
            self.device = best()
            self.model.to(self.device)
        else:
            os.environ.setdefault("KERAS_BACKEND", "torch")
            os.environ.setdefault("KERAS_TORCH_DEVICE", "cpu")
            import keras
            inp = keras.Input((112, 112, 3))
            x = keras.layers.Rescaling(1 / 127.5, offset=-1)(inp)
            for filters in [32, 64, 128, 256]:
                for _ in range(2):
                    x = keras.layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
                    x = keras.layers.BatchNormalization()(x)
                    x = keras.layers.ReLU()(x)
                x = keras.layers.MaxPooling2D()(x)
            x = keras.layers.GlobalAveragePooling2D()(x)
            x = keras.layers.Dropout(0.2)(x)
            x = keras.layers.Dense(128)(x)
            self.model = keras.Model(inp, keras.layers.UnitNormalization()(x))
            w = np.load(Path(model_dir) / "siamese.weights.npz")
            self.model.set_weights([w[f"arr_{i}"] for i in range(len(w.files))])
        self.templates = {p.stem: np.load(p) for p in self.faces_dir.glob("*.npy")}

    def embed(self, crops):
        crops = np.asarray(crops)
        if crops.ndim == 3:
            crops = crops[None]
        if self.use == "sface":
            # whole 112 crop as it is (the tighter crops FaceNet liked scored worse here), RGB, 0-255
            self.model.setInput(cv2.dnn.blobFromImages(list(crops), 1.0, (112, 112), (0, 0, 0), swapRB=True, crop=False))
            e = self.model.forward().reshape(len(crops), -1)
        elif self.use == "facenet":
            inner = self.cfg.get("inner_crop", 92)
            o = (112 - inner) // 2
            x = np.stack([cv2.resize(cv2.cvtColor(c[o:o + inner, o:o + inner], cv2.COLOR_BGR2RGB), (160, 160))
                          for c in crops]).astype(np.float32)
            x = self.torch.from_numpy((x - 127.5) / 128.0).permute(0, 3, 1, 2).to(self.device)
            with self.torch.no_grad():
                e = self.model(x).cpu().numpy()
        else:
            e = self.model.predict(crops.astype(np.float32), verbose=0)
        return e / np.linalg.norm(e, axis=1, keepdims=True)

    def known(self):
        return sorted(self.templates)

    def enroll(self, name, crops):
        """average embedding of a few photos -> saved template"""
        t = self.embed(crops).mean(0)
        t /= np.linalg.norm(t)
        np.save(self.faces_dir / f"{name}.npy", t)
        self.templates[name] = t
        return t

    def save_template(self, name, t):
        t = t / np.linalg.norm(t)
        np.save(self.faces_dir / f"{name}.npy", t)
        self.templates[name] = t

    def forget(self, name):
        (self.faces_dir / f"{name}.npy").unlink(missing_ok=True)
        self.templates.pop(name, None)

    def who(self, crop):
        """returns (name, score); 'unknown' if nobody beats the threshold"""
        if not self.templates:
            return "unknown", 0.0
        e = self.embed(crop)[0]
        name, score = max(((n, float(e @ t)) for n, t in self.templates.items()), key=lambda x: x[1])
        return (name, score) if score >= self.threshold else ("unknown", score)
