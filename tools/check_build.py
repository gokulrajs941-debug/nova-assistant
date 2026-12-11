"""Before uploading a build anywhere: make sure nothing personal or research-only is inside it.

    venv\\Scripts\\python tools\\check_build.py            # checks dist\\Nova
    venv\\Scripts\\python tools\\check_build.py some\\folder

Fails (exit 1) on:
- my own data: face templates (*.npy under a faces folder), users.json (PIN hashes), habits, logs,
  reminders / notes / to-do, intruder photos, the learning log, voice recordings
- research-only models: FaceNet VGGFace2 weights, the LFW-trained Siamese
- the online Sonia voice package (edge_tts)
"""
import sys
import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BAD = {
    "face template": ["*/faces/*.npy"],
    "users / PIN hashes": ["*/users.json"],
    "habits": ["*/habits.jsonl"],
    "logs": ["*/logs/*.log", "nova_*.log"],
    "my notes / reminders / to-do": ["*/reminders.json", "*/todo.json", "*/notes.json", "*/settings.json"],
    "intruder photos": ["*/intruders/*"],
    "learning log": ["*/learning/*"],
    "voice recordings / raw photos": ["*/recordings/*", "*/raw/*"],
    "research-only model": ["*facenet_vggface2*", "*siamese.weights*", "*recognition_facenet*"],
    "online Sonia voice": ["*/edge_tts/*"],
}


def check(folder):
    folder = Path(folder)
    if not folder.exists():
        print(f"{folder} doesn't exist - build first")
        return 2
    hits = []
    for f in folder.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(folder).as_posix()
        for what, pats in BAD.items():
            if any(fnmatch.fnmatch("/" + rel, p) or fnmatch.fnmatch(f.name, p) for p in pats):
                hits.append((what, rel))
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e9
    print(f"{folder}: {size:.2f} GB")
    for what, rel in hits[:15]:
        print(f"  NOT ALLOWED ({what}): {rel}")
    if len(hits) > 15:
        print(f"  ... and {len(hits) - 15} more")
    print("clean - nothing personal or research-only inside" if not hits else f"{len(hits)} problem files")
    return 1 if hits else 0


if __name__ == "__main__":
    import os
    # the build runs in %USERPROFILE%\NovaBuild (nova.iss), the old one in the project's dist\
    default = Path(os.environ.get("USERPROFILE", ROOT)) / "NovaBuild" / "dist" / "Nova"
    if not default.exists():
        default = ROOT / "dist" / "Nova"
    sys.exit(check(sys.argv[1] if len(sys.argv) > 1 else default))
