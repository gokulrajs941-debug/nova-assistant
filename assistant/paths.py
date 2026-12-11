"""Where things live.

Running from the project (python main.py): everything is under D:\\speech like always.
Installed (Nova.exe in Program Files): the models are read-only next to the exe, so anything Nova
writes - my faces, notes, reminders, logs, learned fixes, a retrained intent model - goes to
%LOCALAPPDATA%\\Nova instead.
"""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)          # True inside the PyInstaller build

# read-only stuff (models/, ui/): the project folder, or the build's _internal folder
APP = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[1]
MODELS = APP / "models"

# things Nova writes
if FROZEN:
    USER = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Nova"
else:
    USER = APP / "data" / "user"
CACHE = USER / "cache" if FROZEN else APP / "data" / "cache"
USER.mkdir(parents=True, exist_ok=True)


def model(name):
    """a model folder - a retrained copy in USER/models wins over the shipped one"""
    mine = USER / "models" / name
    return mine if mine.exists() else MODELS / name


def whisper(name):
    """openai/whisper-medium.en -> the copy shipped in models/whisper/ if there is one,
    otherwise the Hugging Face name (downloads once into the HF cache)"""
    local = MODELS / "whisper" / name.split("/")[-1].replace("whisper-", "")
    return str(local) if local.exists() else name


def local_llm(name):
    """the brain's language model: shipped copy in models/llm/<name> if there is one,
    else the Hugging Face name (from the local cache)"""
    local = MODELS / "llm" / name.split("/")[-1]
    return str(local) if local.exists() else name
