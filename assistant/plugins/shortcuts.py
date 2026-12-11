"""PC control + media: things that are really a keyboard shortcut. Works in whatever app is in front.
"new tab", "zoom in", "undo that", "show the desktop", "next desktop"."""
from .base import add, press, window_title

# shortcuts that mean different things in different apps -> (app it belongs to, words in that app's window title)
ONLY_IN = {"incognito": ("browser", ["chrome", "edge", "firefox", "brave", "opera"]),
           "new_folder": ("explorer", ["file explorer", "this pc", "downloads", "documents", "desktop", "pictures"])}

# name -> (keys, reply, things I'd say)
KEYS = {
    # windows
    "show_desktop": (("win", "d"), "Showing the desktop.", ["show the desktop", "show desktop", "hide all windows"]),
    "task_view": (("win", "tab"), "Task view.", ["task view", "show all my windows", "show open windows"]),
    "switch_window": (("alt", "tab"), "Switched.", ["switch window", "go to the other window", "previous window"]),
    "new_desktop": (("win", "ctrl", "d"), "New desktop.", ["new virtual desktop", "add a desktop", "create a new desktop"]),
    "next_desktop": (("win", "ctrl", "right"), "Next desktop.", ["next desktop", "switch to the next desktop", "move to the next virtual desktop"]),
    "previous_desktop": (("win", "ctrl", "left"), "Previous desktop.", ["previous desktop", "go back a desktop"]),
    "close_desktop": (("win", "ctrl", "f4"), "Closed this desktop.", ["close this desktop", "remove this virtual desktop"]),
    "emoji_panel": (("win", "period"), "Emoji panel.", ["emoji panel", "open emojis", "insert an emoji"]),
    "clipboard_history": (("win", "v"), "Clipboard history.", ["clipboard history", "show my clipboard", "what did i copy"]),
    "project_menu": (("win", "p"), "Project menu - pick how to use the second screen.", ["project menu", "second screen options", "duplicate screen", "extend display"]),
    "cast_menu": (("win", "k"), "Cast menu.", ["cast my screen", "connect to a wireless display", "cast to tv"]),
    "notification_center": (("win", "n"), "Notifications.", ["notification center", "show notifications", "open notifications"]),
    "quick_settings": (("win", "a"), "Quick settings.", ["quick settings", "action center"]),
    "windows_search": (("win", "s"), "Search is open.", ["windows search", "open search", "search my pc"]),
    "file_explorer": (("win", "e"), "File Explorer.", ["file explorer", "open explorer", "browse my files"]),
    "settings_app": (("win", "i"), "Settings.", ["open settings", "windows settings", "settings app"]),
    "game_bar": (("win", "g"), "Game Bar.", ["game bar", "xbox game bar", "open the game bar"]),
    "record_clip": (("win", "alt", "r"), "Recording started - say it again to stop.", ["record my screen", "start screen recording", "stop screen recording"]),
    "voice_typing": (("win", "h"), "Voice typing on.", ["voice typing", "dictation", "type what i say"]),
    "minimize_all": (("win", "m"), "Minimised everything.", ["minimise everything", "minimize all windows"]),
    "restore_all": (("win", "shift", "m"), "Brought them back.", ["restore all windows", "bring my windows back"]),
    "snap_up": (("win", "up"), "Done.", ["maximise this window", "make the window full size"]),
    "move_to_other_screen": (("win", "shift", "right"), "Moved it to the other screen.", ["move window to the other screen", "move this to my second monitor"]),
    "start_menu": (("win",), "Start menu.", ["start menu", "open start"]),
    "copilot_key": (("win", "c"), "Done.", ["open copilot"]),
    "magnifier_zoom_in": (("win", "plus"), "Zoomed in.", ["magnify the screen", "screen zoom in"]),
    "magnifier_zoom_out": (("win", "minus"), "Zoomed out.", ["unmagnify", "screen zoom out"]),
    "magnifier_off": (("win", "esc"), "Magnifier off.", ["turn off the magnifier", "close magnifier"]),
    # any app
    "undo": (("ctrl", "z"), "Undone.", ["undo", "undo that", "take that back"]),
    "redo": (("ctrl", "y"), "Redone.", ["redo", "redo that"]),
    "copy": (("ctrl", "c"), "Copied.", ["copy", "copy that", "copy this"]),
    "paste": (("ctrl", "v"), "Pasted.", ["paste", "paste it", "paste here"]),
    "cut": (("ctrl", "x"), "Cut.", ["cut", "cut this"]),
    "select_all": (("ctrl", "a"), "Selected everything.", ["select all", "select everything"]),
    "save_file": (("ctrl", "s"), "Saved.", ["save", "save this file", "save my work"]),
    "save_as": (("ctrl", "shift", "s"), "Save as.", ["save as", "save a copy"]),
    "print_page": (("ctrl", "p"), "Print window open.", ["print this", "print the page"]),
    "find_on_page": (("ctrl", "f"), "Find is open.", ["find on this page", "search this page", "find in page"]),
    "zoom_in": (("ctrl", "plus"), "Zoomed in.", ["zoom in", "make it bigger", "bigger text"]),
    "zoom_out": (("ctrl", "minus"), "Zoomed out.", ["zoom out", "make it smaller", "smaller text"]),
    "zoom_reset": (("ctrl", "0"), "Zoom reset.", ["reset zoom", "normal size"]),
    "bold_text": (("ctrl", "b"), "Bold.", ["make it bold", "bold"]),
    "italic_text": (("ctrl", "i"), "Italic.", ["make it italic", "italics"]),
    "underline_text": (("ctrl", "u"), "Underlined.", ["underline it", "underline"]),
    "full_screen": (("f11",), "Full screen.", ["full screen", "go full screen", "exit full screen"]),
    "rename_selected": (("f2",), "Type the new name.", ["rename this", "rename the selected file"]),
    "refresh": (("f5",), "Refreshed.", ["refresh", "reload", "reload the page"]),
    "escape": (("esc",), "Done.", ["cancel that dialog", "press escape", "escape"]),
    "press_enter": (("enter",), "Done.", ["press enter", "hit enter", "submit"]),
    "scroll_down": (("pgdn",), "Done.", ["scroll down", "page down", "go down"]),
    "scroll_up": (("pgup",), "Done.", ["scroll up", "page up", "go up"]),
    "go_to_top": (("ctrl", "home"), "Top.", ["go to the top", "scroll to the top"]),
    "go_to_bottom": (("ctrl", "end"), "Bottom.", ["go to the bottom", "scroll to the end"]),
    "properties": (("alt", "enter"), "Properties.", ["show properties", "file properties"]),
    "new_folder": (("ctrl", "shift", "n"), "New folder - type its name.", ["new folder", "make a new folder here"]),
    # browser
    "new_tab": (("ctrl", "t"), "New tab.", ["new tab", "open a new tab"]),
    "close_tab": (("ctrl", "w"), "Closed the tab.", ["close tab", "close this tab"]),
    "reopen_tab": (("ctrl", "shift", "t"), "Reopened it.", ["reopen the tab", "open the tab i closed", "undo close tab"]),
    "next_tab": (("ctrl", "tab"), "Next tab.", ["next tab", "go to the next tab"]),
    "previous_tab": (("ctrl", "shift", "tab"), "Previous tab.", ["previous tab", "last tab"]),
    "new_window": (("ctrl", "n"), "New window.", ["new window", "open a new window"]),
    "incognito": (("ctrl", "shift", "n"), "Private window.", ["incognito", "private window", "inprivate window"]),
    "go_back": (("alt", "left"), "Back.", ["go back", "back a page", "previous page"]),
    "go_forward": (("alt", "right"), "Forward.", ["go forward", "next page"]),
    "bookmark_page": (("ctrl", "d"), "Bookmarked.", ["bookmark this", "bookmark this page", "save this page"]),
    "history_page": (("ctrl", "h"), "History.", ["browser history", "show my history"]),
    "downloads_page": (("ctrl", "j"), "Downloads.", ["browser downloads", "show my downloads in the browser"]),
    "address_bar": (("ctrl", "l"), "Type the address.", ["address bar", "go to the address bar"]),
    "dev_tools": (("f12",), "Developer tools.", ["developer tools", "inspect element", "dev tools"]),
    # media keys (the core task does play / pause / next, these are the extras)
    "stop_media": (("stoptrack",), "Stopped.", ["stop the music", "stop playback", "stop playing"]),
    "previous_track": (("prevtrack",), "Previous track.", ["previous song", "go back a song", "last song"]),
    "mute_sound": (("mute",), "Done.", ["mute", "unmute", "mute the sound"]),
}


def make(keys, reply, only=None):
    def go(text):
        if only:
            app, words = only
            if not any(w in window_title().lower() for w in words):
                return f"That only works with {'a browser' if app == 'browser' else 'File Explorer'} in front."
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in KEYS.items():
    group = "shortcuts" if name not in ("stop_media", "previous_track", "mute_sound") else "media"
    app = ONLY_IN.get(name, ("any",))[0]
    add(name, make(keys, reply, ONLY_IN.get(name)), says, group, does=("keys", app, "+".join(keys)))
