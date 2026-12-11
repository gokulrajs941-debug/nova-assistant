"""PC control: Windows' own tools and special folders. "open device manager", "show my startup folder"."""
import os
from pathlib import Path

from .base import add, start, launch, shell_folder, SCREENSHOTS

HOME = Path.home()
LOCAL = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local"))
ROAMING = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming"))
PICTURES = Path(os.environ.get("OneDrive", HOME)) / "Pictures"
PICTURES = PICTURES if PICTURES.exists() else HOME / "Pictures"

# name -> (how to start it, things people call it)
TOOLS = {
    "task_manager": (["taskmgr"], "Task Manager", ["task manager", "what's slowing my pc", "end a task"]),
    "device_manager": (["devmgmt.msc"], "Device Manager", ["device manager", "drivers"]),
    "disk_management": (["diskmgmt.msc"], "Disk Management", ["disk management", "partitions", "format a drive"]),
    "event_viewer": (["eventvwr.msc"], "Event Viewer", ["event viewer", "windows logs", "error logs"]),
    "services": (["services.msc"], "Services", ["services", "windows services"]),
    "computer_management": (["compmgmt.msc"], "Computer Management", ["computer management"]),
    "task_scheduler": (["taskschd.msc"], "Task Scheduler", ["task scheduler", "scheduled tasks"]),
    "control_panel": (["control"], "Control Panel", ["control panel", "old control panel"]),
    "system_information": (["msinfo32"], "System Information", ["system information", "msinfo", "full hardware info"]),
    "resource_monitor": (["resmon"], "Resource Monitor", ["resource monitor", "what's using my disk"]),
    "performance_monitor": (["perfmon"], "Performance Monitor", ["performance monitor", "perfmon"]),
    "disk_cleanup": (["cleanmgr"], "Disk Cleanup", ["disk cleanup", "clean up my disk", "delete temporary files"]),
    "defragment": (["dfrgui"], "Optimize Drives", ["defragment", "optimise drives", "defrag my disk"]),
    "system_properties": (["SystemPropertiesAdvanced"], "System Properties", ["system properties", "virtual memory", "advanced system settings"]),
    "environment_variables": (["rundll32", "sysdm.cpl,EditEnvironmentVariables"], "Environment Variables", ["environment variables", "edit the path", "path variable"]),
    "network_connections": (["control", "ncpa.cpl"], "Network Connections", ["network connections", "network adapters", "adapter settings"]),
    "firewall": (["control", "firewall.cpl"], "Windows Firewall", ["firewall", "windows firewall"]),
    "credential_manager": (["control", "/name", "Microsoft.CredentialManager"], "Credential Manager", ["credential manager", "saved passwords for windows"]),
    "sound_control_panel": (["control", "mmsys.cpl"], "Sound control panel", ["sound control panel", "playback devices", "recording devices"]),
    "mouse_properties": (["control", "main.cpl"], "Mouse Properties", ["mouse properties", "double click speed"]),
    "power_options": (["control", "powercfg.cpl"], "Power Options", ["power options", "power plan", "high performance mode"]),
    "programs_and_features": (["control", "appwiz.cpl"], "Programs and Features", ["programs and features", "uninstall a program"]),
    "windows_features": (["optionalfeatures"], "Windows Features", ["windows features", "turn windows features on", "enable wsl", "hyper-v"]),
    "registry_editor": (["regedit"], "Registry Editor", ["registry editor", "regedit"]),
    "character_map": (["charmap"], "Character Map", ["character map", "special characters", "symbols"]),
    "snipping_tool": (["explorer", "ms-screenclip:"], "Snipping Tool", ["snipping tool", "snip part of the screen", "screen clip"]),
    "magnifier": (["magnify"], "Magnifier", ["magnifier", "zoom the screen", "make the screen bigger"]),
    "on_screen_keyboard": (["osk"], "the on-screen keyboard", ["on screen keyboard", "virtual keyboard", "keyboard on the screen"]),
    "narrator": (["narrator"], "Narrator", ["narrator", "read the screen out loud"]),
    "command_prompt": (["cmd", "/c", "start", "cmd"], "Command Prompt", ["command prompt", "cmd", "terminal window"]),
    "powershell": (["cmd", "/c", "start", "powershell"], "PowerShell", ["powershell"]),
    "run_dialog": (["explorer", "shell:::{2559a1f3-21d7-11d4-bdaf-00c04f60b9f0}"], "the Run box", ["run box", "run dialog", "windows run"]),
    "this_pc": (["explorer", "shell:MyComputerFolder"], "This PC", ["this pc", "my computer", "all my drives"]),
    "recycle_bin_folder": (["explorer", "shell:RecycleBinFolder"], "the Recycle Bin", ["recycle bin", "deleted files", "restore a deleted file"]),
    "startup_folder": (["explorer", "shell:startup"], "the Startup folder", ["startup folder"]),
    "fonts_folder": (["explorer", "shell:fonts"], "the Fonts folder", ["fonts folder", "install a font"]),
    "appdata_folder": (["explorer", str(ROAMING)], "AppData", ["appdata", "app data folder"]),
    "local_appdata": (["explorer", str(LOCAL)], "Local AppData", ["local app data", "localappdata"]),
    "temp_folder": (["explorer", os.environ.get("TEMP", str(LOCAL / "Temp"))], "the Temp folder", ["temp folder", "temporary files folder"]),
    "program_files": (["explorer", os.environ.get("ProgramFiles", r"C:\Program Files")], "Program Files", ["program files"]),
    "user_folder": (["explorer", str(HOME)], "your user folder", ["my user folder", "home folder"]),
    "onedrive_folder": (["explorer", os.environ.get("OneDrive", str(HOME / "OneDrive"))], "OneDrive", ["onedrive folder", "onedrive"]),
    "screenshots_folder": (["explorer", str(shell_folder(SCREENSHOTS, "Pictures/Screenshots"))], "your Screenshots", ["screenshots folder", "my screenshots"]),
    "camera_roll": (["explorer", str(PICTURES / "Camera Roll")], "the Camera Roll", ["camera roll", "webcam photos"]),
    "recent_files": (["explorer", "shell:recent"], "recent files", ["recent files", "files i opened lately"]),
    "network_folder": (["explorer", "shell:NetworkPlacesFolder"], "Network", ["network folder", "other computers on the network"]),
    "sticky_notes": (["explorer", "shell:AppsFolder\\Microsoft.MicrosoftStickyNotes_8wekyb3d8bbwe!App"], "Sticky Notes", ["sticky notes"]),
    "clock_app": (["explorer", "ms-clock:"], "Clock", ["clock app", "stopwatch", "world clock"]),
    "photos_app": (["explorer", "ms-photos:"], "Photos", ["photos app", "my photos"]),
    "store_app": (["explorer", "ms-windows-store:"], "the Microsoft Store", ["microsoft store", "app store", "windows store"]),
    "mail_app": (["explorer", "outlookmail:"], "Mail", ["mail app", "outlook app"]),
    "maps_app": (["explorer", "bingmaps:"], "Maps", ["maps app", "windows maps"]),
    "feedback_hub": (["explorer", "feedback-hub:"], "Feedback Hub", ["feedback hub"]),
    "get_help": (["explorer", "ms-contact-support:"], "Get Help", ["get help", "windows help", "contact microsoft support"]),
}


def make(cmd, name):
    def go(text):
        launch(*cmd)
        return f"Opening {name}."
    return go


for key, (cmd, name, says) in TOOLS.items():
    add(key, make(cmd, name), [f"open {s}" for s in says] + [f"show {says[0]}", f"launch {says[0]}"] + says[:1],
        "windows tools", does=("run",) + tuple(cmd))
