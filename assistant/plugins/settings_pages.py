"""PC control: every Windows Settings page by voice. "open bluetooth settings", "show me storage"...
ms-settings: links are Microsoft's own shortcuts into the Settings app, so these just work.
(Turning wifi / bluetooth / dark mode on and off stays in the core tasks.)"""
from .base import add, start

# page id -> (what I call it, other names people use)
PAGES = {
    "bluetooth": ("Bluetooth", ["bluetooth devices", "pair a device", "connect my earbuds", "add a bluetooth device"]),
    "network-wifi": ("Wi-Fi", ["wifi", "wireless networks", "manage known networks"]),
    "network-status": ("network status", ["network", "internet connection", "my connection"]),
    "network-ethernet": ("Ethernet", ["ethernet", "wired network", "lan cable"]),
    "network-vpn": ("VPN", ["vpn", "virtual private network"]),
    "network-mobilehotspot": ("mobile hotspot", ["hotspot", "share my internet"]),
    "network-airplanemode": ("airplane mode", ["flight mode", "airplane mode"]),
    "network-proxy": ("proxy", ["proxy server"]),
    "datausage": ("data usage", ["how much data have i used", "data limit"]),
    "display": ("display", ["screen", "screen resolution", "scale and layout", "multiple displays"]),
    "nightlight": ("night light", ["blue light filter", "night light", "warm screen"]),
    "sound": ("sound", ["audio", "sound output", "speakers", "microphone level"]),
    "apps-volume": ("app volume", ["volume mixer", "per app volume"]),
    "notifications": ("notifications", ["notification settings", "app notifications"]),
    "quiethours": ("do not disturb", ["focus assist", "do not disturb", "focus"]),
    "powersleep": ("power and sleep", ["sleep settings", "screen timeout", "when the pc sleeps"]),
    "batterysaver": ("battery", ["battery saver", "battery usage", "battery settings"]),
    "storagesense": ("storage", ["disk space", "storage sense", "free up space", "what's using my storage"]),
    "multitasking": ("multitasking", ["snap windows", "alt tab settings"]),
    "clipboard": ("clipboard", ["clipboard history settings"]),
    "project": ("projecting to this pc", ["project to this pc", "miracast"]),
    "remotedesktop": ("remote desktop", ["remote desktop", "remote access"]),
    "about": ("about this pc", ["about", "pc specs", "device specifications", "rename this pc", "windows version"]),
    "defaultapps": ("default apps", ["default browser", "change default app", "open with"]),
    "appsfeatures": ("installed apps", ["apps and features", "uninstall an app", "installed programs"]),
    "startupapps": ("startup apps", ["apps that start with windows", "startup programs"]),
    "optionalfeatures": ("optional features", ["optional features", "add a windows feature"]),
    "maps": ("offline maps", ["offline maps"]),
    "videoplayback": ("video playback", ["hdr video", "video settings"]),
    "personalization-background": ("background", ["wallpaper settings", "desktop background"]),
    "personalization-colors": ("colours", ["colors", "accent colour", "theme colour", "light or dark"]),
    "themes": ("themes", ["windows theme", "change the theme"]),
    "lockscreen": ("lock screen", ["lock screen picture", "lock screen"]),
    "taskbar": ("taskbar", ["taskbar settings", "hide the taskbar", "taskbar alignment"]),
    "personalization-start": ("Start menu", ["start menu settings"]),
    "fonts": ("fonts", ["installed fonts", "font settings"]),
    "devices": ("devices", ["connected devices", "devices"]),
    "printers": ("printers", ["printers and scanners", "add a printer", "scanner"]),
    "mousetouchpad": ("mouse", ["mouse speed", "mouse settings", "scroll speed"]),
    "devices-touchpad": ("touchpad", ["trackpad", "touchpad gestures"]),
    "typing": ("typing", ["autocorrect", "spell check", "typing settings"]),
    "pen": ("pen", ["pen and windows ink", "stylus"]),
    "autoplay": ("AutoPlay", ["autoplay", "usb autoplay"]),
    "usb": ("USB", ["usb settings", "usb"]),
    "mobile-devices": ("phone link", ["mobile devices", "link my phone", "phone link"]),
    "yourinfo": ("your account", ["my account", "account info", "your info"]),
    "emailandaccounts": ("email accounts", ["email and accounts", "add an email account"]),
    "signinoptions": ("sign-in options", ["windows hello", "pin settings", "password settings", "fingerprint"]),
    "otherusers": ("other users", ["family and other users", "add a user"]),
    "sync": ("Windows backup", ["backup", "sync settings"]),
    "dateandtime": ("date and time", ["change the time", "time zone", "clock settings"]),
    "regionformatting": ("region", ["region", "date format", "country"]),
    "regionlanguage": ("language", ["language", "add a language", "display language"]),
    "keyboard": ("keyboard", ["keyboard layout", "input method"]),
    "speech": ("speech", ["speech settings", "voice typing"]),
    "gaming-gamebar": ("Game Bar", ["xbox game bar settings", "game bar"]),
    "gaming-gamemode": ("Game Mode", ["game mode"]),
    "gaming-gamedvr": ("captures", ["game recording", "captures"]),
    "easeofaccess-display": ("accessibility display", ["make text bigger", "text size"]),
    "easeofaccess-cursor": ("mouse pointer", ["mouse pointer size", "cursor size", "pointer colour"]),
    "easeofaccess-magnifier": ("magnifier settings", ["magnifier settings"]),
    "easeofaccess-highcontrast": ("contrast themes", ["high contrast", "contrast themes"]),
    "easeofaccess-narrator": ("Narrator settings", ["narrator settings", "screen reader"]),
    "easeofaccess-closedcaptioning": ("captions", ["captions", "subtitles", "live captions"]),
    "easeofaccess-colorfilter": ("colour filters", ["color filters", "colour blind mode", "grayscale"]),
    "easeofaccess-keyboard": ("accessibility keyboard", ["sticky keys", "filter keys", "on-screen keyboard settings"]),
    "privacy": ("privacy", ["privacy and security", "privacy settings"]),
    "privacy-webcam": ("camera privacy", ["camera permissions", "which apps use my camera", "camera access"]),
    "privacy-microphone": ("microphone privacy", ["microphone permissions", "which apps use my mic", "mic access"]),
    "privacy-location": ("location", ["location settings", "location services"]),
    "privacy-notifications": ("notification access", ["notification permissions"]),
    "privacy-speechtyping": ("inking and typing", ["inking and typing personalization"]),
    "privacy-feedback": ("diagnostics", ["diagnostics and feedback", "telemetry"]),
    "privacy-activityhistory": ("activity history", ["activity history", "clear my activity"]),
    "findmydevice": ("Find my device", ["find my device", "lost laptop"]),
    "windowsdefender": ("Windows Security", ["windows security", "antivirus", "virus protection", "defender"]),
    "windowsupdate": ("Windows Update", ["windows update", "check for updates", "update windows"]),
    "windowsupdate-history": ("update history", ["update history", "installed updates"]),
    "windowsupdate-options": ("update options", ["advanced update options", "pause updates"]),
    "recovery": ("recovery", ["reset this pc", "recovery options", "go back to the old windows"]),
    "activation": ("activation", ["activate windows", "product key", "windows licence"]),
    "troubleshoot": ("troubleshoot", ["troubleshooter", "fix problems", "troubleshoot"]),
    "developers": ("developer settings", ["developer mode", "for developers"]),
    "powersleep-advanced": ("advanced power", ["lid close action", "power button action"]),
    "camera": ("camera settings", ["webcam settings", "camera settings", "camera brightness"]),
    "crossdevice": ("nearby sharing", ["nearby sharing", "share with nearby devices"]),
    "deviceusage": ("device usage", ["device usage"]),
    "backup": ("backup", ["file history", "backup my files"]),
}


def make(page, name):
    def open_page(text):
        start(f"ms-settings:{page}")
        return f"Opening {name} settings."
    return open_page


for page, (name, others) in PAGES.items():
    low = name.lower()
    says = [f"open {low} settings", f"{low} settings", f"show me {low} settings", f"go to {low} settings"]
    says += [f"open {o}" for o in others] + [f"{o} settings" for o in others[:2]]
    add(page.replace("-", "_") + "_settings", make(page, name), says, "pc settings", does=("open", f"ms-settings:{page}"))
