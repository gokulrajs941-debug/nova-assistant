"""Nova's tasks. Importing this registers every action; use run(intent, text, slots)."""
from .base import ACTIONS, run
from . import pc            # noqa: F401  PC control (07a)
from . import web           # noqa: F401  web tasks (07b)
from . import productivity  # noqa: F401  reminders, notes, email... (07c)
from . import face          # noqa: F401  who am I, register face, face lock (11)
