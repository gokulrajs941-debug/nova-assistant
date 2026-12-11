"""Files: File Explorer shortcuts by voice - Explorer is brought to the front first."""
from .base import app_keys

EXPLORER = {
    "explorer_up_folder": (("alt", "up"), "Up a folder.", ["go up a folder", "parent folder", "up one level"]),
    "explorer_new_window": (("ctrl", "n"), "New Explorer window.", ["new explorer window", "another file explorer window"]),
    "explorer_new_tab": (("ctrl", "t"), "New tab.", ["new explorer tab", "open a tab in file explorer"]),
    "explorer_search_box": (("ctrl", "e"), "Type what to find.", ["search this folder", "find in this folder"]),
    "explorer_preview": (("alt", "p"), "Preview pane toggled.", ["preview pane", "show the file preview"]),
    "explorer_details_pane": (("alt", "shift", "p"), "Details pane toggled.", ["details pane", "show file details on the side"]),
    "explorer_large_icons": (("ctrl", "shift", "2"), "Large icons.", ["large icons", "show big thumbnails"]),
    "explorer_details_view": (("ctrl", "shift", "6"), "Details view.", ["details view", "show files as a list with dates"]),
    "explorer_list_view": (("ctrl", "shift", "5"), "List view.", ["list view"]),
    "explorer_delete": (("delete",), "Moved to the Recycle Bin.", ["delete the selected file", "bin this file"]),
    "explorer_copy_path": (("ctrl", "shift", "c"), "Path copied.", ["copy as path", "copy the file path"]),
    "explorer_open_terminal_here": ("alt d", "Address bar selected - type cmd and press enter.", ["open a command prompt here"]),
}

app_keys("File Explorer", ["File Explorer", "This PC", "Downloads", "Documents", "Desktop", "Pictures", "Home"],
         EXPLORER, "files", "Say: open file explorer.")
