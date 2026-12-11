# Voice activity detection - moved out of 01_setup_audio.ipynb so the other
# notebooks can use it. Silero is the main one, the DSP score is the cheap backup.

from collections import deque

import numpy as np
import torch

SR = 16000
BLOCK = 512   # 32 ms, what silero wants at 16 kHz

FREQS = np.fft.rfftfreq(BLOCK, 1 / SR)
SPEECH_BAND = (FREQS >= 300) & (FREQS <= 3400)
WINDOW = np.hanning(BLOCK)

_silero = None


def load_silero():
    global _silero
    if _silero is None:
        from silero_vad import load_silero_vad
        torch.set_num_threads(1)
        _silero = load_silero_vad()
    return _silero


def frame_features(x):
    spec = np.abs(np.fft.rfft(x * WINDOW)) ** 2 + 1e-12
    energy_db = 10 * np.log10(np.mean(x ** 2) + 1e-12)
    band_ratio = spec[SPEECH_BAND].sum() / spec.sum()
    flatness = np.exp(np.mean(np.log(spec))) / np.mean(spec)
    zcr = np.mean(np.abs(np.diff(np.sign(x)))) / 2
    return energy_db, band_ratio, flatness, zcr


def dsp_score(feats, noise_db):
    energy_db, band_ratio, flatness, _ = feats
    snr = energy_db - noise_db
    s = np.clip((snr - 3) / 8, 0, 1)
    s *= np.clip(band_ratio / 0.6, 0, 1)
    s *= np.clip((0.5 - flatness) / 0.4, 0, 1)
    return float(s)


class VoiceDetector:
    """Push 512-sample blocks in, get a finished clip back when someone stops talking.

    defaults are the silero settings that worked in 01 (start 0.5, 2 of 5 blocks, stop 0.25)
    """

    def __init__(self, use_neural=True, start_th=0.5, end_th=0.25, start_frames=2,
                 hangover=0.7, pre_roll=0.4, max_len=15, min_len=0.3, warmup=1.0):
        self.use_neural = use_neural
        self.model = load_silero() if use_neural else None
        self.start_th, self.end_th = start_th, end_th
        self.start_frames = start_frames
        self.hang_blocks = int(hangover * SR / BLOCK)
        self.max_blocks = int(max_len * SR / BLOCK)
        self.min_blocks = int(min_len * SR / BLOCK)
        self.warm_blocks = int(warmup * SR / BLOCK)
        self.warm_db = []
        self.pre = deque(maxlen=int(pre_roll * SR / BLOCK))
        self.noise_db = -60.0
        self.log = []
        self.reset()

    def reset(self):
        self.speaking = False
        self.audio = []
        self.quiet = 0
        self.recent = deque(maxlen=5)
        if self.model is not None:
            self.model.reset_states()

    def score(self, x):
        feats = frame_features(x)
        if self.model is not None:
            s = self.model(torch.from_numpy(x), SR).item()
        else:
            s = dsp_score(feats, self.noise_db)
        return s, feats

    def push(self, x):
        if len(self.warm_db) < self.warm_blocks:
            feats = frame_features(x)
            self.warm_db.append(feats[0])
            self.pre.append(x)
            if self.model is not None:
                self.model(torch.from_numpy(x), SR)
            if len(self.warm_db) == self.warm_blocks:
                self.noise_db = float(np.percentile(self.warm_db, 20))
            self.log.append((0.0, False))
            return None

        s, feats = self.score(x)
        self.recent.append(s > self.start_th)
        self.log.append((s, self.speaking))

        if not self.speaking:
            # drop fast, rise slow
            rate = 0.1 if feats[0] < self.noise_db else 0.005
            self.noise_db += rate * (feats[0] - self.noise_db)
            self.pre.append(x)
            if sum(self.recent) >= self.start_frames:
                self.speaking = True
                self.audio = list(self.pre)
                self.quiet = 0
            return None

        self.noise_db = min(self.noise_db, feats[0])
        self.audio.append(x)
        self.quiet = 0 if s > self.end_th else self.quiet + 1

        if self.quiet >= self.hang_blocks or len(self.audio) >= self.max_blocks:
            voiced = len(self.audio) - self.quiet
            clip = np.concatenate(self.audio)
            self.reset()
            if voiced < self.min_blocks:
                return None
            return clip
        return None
