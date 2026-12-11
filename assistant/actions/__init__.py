"""Nova's tasks. Importing this registers every action; use run(intent, text, slots)."""
from .base import ACTIONS, run
from . import pc            # noqa: F401  PC control (07a)
from . import web           # noqa: F401  web tasks (07b)
from . import productivity  # noqa: F401  reminders, notes, email... (07c)
from . import face          # noqa: F401  who am I, register face, face lock (11)

# plugin tasks (Nova 2.0) go in the same registry as "p:<name>", so confirm / face check / logging
# all work the same way for them
from .base import Action
from assistant import plugins as _plugins

for _t in _plugins.TASKS.values():
    ACTIONS["p:" + _t.name] = Action("p:" + _t.name, (lambda fn: lambda text, slots: fn(text))(_t.fn),
                                     _t.confirm, _t.question)
