"""PC control, part 2: more of Windows' own tools, special folders and Settings pages.
Only things that exist on this PC get added: every tool is checked in System32 when Nova starts,
and every shell: folder name is checked against Windows' own list (FolderDescriptions in the registry)."""
import os
import winreg
from pathlib import Path

from .base import add, launch, start

SYS32 = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"

# tool file -> (name, things I'd say). Started with explorer/control/mmc depending on the type.
TOOLS = {
    "dxdiag.exe": ("DirectX Diagnostic Tool", ["dxdiag", "directx diagnostics", "check my directx version"]),
    "winver.exe": ("About Windows", ["winver", "exact windows version box"]),
    "msconfig.exe": ("System Configuration", ["msconfig", "system configuration", "boot options"]),
    "mstsc.exe": ("Remote Desktop Connection", ["remote desktop connection", "connect to another pc remotely"]),
    "msra.exe": ("Windows Remote Assistance", ["remote assistance", "invite someone to help me"]),
    "rstrui.exe": ("System Restore", ["system restore", "restore my pc to an earlier point"]),
    "recdisc.exe": ("Create a system repair disc", ["system repair disc", "make a recovery disc"]),
    "slui.exe": ("Windows activation", ["windows activation window", "enter a product key"]),
    "colorcpl.exe": ("Colour Management", ["colour management", "monitor colour profile"]),
    "cttune.exe": ("ClearType Text Tuner", ["cleartype", "make text sharper", "text tuner"]),
    "eudcedit.exe": ("Private Character Editor", ["private character editor", "make my own character"]),
    "tabcal.exe": ("Digitizer Calibration", ["calibrate the touch screen", "pen calibration"]),
    "verifier.exe": ("Driver Verifier", ["driver verifier"]),
    "sigverif.exe": ("File Signature Verification", ["signature verification", "check driver signatures"]),
    "mrt.exe": ("Malicious Software Removal Tool", ["malicious software removal tool", "mrt scan"]),
    "psr.exe": ("Steps Recorder", ["steps recorder", "record the steps i take"]),
    "mblctr.exe": ("Mobility Center", ["mobility center", "windows mobility center"]),
    "iscsicpl.exe": ("iSCSI Initiator", ["iscsi initiator"]),
    "odbcad32.exe": ("ODBC Data Sources", ["odbc data sources", "database drivers"]),
    "shrpubw.exe": ("Create a Shared Folder", ["share a folder on the network", "create a shared folder"]),
    "fsquirt.exe": ("Bluetooth File Transfer", ["send a file over bluetooth", "receive a file by bluetooth"]),
    "rekeywiz.exe": ("Encrypting File System", ["file encryption certificates", "efs certificates"]),
    "sndvol.exe": ("Volume Mixer", ["classic volume mixer", "old volume mixer"]),
    "certmgr.msc": ("Certificate Manager", ["certificates", "certificate manager"]),
    "wf.msc": ("Firewall with Advanced Security", ["advanced firewall", "firewall rules"]),
    "fsmgmt.msc": ("Shared Folders", ["shared folders", "what am i sharing on the network"]),
    "lusrmgr.msc": ("Local Users and Groups", ["local users and groups"]),
    "tpm.msc": ("TPM Management", ["tpm management", "trusted platform module"]),
    "inetcpl.cpl": ("Internet Options", ["internet options", "internet properties"]),
    "intl.cpl": ("Region control panel", ["region control panel", "number and currency format"]),
    "timedate.cpl": ("Date and Time control panel", ["date and time control panel", "internet time sync"]),
    "sysdm.cpl": ("System Properties", ["computer name and workgroup", "remote settings in system properties"]),
    "wscui.cpl": ("Security and Maintenance", ["security and maintenance", "action center control panel"]),
    "joy.cpl": ("Game Controllers", ["game controllers", "test my controller", "joystick settings"]),
    "telephon.cpl": ("Phone and Modem", ["phone and modem", "modem settings"]),
    "perfmon.exe /rel": ("Reliability Monitor", ["reliability monitor", "reliability history", "why does my pc crash"]),
    "msdt.exe": ("Support Diagnostic Tool", ["support diagnostic tool"]),
}


def tool_cmd(spec):
    exe, *args = spec.split()
    if exe.endswith(".msc"):
        return ["mmc", str(SYS32 / exe)]
    if exe.endswith(".cpl"):
        return ["control", exe]
    return [str(SYS32 / exe)] + args


def make_run(cmd, name):
    def go(text):
        launch(*cmd)
        return f"Opening {name}."
    return go


