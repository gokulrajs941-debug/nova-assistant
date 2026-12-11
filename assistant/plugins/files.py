"""Files: tidy up, zip, find big or new files. Anything that deletes or moves a lot asks first."""
import os
import re
import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path

from .base import task, start, after, launch

HOME = Path.home()


def shell_folder(name, fallback):
    """the real place - OneDrive often moves Documents / Desktop / Pictures somewhere else"""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, name)[0]))
    except OSError:
        return HOME / fallback


PLACES = {"downloads": shell_folder("{374DE290-123F-4565-9164-39C4925E467B}", "Downloads"),
          "desktop": shell_folder("Desktop", "Desktop"), "documents": shell_folder("Personal", "Documents"),
          "pictures": shell_folder("My Pictures", "Pictures"), "music": shell_folder("My Music", "Music"),
          "videos": shell_folder("My Video", "Videos")}
KINDS = {"Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".svg"},
         "Documents": {".pdf", ".doc", ".docx", ".txt", ".xlsx", ".xls", ".csv", ".pptx", ".ppt", ".md", ".odt"},
         "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm"}, "Music": {".mp3", ".wav", ".flac", ".m4a", ".aac"},
         "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"}, "Installers": {".exe", ".msi", ".msix"},
         "Code": {".py", ".ipynb", ".js", ".html", ".css", ".json", ".cpp", ".java"}}


def place(text, default="downloads"):
    low = text.lower()
    return next((p for k, p in PLACES.items() if k in low or k.rstrip("s") in low), PLACES[default])


def size(b):
    return f"{b / 2**30:.1f} GB" if b > 2**30 else f"{b / 2**20:.0f} MB"


def files(folder, deep=False):
    it = folder.rglob("*") if deep else folder.iterdir()
    for f in it:
        try:
            if f.is_file():
                yield f
        except OSError:
            continue


@task("newest_download", "open the last file i downloaded", "open my latest download", "open the newest download",
      group="files")
def newest_download(text):
    fs = sorted(files(PLACES["downloads"]), key=lambda f: f.stat().st_mtime)
    if not fs:
        return "Downloads is empty."
    start(fs[-1])
    return f"Opening {fs[-1].name}."


@task("newest_screenshot", "open my last screenshot", "show the newest screenshot", group="files")
def newest_screenshot(text):
    from .base import shell_folder, SCREENSHOTS
    folder = shell_folder(SCREENSHOTS, "Pictures/Screenshots")
    fs = sorted(files(folder), key=lambda f: f.stat().st_mtime) if folder.exists() else []
    if not fs:
        return "I can't find any screenshots."
    start(fs[-1])
    return "Here's your latest screenshot."


@task("show_last_download", "show me my last download in the folder", "where's the file i just downloaded", group="files")
def show_last_download(text):
    fs = sorted(files(PLACES["downloads"]), key=lambda f: f.stat().st_mtime)
    if not fs:
        return "Downloads is empty."
    launch("explorer", "/select,", str(fs[-1]))
    return f"It's {fs[-1].name}, I've highlighted it."


@task("big_files", "find big files", "what are my biggest files", "find files bigger than 1 gb",
      "what's eating my disk space in downloads", group="files")
def big_files(text):
    folder = place(text, "downloads") if any(k in text.lower() for k in PLACES) else HOME
    found = sorted(((f.stat().st_size, f) for f in files(folder, deep=True) if "AppData" not in f.parts),
                   reverse=True)[:5]
    if not found:
        return "Nothing big there."
    return "Biggest: " + "; ".join(f"{f.name}, {size(s)}" for s, f in found) + "."


@task("files_today", "what files did i change today", "files from today", "what did i download today", group="files", safe=True)
def files_today(text):
    folder = place(text, "downloads") if any(k in text.lower() for k in PLACES) else PLACES["downloads"]
    since = time.time() - 86400
    new = [f.name for f in files(folder) if f.stat().st_mtime > since]
    if not new:
        return f"Nothing new in {folder.name} today."
    return f"{len(new)} new in {folder.name}: " + ", ".join(new[:5]) + (" and more." if len(new) > 5 else ".")


@task("folder_size", "how big is my documents folder", "size of my desktop folder", "how much space does pictures take",
      group="files", safe=True)
def folder_size(text):
    folder = place(text, "documents")
    return f"{folder.name} is {size(sum(f.stat().st_size for f in files(folder, deep=True)))}."


@task("count_files", "how many files in downloads", "count the files on my desktop", group="files", safe=True)
def count_files(text):
    folder = place(text)
    return f"{sum(1 for _ in files(folder))} files in {folder.name}."


