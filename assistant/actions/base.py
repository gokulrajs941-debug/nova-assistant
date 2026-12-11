"""Action registry - every task is a function (text, slots) -> reply string.

    @action("volume")
    def volume(text, slots): ...
        return "Volume set to 40."

confirm=True means main.py has to ask "are you sure?" first (shutdown, empty bin, email...).
"""
from dataclasses import dataclass

ACTIONS = {}


@dataclass
class Action:
    name: str
    fn: callable
    confirm: bool = False
    question: str = ""


def action(name, confirm=False, question=""):
    def wrap(fn):
        ACTIONS[name] = Action(name, fn, confirm, question)
        return fn
    return wrap


def run(intent, text, slots, confirmed=False):
    """returns (reply, needs_confirm). If needs_confirm, ask the question and call again with confirmed=True."""
    a = ACTIONS.get(intent)
    if a is None:
        return "Sorry, I can't do that yet.", False
    if a.confirm and not confirmed:
        return a.question or "Are you sure?", True
    try:
        return a.fn(text, slots), False
    except Exception as e:     # never let one task crash Nova
        return f"Sorry, that didn't work. {type(e).__name__}: {e}", False