for spec, (name, says) in TOOLS.items():
    if not (SYS32 / spec.split()[0]).exists():
        continue                                    # not on this edition of Windows - don't offer it
    key = spec.split()[0].split(".")[0].lower() + ("_reliability" if "/rel" in spec else "") + "_tool"
    cmd = tool_cmd(spec)
    add(key, make_run(cmd, name), [f"open {s}" for s in says] + says[:2], "windows tools", does=("run",) + tuple(cmd))


# ---- shell: folders Windows knows by name ----
def known_shell_names():
    names = set()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\FolderDescriptions") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sub:
                        names.add(winreg.QueryValueEx(sub, "Name")[0])
                except OSError:
                    continue
    except OSError:
        pass
    return names


SHELL = {
    "SendTo": ("the Send To folder", ["send to folder", "add something to the send to menu"]),
    "AppsFolder": ("all your apps", ["all my apps", "every installed app", "applications folder"]),
    "Programs": ("Start menu programs", ["start menu programs folder", "start menu shortcuts"]),
    "Common Startup": ("the startup folder for all users", ["all users startup folder"]),
    "Start Menu": ("the Start menu folder", ["start menu folder"]),
    "Templates": ("Templates", ["templates folder"]),
    "History": ("History", ["history folder", "internet history folder"]),
    "Cookies": ("Cookies", ["cookies folder"]),
    "Libraries": ("Libraries", ["libraries", "my libraries"]),
    "Links": ("Links", ["links folder", "favourite links folder"]),
    "Favorites": ("Favourites", ["favourites folder", "favorites folder"]),
    "Quick Launch": ("Quick Launch", ["quick launch folder", "taskbar pins folder"]),
    "User Pinned": ("pinned items", ["pinned items folder"]),
    "Captures": ("Captures", ["game captures folder", "game clips", "xbox captures"]),
    "SavedGames": ("Saved Games", ["saved games folder", "game saves"]),
    "SavedPictures": ("Saved Pictures", ["saved pictures folder"]),
    "Playlists": ("Playlists", ["playlists folder"]),
    "Contacts": ("Contacts", ["contacts folder"]),
    "Searches": ("saved searches", ["saved searches"]),
    "Public": ("the Public folder", ["public folder", "shared public folder"]),
    "Common Desktop": ("the shared desktop", ["public desktop folder", "all users desktop"]),
    "Common Documents": ("Public Documents", ["public documents"]),
    "CommonDownloads": ("Public Downloads", ["public downloads"]),
    "Common AppData": ("ProgramData", ["programdata folder", "program data"]),
    "LocalAppDataLow": ("LocalLow", ["locallow folder", "appdata locallow"]),
    "ProgramFilesX86": ("Program Files (x86)", ["program files x86", "32 bit program files"]),
    "UserProgramFiles": ("your own Programs folder", ["user programs folder", "apps installed just for me"]),
    "Windows": ("the Windows folder", ["windows folder", "c windows"]),
    "System": ("System32", ["system32 folder", "system 32"]),
    "PrintersFolder": ("Printers", ["printers folder", "old printers window"]),
    "SyncCenterFolder": ("Sync Center", ["sync center", "offline files sync"]),
    "Administrative Tools": ("Windows Tools", ["windows tools folder", "administrative tools"]),
    "ControlPanelFolder": ("all Control Panel items", ["all control panel items", "god mode"]),
    "ThisDeviceFolder": ("This Device", ["this device folder"]),
    "AccountPictures": ("account pictures", ["account pictures folder", "my profile pictures"]),
    "Ringtones": ("Ringtones", ["ringtones folder"]),
    "PrintHood": ("Printer Shortcuts", ["printer shortcuts folder"]),
    "NetHood": ("Network Shortcuts", ["network shortcuts folder"]),
    "CD Burning": ("the CD burning folder", ["cd burning folder", "files waiting to burn"]),
    "Cache": ("the browser cache", ["temporary internet files", "internet cache folder"]),
    "Original Images": ("Original Images", ["original images folder"]),
    "Development Files": ("Development Files", ["development files folder"]),
    "Profile": ("your profile folder", ["profile folder", "users folder for me"]),
    "UserProfiles": ("the Users folder", ["users folder", "all user profiles"]),
}

_known = known_shell_names()


def make_shell(folder, name):
    def go(text):
        launch("explorer", f"shell:{folder}")
        return f"Opening {name}."
    return go


for folder, (name, says) in SHELL.items():
    if folder not in _known:
        continue
    key = "shell_" + folder.lower().replace(" ", "_")
    add(key, make_shell(folder, name), [f"open {s}" for s in says] + says[:1], "windows tools",
        does=("run", "explorer", f"shell:{folder}"))


