"""Slot tagger - pulls the details out of a command ("40" -> level, "london" -> city).

Trained in notebooks/06b_slots.ipynb (DistilBERT, one BIO tag per word). The intent from
IntentClassifier goes in front of the sentence as a hint ("volume : set the volume to 40").
"""
import os

import torch
from transformers import AutoTokenizer, AutoModelForTokenClassification

from .intent import clean

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")


class SlotTagger:
    def __init__(self, model_dir=MODEL_DIR):
        path = os.path.join(model_dir, "slots_distilbert")
        self.tok = AutoTokenizer.from_pretrained(path)
        from assistant.device import best
        self.device = best()
        self.model = AutoModelForTokenClassification.from_pretrained(path).eval().to(self.device)
        self.tags = self.model.config.id2label

    @torch.no_grad()
    def tag(self, words, intent):
        prefix = intent.split("_") + [":"]
        off = len(prefix)
        enc = self.tok(prefix + words, is_split_into_words=True, truncation=True, max_length=48,
                       return_tensors="pt").to(self.device)
        pred = self.model(**enc).logits[0].argmax(-1).tolist()
        tags, prev = ["O"] * len(words), None
        for pos, wid in enumerate(enc.word_ids(0)):
            if wid is not None and wid != prev and wid >= off:
                tags[wid - off] = self.tags[pred[pos]]
            prev = wid
        return tags

    def __call__(self, text, intent):
        """returns a dict like {"level": "40"}"""
        words = clean(text).split()
        if not words or intent == "unknown":
            return {}
        slots, name = {}, None
        for w, t in zip(words, self.tag(words, intent)):
            if t == "O":
                name = None
            elif t.startswith("B-") or t[2:] != name:
                name = t[2:]
                slots[name] = w
            else:
                slots[name] += " " + w
        return slots
