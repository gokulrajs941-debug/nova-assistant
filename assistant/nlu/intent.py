"""Intent classifier - text from Whisper in, (task, confidence) out.

Trained in notebooks/06_intent_model.ipynb. models/intent.json says which model to use
(bilstm or distilbert) and the confidence threshold.
"""
import os
import re
import json

import numpy as np

os.environ.setdefault("KERAS_BACKEND", "torch")
os.environ.setdefault("KERAS_TORCH_DEVICE", "cpu")

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")


def clean(text):
    # same as in 06, keep them in sync
    text = text.lower().replace("%", " percent")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    text = re.sub(r"^(hey |ok |okay )?(nova|noba|no va)\b", "", text.strip())
    return " ".join(text.split())


class IntentClassifier:
    def __init__(self, model_dir=None, use=None, threshold=None):
        if model_dir is None:            # a retrained copy (weekly learning) wins over the shipped one
            from assistant.paths import model
            model_dir = str(model("intent.json").parent)
        with open(os.path.join(model_dir, "intent.json")) as f:
            self.cfg = json.load(f)
        self.labels = self.cfg["labels"]
        self.use = use or self.cfg["use"]
        self.threshold = self.cfg["threshold"] if threshold is None else threshold

        if self.use == "distilbert":
            import torch
            from transformers import AutoTokenizer, AutoModelForSequenceClassification
            path = os.path.join(model_dir, "intent_distilbert")
            self.torch = torch
            self.tok = AutoTokenizer.from_pretrained(path)
            from assistant.device import best
            self.device = best()
            self.model = AutoModelForSequenceClassification.from_pretrained(path).eval().to(self.device)
        else:
            import keras
            self.maxlen = self.cfg["maxlen"]
            self.w2i = {w: i for i, w in enumerate(self.cfg["vocab"])}
            inp = keras.Input((self.maxlen,), dtype="int32")
            x = keras.layers.Embedding(len(self.w2i), 64, mask_zero=True)(inp)
            x = keras.layers.Bidirectional(keras.layers.LSTM(64))(x)
            x = keras.layers.Dropout(0.4)(x)
            out = keras.layers.Dense(len(self.labels), activation="softmax")(x)
            self.model = keras.Model(inp, out)
            w = np.load(os.path.join(model_dir, "intent_bilstm.weights.npz"))
            self.model.set_weights([w[f"arr_{i}"] for i in range(len(w.files))])

    def probs(self, text):
        text = clean(text)
        if self.use == "distilbert":
            with self.torch.no_grad():
                enc = self.tok([text], truncation=True, max_length=32, return_tensors="pt").to(self.device)
                return self.torch.softmax(self.model(**enc).logits, -1)[0].cpu().numpy()
        ids = [self.w2i.get(w, 1) for w in text.split()][:self.maxlen]
        x = np.zeros((1, self.maxlen), dtype="int32")
        x[0, :len(ids)] = ids
        return self.model.predict(x, verbose=0)[0]

    def best(self, text):
        """top guess even when it's below the threshold: (intent, confidence)"""
        p = self.probs(text)
        i = int(p.argmax())
        return self.labels[i], float(p[i])

    def __call__(self, text):
        """returns (intent, confidence); intent is 'unknown' when not sure"""
        p = self.probs(text)
        i = int(p.argmax())
        if p[i] < self.threshold:
            return "unknown", float(p[i])
        return self.labels[i], float(p[i])
