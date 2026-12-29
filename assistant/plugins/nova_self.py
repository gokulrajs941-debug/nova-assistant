"""Nova itself: switch the notices off/on, hear or forget my habits."""
from assistant.actions.productivity import load, save, USER_DIR

from .base import task


def set_notices(on):
    s = load("settings", {})
    s["notices"] = on
    save("settings", s)


@task("notices_off", "turn off your notices", "stop the battery warnings", "don't warn me about things", "quiet mode for notices",
      group="nova")
def notices_off(text):
    set_notices(False)
    return "Okay, no more notices. Say 'turn on your notices' to bring them back."


@task("notices_on", "turn on your notices", "warn me when the battery is low", "tell me when something's wrong with the pc",
      group="nova")
def notices_on(text):
    set_notices(True)
    return "Notices are on. I'll tell you about low battery, a full disk, full memory, a maxed out processor or a hot graphics card."


@task("my_habits", "what are my habits", "what do i usually do", "what have you learned about me", group="nova", safe=True)
def my_habits(text):
    from assistant.core.agent import Habits
    return Habits().summary()


@task("forget_habits", "forget my habits", "delete what you learned about my routine", "clear my habits", group="nova",
      confirm=True, question="Forget every habit I've learned?")
def forget_habits(text):
    (USER_DIR / "habits.jsonl").unlink(missing_ok=True)
    return "Done, I've forgotten them."
