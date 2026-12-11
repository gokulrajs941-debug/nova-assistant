"""Nova learning from its own mistakes (Phase 10b). Everything stays on this PC, in data/user/learning/.

What gets saved:
- unknown.jsonl      commands it didn't understand
- fixes.jsonl        my corrections: "no, I meant open chrome" -> (what it heard, the right intent)
- wake_rejected/     2.5 s clips where the wake word CNN fired but Whisper said "not Nova"
                     (either a false alarm or a Nova Whisper mis-heard - useful for retraining later)

    learn = Learning()
    fix = learn.correction("no, I meant open chrome")     # -> "open chrome" or None
    learn.save_fix(heard, intent, slots)
    learn.retrain_due()                                    # a week since last time + enough fixes?
    learn.retrain()                                        # fine-tunes the intent model on the GPU
"""
import re
import json
import time
import shutil
from pathlib import Path

import numpy as np

from assistant.paths import USER, MODELS, APP, FROZEN
DIR = USER / "learning"
MODEL_DIR = MODELS
DATA = APP / "data" / "processed"      # the build ships the intent sentences too
# installed: models/ is read-only, so a retrained model goes to USER/models (paths.model() prefers it)
SAVE_DIR = USER / "models" if FROZEN else MODELS

# "no, I meant open chrome" / "wrong, I said volume 40" / "not that, open chrome"
CORRECTION = re.compile(r"^\W*(no|nope|wrong|not that|that's wrong|that is wrong)\b[\s,.!]*"
                        r"(i meant|i mean|i said|i wanted|meant)?\s*(?P<what>.*)$", re.I)

WEEK = 7 * 24 * 3600
MIN_FIXES = 3
MAX_WAKE_CLIPS = 300


class Learning:
    def __init__(self, folder=DIR):
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "wake_rejected").mkdir(exist_ok=True)

    # ---- saving ----
    def add(self, name, row):
        row = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), **row}
        with open(self.dir / f"{name}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def read(self, name):
        p = self.dir / f"{name}.jsonl"
        if not p.exists():
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def save_unknown(self, text, intent, conf):
        self.add("unknown", {"text": text, "guess": intent, "conf": round(float(conf), 3)})

    def save_fix(self, heard, intent, slots):
        self.add("fixes", {"text": heard, "intent": intent, "slots": slots})

    def save_wake(self, audio, sr, heard):
        import soundfile as sf
        folder = self.dir / "wake_rejected"
        clips = sorted(folder.glob("*.wav"))
        for old in clips[:max(0, len(clips) - MAX_WAKE_CLIPS + 1)]:     # keep the newest few hundred
            old.unlink()
        name = time.strftime("%Y%m%d_%H%M%S")
        sf.write(folder / f"{name}.wav", audio, sr)
        self.add("wakes", {"file": f"{name}.wav", "whisper": heard})

    # ---- corrections ----
    @staticmethod
    def correction(text):
        """'no, I meant open chrome' -> 'open chrome'. None if it isn't a correction"""
        m = CORRECTION.match(text.strip())
        if not m:
            return None
        what = m.group("what").strip(" .!?")
        # needs "I meant / I said" or "wrong / not that" - "no, leave it" is just an answer
        strong = m.group(2) or m.group(1).lower() != "no" and m.group(1).lower() != "nope"
        return what if what and strong else None

    # ---- weekly retrain ----
    def stamp(self):
        p = self.dir / "last_retrain.json"
        return json.load(open(p)) if p.exists() else {"time": 0, "fixes": 0}

    def retrain_due(self):
        s = self.stamp()
        new = len(self.read("fixes")) - s["fixes"]
        return new >= MIN_FIXES and time.time() - s["time"] >= WEEK

    def retrain(self, epochs=2, repeat=20, log=print, model_dir=None):
        """fine-tune the saved intent model with my fixes (each repeated `repeat` times, plus the
        original training data so it doesn't forget). The new model only replaces the old one if
        it still does as well on the real test sentences AND gets my fixes right."""
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        from assistant.nlu.intent import clean
        from assistant.device import best

        fixes = self.read("fixes")
        if not fixes:
            return "no fixes to learn from"
        from assistant.paths import model as find
        src = Path(model_dir) if model_dir else None
        out = Path(model_dir) if model_dir else SAVE_DIR
        out.mkdir(parents=True, exist_ok=True)
        cfg = json.load(open(src / "intent.json" if src else find("intent.json")))
        labels = cfg["labels"]
        l2i = {l: i for i, l in enumerate(labels)}
        fixes = [f for f in fixes if f["intent"] in l2i]

        def rows(name):
            with open(DATA / f"intents_{name}.jsonl", encoding="utf-8") as f:
                return [json.loads(line) for line in f]
        train = rows("train")
        real = rows("real_test")
        X = [clean(r["text"]) for r in train] + [clean(f["text"]) for f in fixes] * repeat
        y = np.array([l2i[r["intent"]] for r in train] + [l2i[f["intent"]] for f in fixes] * repeat)

        device = best()
        path = src / "intent_distilbert" if src else find("intent_distilbert")
        tok = AutoTokenizer.from_pretrained(path)
        model = AutoModelForSequenceClassification.from_pretrained(path).to(device)

        @torch.no_grad()
        def accuracy(texts, want):
            model.eval()
            enc = tok([clean(t) for t in texts], padding=True, truncation=True, max_length=32,
                      return_tensors="pt").to(device)
            pred = model(**enc).logits.argmax(-1).cpu().numpy()
            return float((pred == np.array([l2i[w] for w in want])).mean())

        real_before = accuracy([r["text"] for r in real], [r["intent"] for r in real])
        fix_before = accuracy([f["text"] for f in fixes], [f["intent"] for f in fixes])
        log(f"before: real test {real_before:.1%}, my fixes {fix_before:.1%}")

        opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)   # small steps, it's a top-up
        t0 = time.time()
        for epoch in range(epochs):
            model.train()
            order = np.random.permutation(len(X))
            for i in range(0, len(X), 32):
                idx = order[i:i + 32]
                enc = tok([X[j] for j in idx], padding=True, truncation=True, max_length=32,
                          return_tensors="pt").to(device)
                loss = model(**enc, labels=torch.tensor(y[idx], device=device)).loss
                loss.backward()
                opt.step()
                opt.zero_grad()
            log(f"epoch {epoch + 1} ({time.time() - t0:.0f} s)")

        real_after = accuracy([r["text"] for r in real], [r["intent"] for r in real])
        fix_after = accuracy([f["text"] for f in fixes], [f["intent"] for f in fixes])
        log(f"after:  real test {real_after:.1%}, my fixes {fix_after:.1%}")

        keep = real_after >= real_before - 0.01 and fix_after >= fix_before
        if keep:
            backup = out / "intent_distilbert_previous"
            if backup.exists():
                shutil.rmtree(backup)
            shutil.copytree(path, backup)               # one step back, just in case
            model.cpu().save_pretrained(out / "intent_distilbert")
            tok.save_pretrained(out / "intent_distilbert")
            cfg.setdefault("history", []).append({"at": time.strftime("%Y-%m-%d"), "fixes": len(fixes),
                                                  "real_before": real_before, "real_after": real_after})
            json.dump(cfg, open(out / "intent.json", "w"))
        json.dump({"time": time.time(), "fixes": len(self.read("fixes")), "kept": keep,
                   "real_before": real_before, "real_after": real_after,
                   "fix_before": fix_before, "fix_after": fix_after},
                  open(self.dir / "last_retrain.json", "w"), indent=1)
        return "kept the new model" if keep else "new model was worse, kept the old one"
