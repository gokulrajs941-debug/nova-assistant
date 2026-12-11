# Speech to text with Whisper through transformers (faster-whisper won't build on
# Python 3.15 - its "av" dependency has no wheel). Picked the model size in 04.

import re
import time

import numpy as np


class Transcriber:
    def __init__(self, model=None, device=None):
        import torch
        from transformers import pipeline, logging
        from assistant import device as dev
        logging.set_verbosity_error()
        device = device or dev.best()
        model = model or dev.whisper_model()       # medium on the GPU, base on the CPU
        self.name, self.device = model, device
        dtype = torch.float16 if device == "cuda" else torch.float32     # half precision on the GPU, ~2x faster
        self.asr = pipeline("automatic-speech-recognition", model=dev.local_whisper(model), device=device, torch_dtype=dtype)
        self.last_time = 0.0

    def __call__(self, audio, sr=16000, max_new_tokens=60):
        t = time.time()
        text = self.asr({"raw": np.asarray(audio, dtype=np.float32), "sampling_rate": sr},
                        generate_kwargs={"max_new_tokens": max_new_tokens})["text"]
        self.last_time = time.time() - t
        return text.strip()


def strip_wake_word(text):
    # the command recording sometimes starts with the end of "Nova" itself
    return re.sub(r"^\W*(hey\s+)?(nova|no\s?va|no\s?wa|norwa|normal|noah)\b\W*", "", text, flags=re.I).strip()
