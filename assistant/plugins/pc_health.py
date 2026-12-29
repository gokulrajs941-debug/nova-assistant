"""PC health (14 Dec): "Nova, how's my laptop?" - one short check of everything at once.

CPU, memory, battery (charge + how worn it is), temperatures, drives and the RTX 4050.
Only reads, nothing changes, nothing leaves the PC.
The background warnings (GPU too hot, CPU stuck at 100%) live with the other notices in core/agent.py,
they use read_gpu() / cpu_temp() from here.
"""
import os
import re
import time

import psutil

SAFE = True       # everything here just reads - the checker runs them

from .base import task, run_cmd, powershell

# what I count as "needs a look". Laptop GPUs throttle around 87 C, so 85 is the early warning
LIMITS = {"cpu": 90, "ram": 90, "gpu_temp": 85, "cpu_temp": 90, "disk_free_gb": 15, "battery_wear": 30}


def read_gpu():
    """-> dict(name, use, temp, used_gb, total_gb) or None (no NVIDIA card / driver)"""
    out = run_cmd("nvidia-smi --query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total "
                  "--format=csv,noheader,nounits", timeout=5)
    if not out:
        return None
    try:
        name, use, temp, used, total = [x.strip() for x in out.splitlines()[0].split(",")]
        return {"name": name.replace("NVIDIA GeForce ", "").replace(" Laptop GPU", ""),
                "use": int(use), "temp": int(temp), "used_gb": int(used) / 1024, "total_gb": int(total) / 1024}
    except ValueError:
        return None       # "[N/A]" when the card is asleep on some laptops


def cpu_temp():
    """degrees C or None. Most laptops only give this to admin, so None is normal"""
    out = powershell("(Get-CimInstance -Namespace root/wmi MSAcpi_ThermalZoneTemperature "
                     "-ErrorAction SilentlyContinue).CurrentTemperature | Select -First 1", timeout=8)
    try:
        c = int(out) / 10 - 273.15
    except ValueError:
        return None
    return c if 0 < c < 120 else None       # some BIOSes report a fixed nonsense value


_wear_cache = {}


def battery_wear():
    """-> (design mWh, full charge mWh) from powercfg's battery report, or None.
    Doesn't change during the day, so it's read once per run (powercfg takes ~2 s)"""
    if "v" in _wear_cache:
        return _wear_cache["v"]
    path = os.path.join(os.environ.get("TEMP", "."), "nova-battery.xml")
    run_cmd(["powercfg", "/batteryreport", "/xml", "/output", path], timeout=20)
    result = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            xml = f.read()
        design = re.search(r"<DesignCapacity>(\d+)</DesignCapacity>", xml)
        full = re.search(r"<FullChargeCapacity>(\d+)</FullChargeCapacity>", xml)
        if design and full and int(design.group(1)) > 0:
            result = (int(design.group(1)), int(full.group(1)))
    except OSError:
        pass
    _wear_cache["v"] = result
    return result


def drive_problems():
    """drives Windows itself marks as not Healthy (SMART). Empty list = all fine"""
    out = powershell("Get-PhysicalDisk | ForEach-Object { $_.FriendlyName + '|' + $_.HealthStatus }", timeout=10)
    bad = []
    for line in out.splitlines():
        name, _, status = line.partition("|")
        if status and status.strip() != "Healthy":
            bad.append(f"{name.strip()} says {status.strip()}")
    return bad


def checkup():
    """-> (problems, fine) - two lists of short sentences, ready to say"""
    problems, fine = [], []

    cpu = psutil.cpu_percent(interval=1)
    if cpu >= LIMITS["cpu"]:
        problems.append(f"the processor is at {cpu:.0f} percent")
    else:
        fine.append(f"processor {cpu:.0f} percent")

    ram = psutil.virtual_memory()
    if ram.percent >= LIMITS["ram"]:
        problems.append(f"memory is {ram.percent:.0f} percent full")
    else:
        fine.append(f"memory {ram.percent:.0f} percent")

    b = psutil.sensors_battery()
    if b is not None:
        if not b.power_plugged and b.percent <= 20:
            problems.append(f"battery is down to {b.percent:.0f} percent")
        else:
            fine.append(f"battery {b.percent:.0f} percent" + (" and charging" if b.power_plugged else ""))
        wear = battery_wear()
        if wear:
            lost = 100 - wear[1] / wear[0] * 100
            if lost >= LIMITS["battery_wear"]:
                problems.append(f"the battery holds {lost:.0f} percent less than when it was new")

    t = cpu_temp()
    if t is not None:
        if t >= LIMITS["cpu_temp"]:
            problems.append(f"the processor is hot, {t:.0f} degrees")
        else:
            fine.append(f"processor {t:.0f} degrees")

    g = read_gpu()
    if g:
        if g["temp"] >= LIMITS["gpu_temp"]:
            problems.append(f"the {g['name']} is hot, {g['temp']} degrees")
        else:
            fine.append(f"{g['name']} {g['temp']} degrees")

    c = psutil.disk_usage("C:\\")
    free = c.free / 1e9
    if free < LIMITS["disk_free_gb"]:
        problems.append(f"the C drive only has {free:.0f} gigabytes free")
    else:
        fine.append(f"C drive {free:.0f} gigabytes free")
    problems += drive_problems()

    return problems, fine


def say_list(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


@task("pc_health_check", "how's my laptop", "run a health check on my pc", "is my computer healthy",
      "check my laptop's health", "how is my pc doing", "give me a pc checkup", group="pc health")
def pc_health_check(text):
    problems, fine = checkup()
    if not problems:
        summary = say_list(fine)
        return f"Your PC looks healthy. {summary[0].upper() + summary[1:]}."
    count = "One thing needs" if len(problems) == 1 else f"{len(problems)} things need"
    msg = f"{count} a look: {say_list(problems)}."
    tips = []
    if any("hot" in p for p in problems):
        tips.append("keep the vents clear and use it on a hard surface")
    if any("percent full" in p or "processor is at" in p for p in problems):
        tips.append("say 'what's slowing my pc down' to find the app")
    if any("gigabytes free" in p for p in problems):
        tips.append("say 'clean temp files' to free some space")
    if tips:
        msg += " Tip: " + "; ".join(tips) + "."
    return msg + (" Everything else is fine." if fine else "")


@task("battery_wear", "how worn is my battery", "is my battery still good", "battery wear level",
      "how much battery capacity have i lost", group="pc health")
def battery_wear_task(text):
    if psutil.sensors_battery() is None:
        return "This PC doesn't have a battery."
    wear = battery_wear()
    if not wear:
        return "Windows wouldn't give me the battery capacity. Say 'make a battery report' to see it yourself."
    design, full = wear
    left = full / design * 100
    if left >= 80:
        verdict = "That's good."
    elif left >= 60:
        verdict = "It's getting worn, you'll notice it runs out sooner."
    else:
        verdict = "It's quite worn. A replacement battery would help."
    return f"Your battery holds {min(left, 100):.0f} percent of its original charge. {verdict}"


@task("gpu_temperature", "how hot is my graphics card", "gpu temperature", "is the gpu overheating",
      "rtx temperature", group="pc health")
def gpu_temperature(text):
    g = read_gpu()
    if not g:
        return "I couldn't read the graphics card. It may be asleep, which is fine."
    if g["temp"] >= LIMITS["gpu_temp"]:
        return f"The {g['name']} is at {g['temp']} degrees. That's hot, give it some air."
    return f"The {g['name']} is at {g['temp']} degrees and {g['use']} percent busy. That's fine."
