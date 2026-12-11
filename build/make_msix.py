"""Store package (MSIX) from the PyInstaller build.

    venv\\Scripts\\python build\\make_msix.py --name 12345Gokul.Nova --publisher "CN=XXXX-..." --publisher-name "Gokul"

The three values are on Partner Center > Nova > App management > App identity.
Steps: check the build has nothing personal (tools/check_build.py) -> copy manifest + icons next to Nova.exe
-> makeappx pack. No signing needed: the Store signs it after certification.
"""
import argparse
import glob
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from assistant import config                      # noqa: E402
sys.path.insert(0, str(ROOT / "tools"))
from check_build import check                    # noqa: E402


def makeappx():
    hits = sorted(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\makeappx.exe"))
    if not hits:
        sys.exit("makeappx.exe not found - install the Windows SDK")
    return hits[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--publisher", required=True)
    ap.add_argument("--publisher-name", required=True)
    ap.add_argument("--dist", default=str(Path.home() / "NovaBuild" / "dist" / "Nova"))
    ap.add_argument("--out", default=str(Path.home() / "NovaBuild" / "msix"))
    a = ap.parse_args()

    dist = Path(a.dist)
    if check(dist) != 0:
        sys.exit("build has personal or research-only files - not packing it")

    m = (HERE / "msix" / "AppxManifest.xml").read_text(encoding="utf-8")
    m = (m.replace("{IDENTITY_NAME}", a.name).replace("{PUBLISHER}", a.publisher)
          .replace("{PUBLISHER_NAME}", a.publisher_name).replace("{VERSION}", config.VERSION))
    (dist / "AppxManifest.xml").write_text(m, encoding="utf-8")
    shutil.copytree(HERE / "msix" / "Assets", dist / "Assets", dirs_exist_ok=True)

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    pkg = out / f"Nova_{config.VERSION}.0_x64.msix"
    subprocess.run([makeappx(), "pack", "/d", str(dist), "/p", str(pkg), "/o"], check=True)
    print("made", pkg, f"{pkg.stat().st_size / 1e9:.2f} GB")


if __name__ == "__main__":
    main()
