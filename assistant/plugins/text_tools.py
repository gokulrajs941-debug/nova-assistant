"""Text tools: change whatever's on the clipboard. Copy something, say "make it uppercase", paste."""
import base64
import re
import uuid
from datetime import datetime
from urllib.parse import quote, unquote

from .base import task, clipboard, set_clipboard


def change(fn, done):
    text = clipboard()
    if not text:
        return "The clipboard's empty. Copy some text first."
    set_clipboard(fn(text))
    return done


@task("read_clipboard", "read my clipboard", "what's on the clipboard", "read what i copied", group="text tools")
def read_clipboard(text):
    t = clipboard().strip()
    if not t:
        return "The clipboard's empty."
    return t if len(t) < 300 else t[:300] + "... and more."


@task("clipboard_upper", "make the clipboard uppercase", "convert copied text to capitals", "uppercase what i copied",
      group="text tools")
def clipboard_upper(text):
    return change(str.upper, "Done, it's in capitals. Paste it.")


@task("clipboard_lower", "make the clipboard lowercase", "lowercase what i copied", "convert copied text to small letters",
      group="text tools")
def clipboard_lower(text):
    return change(str.lower, "Done, all lowercase.")


@task("clipboard_title", "title case the clipboard", "capitalise every word i copied", group="text tools")
def clipboard_title(text):
    return change(str.title, "Done, title case.")


@task("count_words", "count the words i copied", "how many words on the clipboard", "word count of copied text",
      group="text tools")
def count_words(text):
    t = clipboard()
    return f"{len(t.split())} words, {len(t)} characters." if t else "The clipboard's empty."


@task("clean_spaces", "remove extra spaces from the clipboard", "clean up the copied text", "tidy the spacing",
      group="text tools")
def clean_spaces(text):
    return change(lambda t: re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", t)).strip(), "Cleaned up.")


@task("join_lines", "remove line breaks from the clipboard", "join the copied lines into one", "make it one paragraph",
      group="text tools")
def join_lines(text):
    return change(lambda t: re.sub(r"\s*\n\s*", " ", t).strip(), "Joined into one line.")


@task("sort_lines", "sort the lines on the clipboard", "sort the copied list alphabetically", group="text tools")
def sort_lines(text):
    return change(lambda t: "\n".join(sorted(t.splitlines(), key=str.lower)), "Sorted.")


@task("dedupe_lines", "remove duplicate lines from the clipboard", "remove repeats in the copied list", group="text tools")
def dedupe_lines(text):
    return change(lambda t: "\n".join(dict.fromkeys(t.splitlines())), "Duplicates removed.")


@task("reverse_text", "reverse the clipboard text", "reverse what i copied", group="text tools")
def reverse_text(text):
    return change(lambda t: t[::-1], "Reversed.")


@task("copy_date", "copy today's date", "put the date on my clipboard", group="text tools")
def copy_date(text):
    set_clipboard(datetime.now().strftime("%d %B %Y"))
    return "Today's date is on the clipboard."


@task("copy_time", "copy the time", "put the current time on my clipboard", group="text tools")
def copy_time(text):
    set_clipboard(datetime.now().strftime("%H:%M"))
    return "The time is on the clipboard."


@task("make_uuid", "generate a uuid", "make a unique id", group="text tools")
def make_uuid(text):
    set_clipboard(str(uuid.uuid4()))
    return "A new UUID is on the clipboard."


@task("url_encode", "url encode the clipboard", "encode the copied text for a link", group="text tools")
def url_encode(text):
    return change(quote, "URL encoded.")


@task("url_decode", "url decode the clipboard", "decode the copied link", group="text tools")
def url_decode(text):
    return change(unquote, "URL decoded.")


@task("base64_encode", "base64 encode the clipboard", "encode the copied text as base64", group="text tools")
def base64_encode(text):
    return change(lambda t: base64.b64encode(t.encode()).decode(), "Encoded.")


@task("base64_decode", "base64 decode the clipboard", "decode the copied base64", group="text tools")
def base64_decode(text):
    return change(lambda t: base64.b64decode(t.strip()).decode("utf-8", "replace"), "Decoded.")


@task("pretty_json", "format the json on my clipboard", "pretty print the copied json", group="text tools")
def pretty_json(text):
    import json
    return change(lambda t: json.dumps(json.loads(t), indent=2, ensure_ascii=False), "Formatted.")


@task("make_slug", "make a slug from the clipboard", "turn the copied title into a url slug", group="text tools")
def make_slug(text):
    return change(lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-"), "Slug ready.")


@task("clear_clipboard", "clear the clipboard", "empty my clipboard", "wipe what i copied", group="text tools")
def clear_clipboard(text):
    set_clipboard("")
    return "Clipboard cleared."
