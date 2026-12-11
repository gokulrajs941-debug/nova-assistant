"""PC control: quick answers about this PC. "how much battery", "what's my ip", "how long has it been on"."""
import os
import platform
import socket
import time

import psutil

SAFE = True       # every task here only reads or works something out - the checker runs them all

from .base import task, run_cmd, nice


def gb(b):
    return f"{b / 2**30:.1f} GB"


@task("battery_level", "how much battery", "battery level", "battery percentage", "how much charge is left",
      "is it charging", "how long will my battery last", group="pc info")
def battery_level(text):
    b = psutil.sensors_battery()
    if b is None:
        return "This PC doesn't have a battery."
    msg = f"Battery is at {b.percent:.0f} percent"
    if b.power_plugged:
        return msg + " and charging."
    if b.secsleft and b.secsleft > 0:
        h, m = divmod(b.secsleft // 60, 60)
        msg += f", about {h} hours {m} minutes left" if h else f", about {m} minutes left"
    return msg + "."


@task("cpu_usage", "cpu usage", "how busy is the processor", "what's my cpu at", "processor usage", group="pc info")
def cpu_usage(text):
    return f"The processor is at {psutil.cpu_percent(interval=0.5):.0f} percent."


@task("ram_usage", "ram usage", "how much memory am i using", "how much ram is free", "memory usage", group="pc info")
def ram_usage(text):
    m = psutil.virtual_memory()
    return f"{m.percent:.0f} percent of memory used, {gb(m.available)} free out of {gb(m.total)}."


@task("disk_space", "how much disk space", "how much space is left", "free space on c", "is my drive full",
      "storage left", group="pc info")
def disk_space(text):
    out = []
    for p in psutil.disk_partitions():
        if "cdrom" in p.opts or not p.fstype:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        out.append(f"{p.mountpoint[0]} drive has {gb(u.free)} free")
    return ", ".join(out) + "." if out else "I couldn't read the drives."


@task("uptime", "how long has my pc been on", "uptime", "when did i last restart", "how long since reboot", group="pc info")
def uptime(text):
    s = time.time() - psutil.boot_time()
    d, rest = divmod(int(s), 86400)
    h, m = rest // 3600, rest % 3600 // 60
    return f"It's been on for {f'{d} day{"s" if d > 1 else ""}, ' if d else ''}{h} hours and {m} minutes."


@task("local_ip", "what's my ip address", "my ip", "local ip address", "ip address of this pc", group="pc info")
def local_ip(text):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))         # no packet is sent, it just picks the right network card
        return f"Your local IP is {s.getsockname()[0]}."
    except OSError:
        return "You're not connected to a network."
    finally:
        s.close()


@task("public_ip", "what's my public ip", "my external ip", "public ip address", "what ip does the internet see",
      group="pc info")
def public_ip(text):
    import requests
    return f"Your public IP is {requests.get('https://api.ipify.org', timeout=5).text}."


@task("wifi_name", "which wifi am i on", "what network am i connected to", "wifi name", "my wifi network name",
      group="pc info")
def wifi_name(text):
    for line in run_cmd("netsh wlan show interfaces").splitlines():
        if line.strip().startswith("SSID") and "BSSID" not in line:
            return f"You're on {line.split(':', 1)[1].strip()}."
    return "You're not on Wi-Fi."


@task("internet_check", "am i online", "is the internet working", "check my internet", "am i connected to the internet",
      group="pc info")
def internet_check(text):
    t = time.time()
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3).close()
    except OSError:
        return "No, the internet isn't working right now."
    return f"Yes, you're online. Ping about {(time.time() - t) * 1000:.0f} milliseconds."


@task("windows_version", "what windows version", "which version of windows", "windows build", group="pc info")
def windows_version(text):
    return f"Windows {platform.release()}, build {platform.version().split('.')[-1]}."


@task("pc_name", "what's my computer called", "pc name", "computer name", "my username", group="pc info")
def pc_name(text):
    return f"This PC is {platform.node()}, signed in as {os.environ.get('USERNAME', 'you')}."


@task("gpu_info", "what graphics card do i have", "gpu usage", "how much vram is free", "gpu memory", group="pc info")
def gpu_info(text):
    out = run_cmd("nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu "
                  "--format=csv,noheader,nounits")
    if not out:
        return "I couldn't read the graphics card."
    name, use, used, total, temp = [x.strip() for x in out.splitlines()[0].split(",")]
    return f"{name}: {use} percent busy, {int(used) / 1024:.1f} of {int(total) / 1024:.1f} GB used, {temp} degrees."


@task("cpu_name", "what processor do i have", "cpu model", "how many cores", group="pc info")
def cpu_name(text):
    name = run_cmd(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"]) or platform.processor()
    return f"{name.strip()}, {psutil.cpu_count(logical=False)} cores, {psutil.cpu_count()} threads."


@task("screen_resolution", "what's my screen resolution", "screen size in pixels", "display resolution", group="pc info")
def screen_resolution(text):
    import ctypes
    u = ctypes.windll.user32
    u.SetProcessDPIAware()
    return f"{u.GetSystemMetrics(0)} by {u.GetSystemMetrics(1)}."


@task("top_memory_app", "what's using all my memory", "which app uses the most ram", "biggest app in memory",
      group="pc info")
def top_memory_app(text):
    ps = sorted(psutil.process_iter(["name", "memory_info"]), key=lambda p: p.info["memory_info"].rss if p.info["memory_info"] else 0)
    p = ps[-1].info
    return f"{p['name']} is using the most, {gb(p['memory_info'].rss)}."


@task("top_cpu_app", "what's slowing my pc down", "which app uses the most cpu", "what's using the processor",
      group="pc info")
def top_cpu_app(text):
    procs = list(psutil.process_iter(["name"]))
    for p in procs:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(0.5)
    best = max(((p.cpu_percent(None) if p.is_running() else 0, p.info["name"]) for p in procs
                if p.info["name"] not in ("System Idle Process", "Idle")), default=(0, "nothing"))
    return f"{best[1]} is using the most, {best[0] / psutil.cpu_count():.0f} percent."


@task("app_count", "how many apps are running", "how many programs are open", "number of processes", group="pc info")
def app_count(text):
    return f"{len(psutil.pids())} processes are running."


@task("cpu_temperature", "cpu temperature", "how hot is my pc", "is my laptop overheating", group="pc info")
def cpu_temperature(text):
    out = run_cmd(["powershell", "-NoProfile", "-Command",
                   "(Get-CimInstance -Namespace root/wmi MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue).CurrentTemperature | Select -First 1"])
    try:
        return f"About {int(out) / 10 - 273.15:.0f} degrees."
    except ValueError:
        g = gpu_info(text)
        return "Windows won't tell me the CPU temperature without admin. " + (g if "degrees" in g else "")


@task("python_version", "what python version", "which python is nova running on", group="pc info")
def python_version(text):
    return f"Python {platform.python_version()}."


@task("disk_usage_folder", "how big is my downloads folder", "size of downloads", "how much space do downloads take",
      group="pc info")
def disk_usage_folder(text):
    from pathlib import Path
    total = sum(f.stat().st_size for f in (Path.home() / "Downloads").rglob("*") if f.is_file())
    return f"Your Downloads folder is {gb(total)}."
