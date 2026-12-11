"""Messages: drafts and calls - Nova never sends anything by itself, it opens the app with the message
ready and I press send. (Email and WhatsApp drafts are core tasks; this is everything else.)"""
import re
import webbrowser
from urllib.parse import quote

from .base import task, start, launch, after

TEMPLATES = {
    "late": "Sorry, I'm running a bit late, I'll be there soon.",
    "on my way": "On my way!",
    "call": "Can't talk right now, I'll call you back soon.",
    "meeting": "I'm in a meeting, I'll get back to you after.",
    "home": "Just got home.",
    "thanks": "Thank you so much!",
    "birthday": "Happy birthday! Hope you have an amazing day.",
}


def contact(text, *keys):
    """the contact's number / username from contacts.json (same file the email + whatsapp tasks use)"""
    from assistant.actions.productivity import find_contact
    who = after(text, "message", "text", "call", "telegram", "to")
    who = re.split(r"\b(on|that|saying|say)\b", who)[0].strip()
    for k in keys:
        name, value = find_contact(who, k)
        if value:
            return name, value
    return who, None


@task("telegram_open", "open telegram", "start telegram", group="messages")
def telegram_open(text):
    start("tg://")
    return "Opening Telegram."


@task("telegram_message", "message dad on telegram", "telegram priya saying i'm home", "send a telegram to mum",
      group="messages")
def telegram_message(text):
    name, user = contact(text, "telegram")
    msg = after(text, "saying", "that")
    if not user:
        return f"I don't have {name or 'them'} on Telegram. Add a 'telegram' username in contacts.json."
    start(f"tg://resolve?domain={user.lstrip('@')}" + (f"&text={quote(msg)}" if msg else ""))
    return f"Telegram is open with {name}, press send when you're ready."


@task("quick_reply", "tell them i'm running late", "text i'm on my way", "send can't talk right now",
      "copy a happy birthday message", group="messages")
def quick_reply(text):
    from .base import set_clipboard
    low = text.lower()
    msg = next((m for k, m in TEMPLATES.items() if k in low), TEMPLATES["call"])
    set_clipboard(msg)
    return f"Copied: {msg} Paste it wherever you want to send it."


@task("whatsapp_call", "whatsapp call mum", "video call dad on whatsapp", group="messages")
def whatsapp_call(text):
    name, phone = contact(text, "phone")
    if not phone:
        return f"I don't have a number for {name or 'them'}."
    start(f"whatsapp://send?phone={re.sub(r'[^0-9]', '', phone)}")
    return f"WhatsApp is open on {name}'s chat, tap the {'video' if 'video' in text else 'call'} button."


@task("open_teams", "open teams", "microsoft teams", "join my teams meeting", group="messages")
def open_teams(text):
    start("msteams:")
    return "Opening Teams."


@task("open_zoom", "open zoom", "start zoom", "join a zoom meeting", group="messages")
def open_zoom(text):
    start("zoommtg:")
    return "Opening Zoom."


@task("open_discord", "open discord", "start discord", group="messages")
def open_discord(text):
    start("discord:")
    return "Opening Discord."


@task("open_google_meet", "start a google meet", "new google meet", "open google meet", group="messages")
def open_google_meet(text):
    webbrowser.open("https://meet.google.com/new")
    return "Starting a new Google Meet."


@task("gmail_unread", "show my unread emails", "open unread mail", "do i have new emails", group="messages")
def gmail_unread(text):
    webbrowser.open("https://mail.google.com/mail/u/0/#search/is%3Aunread")
    return "Opening your unread emails."


@task("gmail_search", "search my email for invoice", "find the email from amazon", "look for emails about the interview",
      group="messages")
def gmail_search(text):
    q = after(text, "email for", "emails about", "email from", "emails from", "mail for", "email")
    if not q:
        return "What should I look for?"
    if "from" in text.lower():
        q = f"from:{q}"
    webbrowser.open(f"https://mail.google.com/mail/u/0/#search/{quote(q)}")
    return f"Searching your email for {q}."


@task("phone_link", "open phone link", "show my phone messages", "texts from my phone", group="messages")
def phone_link(text):
    start("ms-phone:")
    return "Opening Phone Link."
