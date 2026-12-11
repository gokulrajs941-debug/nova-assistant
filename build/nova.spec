# PyInstaller recipe for Nova.exe  (run: venv\Scripts\pyinstaller build\nova.spec --noconfirm)
# one folder build (dist\Nova\Nova.exe + _internal\) - one-file would unpack 5 GB to temp on every start
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = SPECPATH + "\\.."

import os, fnmatch

# never shipped (Store version, 11 Dec): research-only FaceNet weights, the LFW-trained Siamese, old backups.
# GOKUL's own data is in data\user, which is never in this list - tools\check_build.py checks dist\ afterwards.
NOT_SHIPPED = ["facenet_vggface2.pt", "siamese.weights.npz", "recognition_facenet.json", "*_v1.*"]


def model_files():
    out = []
    for folder, _, files in os.walk(ROOT + "\\models"):
        rel = os.path.relpath(folder, ROOT)
        for f in files:
            if not any(fnmatch.fnmatch(f, pat) for pat in NOT_SHIPPED):
                out.append((os.path.join(folder, f), rel))
    return out


datas = model_files() + [                                # every model except NOT_SHIPPED, incl. models\whisper\*
    (ROOT + "\\assistant\\ui\\nova.html", "assistant\\ui"),
    (ROOT + "\\assistant\\ui\\lib", "assistant\\ui\\lib"),
    (ROOT + "\\data\\processed\\intents_train.jsonl", "data\\processed"),     # for the weekly retrain
    (ROOT + "\\data\\processed\\intents_real_test.jsonl", "data\\processed"),
]
binaries, hidden = [], []

# packages that load files / plugins at runtime - grab all of them
for pkg in ["silero_vad", "mediapipe", "webview", "sounddevice", "_sounddevice_data", "soundfile",
            "_soundfile_data", "screen_brightness_control", "pycaw",
            "comtypes", "clr_loader", "pythonnet", "librosa", "keras",
            "bitsandbytes", "accelerate"]:        # the brain (16): 4-bit CUDA kernels live in bitsandbytes
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    except Exception as e:
        print("skip", pkg, e)

# torchvision's compiled ops (_C_stable.pyd etc) get missed - transformers imports torchvision when it's there
from PyInstaller.utils.hooks import collect_dynamic_libs
binaries += [(src, "torchvision") for src, _ in collect_dynamic_libs("torchvision")]
import glob, os
for f in glob.glob(os.path.join(os.path.dirname(__import__("torchvision").__file__), "*.pyd")):
    binaries.append((f, "torchvision"))

# transformers imports its model classes lazily - only the three I use
hidden += collect_submodules("transformers.models.whisper")
hidden += collect_submodules("transformers.models.distilbert")
hidden += collect_submodules("transformers.models.granite")
hidden += ["transformers.integrations.bitsandbytes", "transformers.quantizers.quantizer_bnb_4bit"]
hidden += collect_submodules("assistant")      # includes assistant.plugins.* (found with pkgutil at start)
# collect_submodules only lists what imports cleanly in its helper process - on 11 Dec that dropped most plugins
# (finder had 7,007 sentences instead of 16,548). So list every assistant .py file by hand as well.
for py in glob.glob(os.path.join(ROOT, "assistant", "**", "*.py"), recursive=True):
    rel = os.path.relpath(py, ROOT)[:-3].replace(os.sep, ".")
    hidden.append(rel[:-9] if rel.endswith(".__init__") else rel)
hidden += collect_submodules("sklearn.feature_extraction") + ["sklearn.preprocessing"]
hidden += ["transformers.pipelines.automatic_speech_recognition"]

a = Analysis(
    [ROOT + "\\main.py"],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["kernels", "edge_tts", "facenet_pytorch", "tensorflow", "jax", "IPython", "jupyter", "notebook", "pytest", "tkinter",
              "pandas"],     # sklearn is needed now - the plugin finder uses its TF-IDF (11 Dec)
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Nova", icon=ROOT + "\\build\\nova.ico",
          console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="Nova", upx=False)
