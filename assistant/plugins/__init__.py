"""Plugins - Nova 2.0's way to grow past the 50 trained tasks (each pack is tried out at the end of the 07 action notebooks).

The 50 core tasks need a trained intent model (200 sentences each, retrain every time).
That doesn't scale to 1,000. A plugin task is just a function + a few example sentences:

    @task("bluetooth_settings", "open bluetooth settings", "my bluetooth settings", group="settings")
    def bluetooth_settings(text):
        ...
        return "Opening Bluetooth settings."

No retraining - the finder (finder.py) matches what I said against every example sentence,
and the AI brain gets the closest few as options when nothing matches well.
Drop a new .py file in this folder and its tasks are there next start.
"""
import importlib
import pkgutil

from .base import TASKS, task, run          # noqa: F401

SKIP = {"base", "finder"}

for m in pkgutil.iter_modules(__path__):
    if m.name not in SKIP and not m.name.startswith("_"):
        importlib.import_module(f"{__name__}.{m.name}")


def count():
    from collections import Counter
    return len(TASKS), Counter(t.group for t in TASKS.values())
