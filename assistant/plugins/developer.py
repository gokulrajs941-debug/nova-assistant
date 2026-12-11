"""Developer: my own coding bits. Everything here only reads or opens things - installs and kills ask first."""
import json
import shutil
import os
import re
import socket
import subprocess
import webbrowser
from pathlib import Path

from .base import task, launch, run_cmd, start, after, numbers

PROJECT = Path(__file__).resolve().parents[2]       # D:\speech when running from source


@task("open_vscode", "open vs code", "open visual studio code", "start vs code", group="developer")
def open_vscode(text):
    launch("cmd", "/c", "code")
    return "Opening VS Code."


@task("open_nova_project", "open the nova project in vs code", "open my voice assistant code", group="developer")
def open_nova_project(text):
    launch("cmd", "/c", "code", str(PROJECT))
    return "Opening the Nova project."


@task("git_status", "git status", "what have i changed in the code", "any uncommitted changes", group="developer", safe=True)
def git_status(text):
    out = run_cmd(["git", "-C", str(PROJECT), "status", "--short"])
    if not out:
        return "Everything's committed."
    names = [l.split(maxsplit=1)[-1] for l in out.splitlines()]      # " M file" / "?? file"
    return f"{len(names)} changed files, like {', '.join(names[:3])}."


@task("git_log", "what did i commit today", "last commit", "show my recent commits", group="developer", safe=True)
def git_log(text):
    out = run_cmd(["git", "-C", str(PROJECT), "log", "-3", "--pretty=%s (%cr)"])
    return ("Last commits: " + "; ".join(out.splitlines())) if out else "No commits yet."


@task("pip_list_count", "how many python packages do i have", "pip list", group="developer", safe=True)
def pip_list_count(text):
    out = run_cmd(["python", "-m", "pip", "list", "--format=json"], timeout=60)
    try:
        return f"{len(json.loads(out))} packages installed."
    except json.JSONDecodeError:
        return "I couldn't run pip."


@task("package_version", "what version of torch do i have", "which numpy version", "is transformers installed",
      group="developer", safe=True)
def package_version(text):
    from importlib.metadata import version, PackageNotFoundError
    name = after(text, "version of", "which", "is").split()[0] if after(text, "version of", "which", "is") else ""
    name = re.sub(r"[^a-z0-9_\-]", "", name.lower())
    try:
        return f"{name} {version(name)}."
    except PackageNotFoundError:
        return f"{name} isn't installed."


@task("cuda_check", "is cuda working", "can python see my gpu", "is the gpu available for torch", group="developer", safe=True)
def cuda_check(text):
    import torch
    if not torch.cuda.is_available():
        return "No, torch can't see the GPU."
    return f"Yes, {torch.cuda.get_device_name(0)}, torch {torch.__version__}."


@task("port_check", "is port 8000 free", "what's running on port 3000", "check port 5000", group="developer", safe=True)
def port_check(text):
    n = [int(x) for x in numbers(text) if 0 < x < 65536]
    if not n:
        return "Which port?"
    s = socket.socket()
    try:
        busy = s.connect_ex(("127.0.0.1", n[0])) == 0
    finally:
        s.close()
    return f"Port {n[0]} is {'in use' if busy else 'free'}."


@task("open_localhost", "open localhost 8000", "open my local server", "open localhost", group="developer")
def open_localhost(text):
    n = [int(x) for x in numbers(text) if 0 < x < 65536]
    webbrowser.open(f"http://localhost:{n[0] if n else 8000}")
    return f"Opening localhost {n[0] if n else 8000}."


@task("ping_host", "ping google", "ping github.com", "is github down", group="developer", safe=True)
def ping_host(text):
    host = after(text, "ping", "is").split()[0] if after(text, "ping", "is") else "google.com"
    host = host if "." in host else host + ".com"
    out = run_cmd(["ping", "-n", "2", host], timeout=15)
    m = re.search(r"Average = (\d+)ms", out)
    return f"{host} answered in {m.group(1)} milliseconds." if m else f"{host} isn't answering."


@task("dns_lookup", "look up the ip of google.com", "dns lookup github.com", group="developer", safe=True)
def dns_lookup(text):
    host = next((w for w in text.split() if "." in w), "")
    if not host:
        return "Which website?"
    try:
        return f"{host} is {socket.gethostbyname(host)}."
    except socket.gaierror:
        return f"I couldn't find {host}."


@task("open_jupyter", "open jupyter", "start jupyter lab", group="developer")
def open_jupyter(text):
    launch("cmd", "/c", "start", "jupyter", "lab")
    return "Starting Jupyter."


@task("open_terminal", "open windows terminal", "open a terminal here", group="developer")
def open_terminal(text):
    launch("cmd", "/c", "start", "wt")
    return "Opening Windows Terminal."


@task("open_wsl", "open wsl", "open ubuntu", "start linux", group="developer")
def open_wsl(text):
    launch("cmd", "/c", "start", "wsl")
    return "Opening WSL."


@task("docker_ps", "docker ps", "which containers are running", group="developer", safe=True)
def docker_ps(text):
    if not shutil.which("docker"):
        return "Docker isn't installed on this PC."
    out = run_cmd(["docker", "ps", "--format", "{{.Names}}"])
    return f"Running: {', '.join(out.splitlines())}." if out else "No containers running, or Docker isn't on."


@task("count_code_lines", "how many lines of code in nova", "count my lines of code", group="developer", safe=True)
def count_code_lines(text):
    n = sum(len(f.read_text(encoding="utf-8", errors="ignore").splitlines()) for f in (PROJECT / "assistant").rglob("*.py"))
    return f"Nova's package is {n:,} lines of Python."


@task("python_docs", "open the python docs", "python documentation", group="developer")
def python_docs(text):
    webbrowser.open("https://docs.python.org/3/")
    return "Opening the Python docs."


@task("my_github", "open my github", "my github repos", group="developer")
def my_github(text):
    webbrowser.open("https://github.com/")
    return "Opening GitHub."
