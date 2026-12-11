"""A tiny hook so tasks can move things on the hologram screen.

The window sets HOOK when it opens. Without a window (tests, the plain voice loop) send() does nothing,
so a task like "ember theme" still answers, it just has no screen to change.
"""
import threading

HOOK = None


def send(call, *args):
    """nova.<call>(*args) on the page. Runs in its own thread: a task can be inside a page call right now,
    and waiting on the page from there could lock both up."""
    if HOOK is None:
        return False
    threading.Thread(target=HOOK, args=(call, *args), daemon=True).start()
    return True


def on_screen():
    return HOOK is not None
