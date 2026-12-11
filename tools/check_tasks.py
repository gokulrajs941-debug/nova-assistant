"""Nova's task checker - proves every plugin task is real, different and findable.
    python tools/check_tasks.py          (also run at the end of 07a)

1. different: no two tasks do the same thing (same settings page, same command, same keys in the same app,
   same search url). Same keys in different apps is fine - Ctrl+B in VS Code and in Word do different things.
2. findable: each task's own example sentences lead back to it through the finder.
3. real: every program it starts exists on this PC (or is a Windows built-in), every folder exists,
   and every "safe" task (only reads / does maths) is actually run and has to answer without an error.
"""
import os
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import assistant.plugins as plugins           # noqa: E402
from assistant.plugins import TASKS, run      # noqa: E402

# keys that mean the same in every app (undo, redo, copy, paste, cut, select all) - an app pack repeating one of these is
# a copy. Other keys mean different things in different apps (Ctrl+B = bold in Word, sidebar in VS Code),
# so those count as different tasks.
ANY_APP = "any"
UNIVERSAL = {"ctrl+z", "ctrl+y", "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+a"}    # Ctrl+S is shuffle in Spotify, Ctrl+0 hides a column in Excel...


def check_different():
    seen, dupes = {}, []
    # works-everywhere shortcuts first, so app packs are compared against them whatever order files load in
    for t in sorted(TASKS.values(), key=lambda t: not (t.does[:2] == ("keys", ANY_APP))):
        d = t.does
        if d[0] == "code":
            continue                            # hand-written function - unique by itself
        key = tuple(str(x).lower() for x in d)       # shell:fonts and shell:Fonts are the same folder
        if d[0] == "keys" and d[1] != ANY_APP and d[2] in UNIVERSAL:
            # the same keys as a works-everywhere shortcut = a copy of it
            if ("keys", ANY_APP, d[2].lower()) in seen:
                dupes.append((t.name, seen[("keys", ANY_APP, d[2].lower())], d))
                continue
        if key in seen:
            dupes.append((t.name, seen[key], d))
        else:
            seen[key] = t.name
    return dupes


def check_findable(finder):
    lost = []
    for t in TASKS.values():
        hits = sum(finder.find(s)[0] == t.name for s in t.says)
        if hits == 0:
            lost.append((t.name, t.says[0], finder.find(t.says[0])))
    return lost


def exists(cmd):
    exe = cmd[0]
    if exe in ("explorer", "cmd", "control", "rundll32", "powershell"):
        target = cmd[-1]
        if exe == "explorer" and (":\\" in target or target.startswith("C:")):
            return Path(target).exists(), target
        return True, exe                      # shell:..., ms-...: links and control panel names are built in
    found = shutil.which(exe) or shutil.which(exe + ".exe") or shutil.which(exe + ".msc", path=os.environ["WINDIR"] + r"\System32")
    return bool(found), exe


def check_real():
    from assistant.plugins.base import vk
    missing, failed, ran = [], [], 0
    for t in TASKS.values():
        if t.does[0] == "keys":                 # every key has to be one Windows can actually press
            for chord in t.does[2].split():
                for k in chord.split("+"):
                    try:
                        vk(k)
                    except ValueError:
                        missing.append((t.name, f"key {k!r}"))
        if t.does[0] == "run":
            ok, what = exists(t.does[1:])
            if not ok:
                missing.append((t.name, what))
        if t.safe:
            text = t.says[0]
            reply, _ = run(t.name, text)
            ran += 1
            if reply.startswith("Sorry, that didn't work"):
                failed.append((t.name, text, reply))
    return missing, failed, ran


def main():
    from assistant.plugins.finder import Finder
    t0 = time.time()
    finder = Finder()
    total, groups = plugins.count()
    dupes = check_different()
    lost = check_findable(finder)
    missing, failed, ran = check_real()
    print(f"{total} plugin tasks in {len(groups)} groups")
    print(f"1. duplicates:          {len(dupes)}")
    for d in dupes:
        print("     ", d)
    print(f"2. not findable:        {len(lost)}")
    for x in lost:
        print("     ", x)
    print(f"3. missing programs/keys: {len(missing)}")
    for x in missing:
        print("     ", x)
    print(f"   safe tasks run:      {ran}, failed: {len(failed)}")
    for x in failed:
        print("     ", x)
    print(f"checked in {time.time() - t0:.0f} s")
    return not (dupes or lost or missing or failed)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
