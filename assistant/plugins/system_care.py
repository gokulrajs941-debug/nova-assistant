"""System care: keep the PC healthy. Anything that restarts, resets or changes power asks first."""
import time

from .base import task, run_cmd, powershell, launch, start, numbers


@task("check_updates", "check for windows updates", "are there any updates", group="system care")
def check_updates(text):
    start("ms-settings:windowsupdate-action")
    return "Checking for updates in Settings."


@task("quick_virus_scan", "run a virus scan", "scan for viruses", "quick scan", group="system care", confirm=True,
      question="Start a Windows Defender quick scan? It runs in the background for a few minutes.")
def quick_virus_scan(text):
    launch("powershell", "-NoProfile", "-Command", "Start-MpScan -ScanType QuickScan")
    return "Quick scan started. Windows Security will tell you if it finds anything."


@task("disk_health", "check my disk health", "is my ssd healthy", "drive health", group="system care", safe=True)
def disk_health(text):
    out = powershell("Get-PhysicalDisk | ForEach-Object { $_.FriendlyName + ': ' + $_.HealthStatus }")
    return (out.replace("\n", ", ") + ".") if out else "I couldn't read the drives."


@task("battery_report", "make a battery report", "battery health report", "battery capacity report", group="system care")
def battery_report(text):
    import os
    path = os.path.join(os.environ.get("TEMP", "."), "battery-report.html")
    run_cmd(["powercfg", "/batteryreport", "/output", path])
    start(path)
    return "Here's the battery report. Compare design capacity with full charge capacity."


@task("flush_dns", "clear the dns cache", "flush dns", "fix websites not loading", group="system care")
def flush_dns(text):
    run_cmd(["ipconfig", "/flushdns"])
    return "DNS cache cleared."


@task("restart_explorer", "restart explorer", "fix the taskbar", "taskbar is frozen", group="system care", confirm=True,
      question="Restart Windows Explorer? The taskbar will vanish for a second.")
def restart_explorer(text):
    run_cmd(["taskkill", "/f", "/im", "explorer.exe"])
    time.sleep(1)
    launch("explorer.exe")
    return "Explorer restarted."


@task("fix_sound", "fix my sound", "no sound", "sound isn't working", group="system care")
def fix_sound(text):
    launch("msdt.exe", "-id", "AudioPlaybackDiagnostic")
    start("ms-settings:sound")
    return "Opened the sound settings. Check the output device at the top."


@task("power_plan", "high performance mode", "switch to balanced power", "power saver mode", group="system care",
      confirm=True, question="Change the power plan?")
def power_plan(text):
    low = text.lower()
    guid = ("8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c" if "performance" in low else
            "a1841308-3542-4fab-bc81-f71556f20b4a" if "saver" in low else "381b4222-f694-41f0-9685-ff5bb260df2e")
    out = run_cmd(["powercfg", "/setactive", guid])
    return "Power plan changed." if "Invalid" not in out else "That power plan isn't on this PC."


@task("sleep_pc", "put the pc to sleep", "sleep now", "go to sleep computer", group="system care", confirm=True,
      question="Put the PC to sleep?")
def sleep_pc(text):
    run_cmd(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
    return "Goodnight."


@task("shutdown_timer", "shut down in an hour", "turn off the pc in 30 minutes", "schedule a shutdown", group="system care",
      confirm=True, question="Schedule the shutdown?")
def shutdown_timer(text):
    n = numbers(text)
    mins = n[0] if n else 60
    if "hour" in text and n:
        mins = n[0] * 60
    elif "hour" in text:
        mins = 60
    run_cmd(["shutdown", "/s", "/t", str(int(mins * 60))])
    return f"The PC will shut down in {int(mins)} minutes. Say 'cancel the shutdown' to stop it."


@task("cancel_shutdown", "cancel the shutdown", "don't shut down", "stop the shutdown timer", group="system care")
def cancel_shutdown(text):
    out = run_cmd(["shutdown", "/a"])
    return "Shutdown cancelled." if "1116" not in out else "There wasn't a shutdown scheduled."


@task("screen_off", "turn the screen off", "switch off the display", group="system care")
def screen_off(text):
    import ctypes
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)    # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER
    return "Screen off. Move the mouse to wake it."


@task("restore_point", "create a restore point", "make a system restore point", group="system care", confirm=True,
      question="Create a restore point? Windows may ask for admin.")
def restore_point(text):
    launch("powershell", "-NoProfile", "-Command",
           "Start-Process powershell -Verb RunAs -ArgumentList \"Checkpoint-Computer -Description 'Nova' -RestorePointType MODIFY_SETTINGS\"")
    return "Asked Windows to make a restore point."


@task("energy_report", "why is my battery draining", "energy report", group="system care")
def energy_report(text):
    start("ms-settings:batterysaver-usagedetails")
    return "Here's what's been using the battery."


@task("startup_list", "what starts with windows", "list my startup apps", group="system care", safe=True)
def startup_list(text):
    out = powershell("Get-CimInstance Win32_StartupCommand | Select -Expand Name")
    names = [l for l in out.splitlines() if l.strip()]
    return f"{len(names)} apps start with Windows: {', '.join(names[:6])}." if names else "Nothing starts with Windows."