# ---- more Settings pages (from Microsoft's ms-settings list) ----
PAGES = {
    "privacy-contacts": ("contacts privacy", ["which apps can see my contacts"]),
    "privacy-calendar": ("calendar privacy", ["which apps can see my calendar"]),
    "privacy-callhistory": ("call history privacy", ["call history permissions"]),
    "privacy-email": ("email privacy", ["which apps can read my email"]),
    "privacy-messaging": ("messaging privacy", ["which apps can read my texts"]),
    "privacy-radios": ("radios privacy", ["apps that control bluetooth"]),
    "privacy-documents": ("documents privacy", ["which apps can see my documents"]),
    "privacy-pictures": ("pictures privacy", ["which apps can see my photos"]),
    "privacy-videos": ("videos privacy", ["which apps can see my videos"]),
    "privacy-broadfilesystemaccess": ("file system privacy", ["file system access", "apps with full file access"]),
    "privacy-appdiagnostics": ("app diagnostics privacy", ["app diagnostics permission"]),
    "privacy-automaticfiledownloads": ("automatic file downloads", ["automatic downloads permission"]),
    "privacy-tasks": ("tasks privacy", ["which apps can see my tasks"]),
    "privacy-phonecalls": ("phone calls privacy", ["which apps can make calls"]),
    "privacy-accountinfo": ("account info privacy", ["which apps know my name"]),
    "privacy-voiceactivation": ("voice activation", ["voice activation permissions", "apps that listen for a keyword"]),
    "privacy-general": ("general privacy", ["advertising id", "general privacy options"]),
    "privacy-speech": ("online speech privacy", ["online speech recognition"]),
    "privacy-backgroundapps": ("background apps", ["apps running in the background", "stop background apps"]),
    "easeofaccess-audio": ("accessibility audio", ["mono audio", "flash the screen for alerts"]),
    "easeofaccess-speechrecognition": ("speech recognition", ["windows speech recognition", "voice access"]),
    "easeofaccess-eyecontrol": ("eye control", ["eye control", "eye tracking"]),
    "easeofaccess-mouse": ("mouse keys", ["mouse keys", "control the mouse with the keyboard"]),
    "easeofaccess-visualeffects": ("visual effects", ["animation effects", "transparency effects", "scrollbars always visible"]),
    "display-advanced": ("advanced display", ["refresh rate", "monitor refresh rate", "advanced display"]),
    "display-advancedgraphics": ("graphics", ["graphics settings", "gpu preference per app", "which gpu an app uses"]),
    "screenrotation": ("screen rotation", ["rotate the screen", "screen orientation"]),
    "sound-devices": ("sound devices", ["all sound devices", "disable a speaker"]),
    "appsforwebsites": ("apps for websites", ["apps that open links"]),
    "savelocations": ("default save locations", ["where new files are saved", "save new apps to another drive"]),
    "disksandvolumes": ("disks and volumes", ["disks and volumes", "drive letters", "rename a drive"]),
    "storagerecommendations": ("cleanup recommendations", ["cleanup recommendations", "what can i delete"]),
    "personalization-start-places": ("start menu folders", ["folders next to the power button", "start menu folders"]),
    "personalization-textinput": ("text input", ["touch keyboard theme", "text input settings"]),
    "family-group": ("family", ["family settings", "family safety", "add a child account"]),
    "workplace": ("work or school", ["work or school account", "access work or school"]),
    "signinoptions-dynamiclock": ("dynamic lock", ["dynamic lock", "lock when my phone leaves"]),
    "windowsinsider": ("Windows Insider", ["insider program", "windows insider"]),
    "windowsupdate-restartoptions": ("restart options", ["update restart options", "when updates restart my pc"]),
    "windowsupdate-activehours": ("active hours", ["active hours", "don't restart while i'm working"]),
    "delivery-optimization": ("delivery optimisation", ["delivery optimization", "update download limits"]),
    "connecteddevices": ("connected devices", ["other devices"]),
    "keyboard-advanced": ("advanced keyboard", ["switch input language", "advanced keyboard settings"]),
    "defaultbrowsersettings": ("default browser", ["set my default browser", "make chrome the default browser"]),
    "energyrecommendations": ("energy recommendations", ["energy recommendations", "save energy suggestions"]),
    "deviceencryption": ("device encryption", ["device encryption", "bitlocker"]),
    "mobile-devices-addphone": ("add a phone", ["add my phone", "link a new phone"]),
    "personalization-lighting": ("dynamic lighting", ["rgb lighting", "keyboard lights", "dynamic lighting"]),
}


def make_page(page, name):
    def go(text):
        start(f"ms-settings:{page}")
        return f"Opening {name} settings."
    return go


for page, (name, others) in PAGES.items():
    says = [f"open {name} settings", f"{name} settings"] + [f"open {o}" for o in others] + others[:1]
    add(page.replace("-", "_") + "_page", make_page(page, name), says, "pc settings", does=("open", f"ms-settings:{page}"))
