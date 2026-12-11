# Second check for the wake word. The CNN is cheap and runs all the time, but on my own
# voice it still fires on things like "I'm good" or "progress not found". So when it fires,
# Whisper (base.en, ~0.6 s on CPU) listens to the last 2.5 s and has to actually hear Nova.
#
# Live test #5 (9 Dec): 3/3 false fires while talking ignored, 5/5 Novas kept (after adding "norwa").

import re

import numpy as np

# Whisper writes my "Nova" a few different ways - "nova", "no wa", "norwa", sometimes just "no"
# 10 Dec: medium.en (GPU) spells it more ways - "noah", "nuoba", "noobah", "nooball", "noro".
# Checked against everything the CNN fired on while I was just talking: none of these show up there.
NOVA = re.compile(r"nova|noba|novah|nover|no ?wa|nor ?wa|\bno\b|noah|n[ou]o?ba|noobah|nooball|\bnoro\b|\bnovo\b")


class WhisperCheck:
    def __init__(self, model=None, sr=16000, window_sec=2.5, delay_sec=0.5, asr=None):
        # asr: pass an already loaded transformers pipeline to share it (no point loading Whisper twice)
        from transformers import pipeline, logging
        logging.set_verbosity_error()   # it warns about max_length on every single call
        if asr is None:
            from assistant.asr.transcriber import Transcriber
            asr = Transcriber(model).asr
        self.asr = asr
        self.sr = sr
        self.window = int(window_sec * sr)
        self.delay = int(delay_sec * sr)   # wait a bit after the CNN fires so the word is finished

    def check(self, audio):
        """audio = the last ~2.5 s, ending delay_sec after the CNN fired. returns (ok, text)"""
        audio = np.asarray(audio[-self.window:], dtype=np.float32)
        # max_new_tokens stops whisper from looping "nova nova nova..." for 30 s
        text = self.asr({"raw": audio, "sampling_rate": self.sr},
                        generate_kwargs={"max_new_tokens": 10})["text"].strip().lower()
        return bool(NOVA.search(text)), text
