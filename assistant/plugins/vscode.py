"""Developer: VS Code by voice. Its default Windows shortcuts, so VS Code is brought to the front first."""
import time

from .base import app_keys, task, press, focus, window_title
from assistant.actions.winutil import type_text

VSCODE = {
    "vscode_command_palette": (("ctrl", "shift", "p"), "Command palette.", ["vs code command palette", "open the command palette"]),
    "vscode_quick_open": (("ctrl", "p"), "Type the file name.", ["go to a file in vs code", "quick open a file", "find a file in the project"]),
    "vscode_terminal": (("ctrl", "`"), "Terminal toggled.", ["toggle the terminal", "open the vs code terminal", "hide the terminal"]),
    "vscode_new_terminal": (("ctrl", "shift", "`"), "New terminal.", ["new terminal in vs code", "open another terminal"]),
    "vscode_sidebar": (("ctrl", "b"), "Sidebar toggled.", ["toggle the sidebar", "hide the sidebar", "show the file tree"]),
    "vscode_explorer": (("ctrl", "shift", "e"), "Explorer.", ["show the vs code explorer", "show my project files"]),
    "vscode_search_all": (("ctrl", "shift", "f"), "Search across files.", ["search all files", "search the whole project"]),
    "vscode_source_control": (("ctrl", "shift", "g"), "Source control.", ["open source control", "show git changes in vs code"]),
    "vscode_extensions": (("ctrl", "shift", "x"), "Extensions.", ["open extensions", "vs code extensions"]),
    "vscode_debug_panel": (("ctrl", "shift", "d"), "Run and debug.", ["open the debug panel", "run and debug panel"]),
    "vscode_problems": (("ctrl", "shift", "m"), "Problems panel.", ["show problems", "show the errors", "problems panel"]),
    "vscode_output": (("ctrl", "shift", "u"), "Output panel.", ["show the output panel"]),
    "vscode_comment": (("ctrl", "/"), "Commented.", ["comment this line", "uncomment this line", "toggle comment"]),
    "vscode_format": (("shift", "alt", "f"), "Formatted.", ["format the document", "format this file", "tidy the code"]),
    "vscode_go_to_line": (("ctrl", "g"), "Type the line number.", ["go to line", "jump to a line number"]),
    "vscode_go_to_definition": (("f12",), "Definition.", ["go to definition", "where is this defined"]),
    "vscode_peek_definition": (("alt", "f12"), "Peek.", ["peek definition"]),
    "vscode_references": (("shift", "f12"), "References.", ["show references", "where is this used"]),
    "vscode_rename_symbol": (("f2",), "Type the new name.", ["rename this variable", "rename symbol"]),
    "vscode_quick_fix": (("ctrl", "period"), "Quick fixes.", ["quick fix", "show fixes", "light bulb"]),
    "vscode_run_python": (("ctrl", "f5"), "Running it.", ["run this file", "run without debugging", "run my code"]),
    "vscode_start_debug": (("f5",), "Debugging.", ["start debugging", "debug this file"]),
    "vscode_stop_debug": (("shift", "f5"), "Stopped.", ["stop debugging", "stop the debugger"]),
    "vscode_breakpoint": (("f9",), "Breakpoint toggled.", ["add a breakpoint", "toggle breakpoint", "remove the breakpoint"]),
    "vscode_step_over": (("f10",), "Stepped.", ["step over", "next line in the debugger"]),
    "vscode_step_into": (("f11",), "Stepped in.", ["step into", "go inside the function"]),
    "vscode_split_editor": (("ctrl", "\\"), "Split.", ["split the editor", "side by side editor"]),
    "vscode_close_editor": (("ctrl", "f4"), "Closed.", ["close this file in vs code", "close the editor tab"]),
    "vscode_close_all": ("ctrl+k ctrl+w", "Closed all.", ["close all files", "close every editor"]),
    "vscode_settings": (("ctrl", "comma"), "Settings.", ["vs code settings", "open editor settings"]),
    "vscode_keyboard_shortcuts": ("ctrl+k ctrl+s", "Keyboard shortcuts.", ["vs code keyboard shortcuts", "show keybindings"]),
    "vscode_zen_mode": ("ctrl+k z", "Zen mode.", ["zen mode", "distraction free mode"]),
    "vscode_word_wrap": (("alt", "z"), "Word wrap toggled.", ["toggle word wrap", "wrap long lines"]),
    "vscode_fold_all": ("ctrl+k ctrl+0", "Folded.", ["fold all", "collapse all code"]),
    "vscode_unfold_all": ("ctrl+k ctrl+j", "Unfolded.", ["unfold all", "expand all code"]),
    "vscode_duplicate_line": (("shift", "alt", "down"), "Duplicated.", ["duplicate this line", "copy line down"]),
    "vscode_move_line_up": (("alt", "up"), "Moved up.", ["move this line up"]),
    "vscode_move_line_down": (("alt", "down"), "Moved down.", ["move this line down"]),
    "vscode_delete_line": (("ctrl", "shift", "k"), "Line deleted.", ["delete this line", "remove the line"]),
    "vscode_select_word_again": (("ctrl", "d"), "Next match selected.", ["select the next match", "add next occurrence"]),
    "vscode_select_all_matches": (("ctrl", "shift", "l"), "All matches selected.", ["select all matches", "select every occurrence"]),
    "vscode_replace": (("ctrl", "h"), "Find and replace.", ["find and replace", "replace in this file"]),
    "vscode_new_file": (("ctrl", "n"), "New file.", ["new file in vs code", "new untitled file"]),
    "vscode_open_folder": ("ctrl+k ctrl+o", "Pick a folder.", ["open a folder in vs code"]),
    "vscode_markdown_preview": (("ctrl", "shift", "v"), "Preview.", ["markdown preview", "preview the readme"]),
    "vscode_next_problem": (("f8",), "Next problem.", ["next error", "go to the next problem"]),
    "vscode_trigger_suggest": (("ctrl", "space"), "Suggestions.", ["show suggestions", "autocomplete"]),
    "vscode_new_window": (("ctrl", "shift", "n"), "New window.", ["new vs code window"]),
    "vscode_save_all": ("ctrl+k s", "Saved all.", ["save all files"]),
    "vscode_run_cell": (("shift", "enter"), "Cell run.", ["run this cell", "run the notebook cell"]),
    "vscode_run_all_cells": (("ctrl", "alt", "shift", "enter"), "Running all cells.", ["run all cells"]),
    "vscode_add_cell_below": ("esc b", "New cell below.", ["add a cell below", "new cell"]),
    "vscode_copilot_chat": (("ctrl", "alt", "i"), "Chat.", ["open copilot chat", "ask copilot"]),
}

app_keys("VS Code", ["Visual Studio Code"], VSCODE, "developer", "Say: open vs code.")


@task("vscode_minimap", "toggle the minimap", "hide the minimap", "show the minimap", group="developer")
def vscode_minimap(text):
    # no default shortcut for this one - go through the command palette and type it
    if "visual studio code" not in window_title().lower() and not focus("Visual Studio Code"):
        return "VS Code isn't open."
    press("ctrl", "shift", "p")
    time.sleep(0.3)
    type_text("View: Toggle Minimap")
    time.sleep(0.3)
    press("enter")
    return "Minimap toggled."
