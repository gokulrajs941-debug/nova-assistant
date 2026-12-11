"""Finds the plugin task that matches what I said - no training, no download.

TF-IDF over every example sentence (words + bits of words, so "bluetoth" still lands near
"bluetooth"), then cosine similarity. ~1 ms for 1,000 tasks.

The 10k sentences the core intent model was trained on go into the same index, labelled "core".
If the closest sentences are core ones, the trained DistilBERT model handles it like before -
plugins never steal "open chrome" or "set a timer" from it.

    f = Finder()
    f.find("open my bluetooth settings")  # ("bluetooth_settings", 0.83)
    f.top("my earbuds won't connect", 5)  # closest tasks, for the brain to pick from
"""
import json
import re

import numpy as np

from .base import TASKS

# things the core tasks should keep that their training data never had - found by testing
# (without these "print screen" went to the print dialog and "hold the music" stopped it for good)
CORE_EXTRA = ["print screen", "screenshot please", "am i connected to wifi", "is wifi on", "hold the music",
              "pause the song", "hold on pause it"]

STOP = re.compile(r"\b(nova|please|can you|could you|for me|hey|now|quickly|just)\b", re.I)


# more ways people say the same thing - every example gets these too, so 4 examples become ~20
SWAPS = [
    (r"^open ", ["bring up ", "pull up ", "show me ", "take me to ", "launch ", "go to ", "i need ", "where is "]),
    (r"^show ", ["open ", "let me see ", "display "]),
    (r"^what's ", ["what is ", "tell me ", "check "]),
    (r"^how much ", ["check how much ", "tell me how much "]),
    (r"^how many ", ["tell me how many ", "count how many "]),
    (r"^turn on ", ["switch on ", "enable "]),
    (r"^turn off ", ["switch off ", "disable "]),
    (r"^search ", ["look up ", "find "]),
    (r"^make ", ["create "]),
    (r"^convert ", ["change ", "what is "]),
]


def variants(sentence):
    s = sentence.lower()
    out = [s]
    for pat, subs in SWAPS:
        if re.search(pat, s):
            out += [re.sub(pat, sub, s) for sub in subs]
    return out


def clean(text):
    return re.sub(r"\s+", " ", STOP.sub(" ", text.lower())).strip(" .?!")



# words that flip what a command means - found when "play the movie" went to vlc_stop (11 Dec)
OPPOSITES = [("play", "stop"), ("play", "pause"), ("start", "stop"), ("resume", "pause"), ("open", "close"),
             ("show", "hide"), ("on", "off"), ("mute", "unmute"), ("up", "down"), ("increase", "decrease"),
             ("louder", "quieter"), ("next", "previous"), ("enable", "disable"), ("lock", "unlock"),
             ("maximize", "minimize"), ("bigger", "smaller"), ("connect", "disconnect")]

class Finder:
    def __init__(self, core_file=None):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from scipy.sparse import hstack
        self._hstack = hstack
        texts, labels = [], []
        for t in TASKS.values():
            for s in dict.fromkeys(v for say in t.says for v in variants(say)):
                texts.append(clean(s))
                labels.append(t.name)
        for s in self.core_sentences(core_file) + CORE_EXTRA:
            texts.append(clean(s))
            labels.append("core")
        self.labels = np.array(labels)
        self.words = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(texts)
        self.chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(texts)
        self.matrix = self.vec(texts)
        # which sentences have each "opposite" word, so "play the movie" can't land on "stop the movie"
        words = [set(re.findall(r"[a-z]+", t)) for t in texts]
        self.has = {w: np.array([w in ws for ws in words]) for pair in OPPOSITES for w in pair}

    def core_sentences(self, path):
        from pathlib import Path
        from assistant import paths
        # dev: data/processed, installed app: the spec copies it next to the models
        for p in [path, paths.APP / "data" / "processed" / "intents_train.jsonl", paths.MODELS / "intents_train.jsonl"]:
            if p and Path(p).exists():
                return [json.loads(l)["text"] for l in open(p, encoding="utf-8")
                        if json.loads(l)["intent"] != "unknown"]
        return []

    def vec(self, texts):
        from sklearn.preprocessing import normalize
        # words count a bit more than letter chunks - "wifi settings" vs "wifi off" differ by one word
        return normalize(self._hstack([self.words.transform(texts) * 1.2, self.chars.transform(texts)]).tocsr())

    def scores(self, text):
        s = (self.matrix @ self.vec([clean(text)]).T).toarray().ravel()
        said = set(re.findall(r"[a-z]+", clean(text).lower()))
        for a, b in OPPOSITES:
            for mine, other in ((a, b), (b, a)):
                if mine in said and other not in said:
                    # a sentence that says the opposite word (and not mine) is a worse match: same words, other way round
                    s = np.where(self.has[other] & ~self.has[mine], s * 0.5, s)
        return s

    def top(self, text, n=5, plugins_only=True):
        """best score per task, highest first: [(name, score), ...]"""
        s = self.scores(text)
        best = {}
        for i in np.argsort(-s):
            name = self.labels[i]
            if plugins_only and name == "core":
                continue
            if name not in best:
                best[name] = float(s[i])
            if len(best) >= n:
                break
        return sorted(best.items(), key=lambda kv: -kv[1])

    def find(self, text):
        """-> (task, score). task is "core" when a core-intent sentence is the closest match."""
        s = self.scores(text)
        i = int(np.argmax(s))
        return str(self.labels[i]), float(s[i])
