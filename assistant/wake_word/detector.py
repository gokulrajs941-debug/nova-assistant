# "Nova" wake word detector - loads the CNN trained in 03 and scores a rolling
# 1.5 s buffer every 100 ms. Same rules as the false alarm test in 03:
# 2 windows in a row above the threshold, then 1.5 s cooldown.

import json
import os

os.environ.setdefault("KERAS_BACKEND", "torch")
os.environ.setdefault("KERAS_TORCH_DEVICE", "cpu")     # always-on tiny model, stays off the GPU

import keras
import librosa
import numpy as np
from keras import layers

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")


def build_model(input_shape):
    # has to match build_model in 03 exactly, the weights are just a list of arrays
    inp = keras.Input(input_shape)
    x = inp
    for i, filters in enumerate([16, 32, 64, 64]):
        x = layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
        x = layers.BatchNormalization()(x)
        x = layers.ReLU()(x)
        if i < 3:
            x = layers.MaxPooling2D(2)(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    out = layers.Dense(1, activation="sigmoid")(x)
    return keras.Model(inp, out)


class WakeWordDetector:
    def __init__(self, name="wake_word_cnn", model_dir=MODEL_DIR, threshold=None,
                 need=2, cooldown_sec=1.5, hop_sec=0.1):
        with open(os.path.join(model_dir, f"{name}.json")) as f:
            self.cfg = json.load(f)
        self.model = build_model(tuple(self.cfg["input_shape"]))
        w = np.load(os.path.join(model_dir, f"{name}.weights.npz"))
        self.model.set_weights([w[f"arr_{i}"] for i in range(len(w.files))])

        self.sr = self.cfg["sr"]
        self.mean = np.array(self.cfg["mean"], dtype=np.float32)[:, None]
        self.std = np.array(self.cfg["std"], dtype=np.float32)[:, None]
        self.threshold = threshold if threshold is not None else self.cfg["threshold"]
        self.need = need
        self.base = (self.threshold, need)      # strict() / relax() move away from this and back
        self.cooldown_blocks = int(cooldown_sec / hop_sec)
        self.buf = np.zeros(int(self.cfg["clip_sec"] * self.sr), dtype=np.float32)
        self.run = 0
        self.cooldown = 0
        self.last_score = 0.0

    def score(self, x):
        m = librosa.feature.melspectrogram(y=x, sr=self.sr, n_fft=self.cfg["n_fft"],
                                           hop_length=self.cfg["hop"], n_mels=self.cfg["n_mels"])
        f = (np.log(m + 1e-6) - self.mean) / self.std
        out = self.model(f[None, ..., None].astype(np.float32), training=False)
        return float(keras.ops.convert_to_numpy(out)[0, 0])     # convert_to_numpy detaches (no torch warning)

    def strict(self, on=True):
        """noisy room (TV, music): ask for a higher score held longer before firing. Whisper still checks after"""
        t, need = self.base
        # replay of 206 saved TV clips vs 212 of my real 'Nova' (11 Dec): 0.5 -> 0.8 cuts TV fires 206 -> 88
        # and real ones only 194 -> 177. need+1 / need+2 cost far more real wakes for less.
        self.threshold, self.need = (max(t, 0.8), need) if on else (t, need)

    def push(self, chunk):
        """feed ~100 ms of audio, returns True when it fires"""
        chunk = np.asarray(chunk, dtype=np.float32)
        self.buf = np.concatenate([self.buf[len(chunk):], chunk])
        if self.cooldown > 0:
            self.cooldown -= 1
            return False
        self.last_score = self.score(self.buf)
        self.run = self.run + 1 if self.last_score >= self.threshold else 0
        if self.run >= self.need:
            self.run = 0
            self.cooldown = self.cooldown_blocks
            return True
        return False