@task("sort_downloads", "sort my downloads", "clean up my downloads folder", "organise downloads into folders",
      "tidy my desktop", group="files", confirm=True,
      question="I'll move the files into folders like Images, Documents and Installers. Okay?")
def sort_downloads(text):
    folder = place(text)
    moved = 0
    for f in files(folder):
        kind = next((k for k, ext in KINDS.items() if f.suffix.lower() in ext), None)
        if not kind or f.name.startswith("~$"):
            continue
        dest = folder / kind
        dest.mkdir(exist_ok=True)
        target = dest / f.name
        if target.exists():
            target = dest / f"{f.stem} ({int(time.time())}){f.suffix}"
        shutil.move(str(f), str(target))
        moved += 1
    return f"Moved {moved} files into folders in {folder.name}." if moved else "Nothing to sort."


@task("old_downloads", "move old downloads to an archive", "archive downloads older than a month", group="files",
      confirm=True, question="Move every download older than 30 days into an Old folder?")
def old_downloads(text):
    folder = PLACES["downloads"]
    old = folder / "Old"
    cutoff = time.time() - 30 * 86400
    n = 0
    for f in files(folder):
        if f.stat().st_mtime < cutoff:
            old.mkdir(exist_ok=True)
            shutil.move(str(f), str(old / f.name))
            n += 1
    return f"Moved {n} old files into Downloads\\Old." if n else "Nothing older than a month."


@task("zip_folder", "zip my documents folder", "make a zip of the desktop", "compress my pictures folder", group="files")
def zip_folder(text):
    folder = place(text, "documents")
    out = HOME / "Desktop" / f"{folder.name} {datetime.now():%Y-%m-%d}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files(folder, deep=True):
            z.write(f, f.relative_to(folder))
    return f"Zipped {folder.name} to {out.name} on your desktop."


@task("unzip_latest", "unzip the file i downloaded", "extract the latest zip", "unzip my last download", group="files")
def unzip_latest(text):
    zips = sorted(PLACES["downloads"].glob("*.zip"), key=lambda f: f.stat().st_mtime)
    if not zips:
        return "No zip files in Downloads."
    dest = zips[-1].with_suffix("")
    with zipfile.ZipFile(zips[-1]) as z:
        z.extractall(dest)
    start(dest)
    return f"Extracted {zips[-1].name}."


@task("new_folder_named", "make a folder called projects on the desktop", "create a new folder named work",
      group="files")
def new_folder_named(text):
    name = after(text, "called", "named")
    name = re.sub(r"\s+(on|in)\s+(the\s+)?(desktop|documents|downloads)$", "", name).strip()
    if not name or re.search(r'[<>:"/\\|?*]', name):
        return "What should the folder be called?"
    folder = place(text, "desktop") / name
    folder.mkdir(exist_ok=True)
    start(folder)
    return f"Made the folder {name}."


@task("empty_folders", "delete empty folders in downloads", "remove empty folders", group="files", confirm=True,
      question="Delete the empty folders in Downloads?")
def empty_folders(text):
    n = 0
    for d in sorted(place(text).rglob("*"), key=lambda p: -len(p.parts)):
        try:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
                n += 1
        except OSError:
            continue
    return f"Removed {n} empty folders." if n else "No empty folders."


@task("show_hidden_files", "show hidden files", "hide hidden files", "show file extensions", "hide file extensions",
      group="files")
def show_hidden_files(text):
    import winreg
    low = text.lower()
    key = "HideFileExt" if "extension" in low else "Hidden"
    show = "show" in low
    value = (0 if show else 1) if key == "HideFileExt" else (1 if show else 2)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                        0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, key, 0, winreg.REG_DWORD, value)
    return f"Done. {'Showing' if show else 'Hiding'} {'file extensions' if key == 'HideFileExt' else 'hidden files'} - refresh Explorer with F5."


@task("clean_temp", "clear temp files", "delete temporary files", "clean my temp folder", group="files", confirm=True,
      question="Delete the files in your Temp folder? Anything still in use is skipped.")
def clean_temp(text):
    temp = Path(os.environ.get("TEMP", HOME / "AppData/Local/Temp"))
    freed = 0
    for f in files(temp, deep=True):
        try:
            s = f.stat().st_size
            f.unlink()
            freed += s
        except OSError:
            continue           # in use
    return f"Freed {size(freed)}."


@task("copy_path", "copy the path of my downloads folder", "copy the desktop folder path", group="files")
def copy_path(text):
    from .base import set_clipboard
    folder = place(text)
    set_clipboard(str(folder))
    return f"Copied the path of {folder.name}."
