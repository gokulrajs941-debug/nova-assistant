"""Office: start documents and drive PowerPoint by voice. Uses whatever's installed (Word / Excel / PowerPoint)."""
import shutil

from .base import task, add, press, start, focus

APPS = {"word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook", "onenote": "onenote"}


def office(app, *args):
    from .base import launch
    try:
        launch(APPS[app] + ".exe", *args)
        return True
    except FileNotFoundError:
        try:
            start(APPS[app])            # Windows finds it through App Paths
            return True
        except OSError:
            return False


@task("new_word_doc", "new word document", "open a blank word document", "start writing a document", group="office")
def new_word_doc(text):
    return "Opening a new Word document." if office("word") else "Word isn't installed."


@task("new_excel_sheet", "new excel sheet", "open a blank spreadsheet", "new spreadsheet", group="office")
def new_excel_sheet(text):
    return "Opening a new Excel sheet." if office("excel") else "Excel isn't installed."


@task("new_powerpoint", "new powerpoint", "make a new presentation", "open powerpoint", group="office")
def new_powerpoint(text):
    return "Opening PowerPoint." if office("powerpoint") else "PowerPoint isn't installed."


@task("open_outlook", "open outlook", "start outlook", group="office")
def open_outlook(text):
    return "Opening Outlook." if office("outlook") else "Outlook isn't installed."


@task("open_onenote", "open onenote", "start onenote", group="office")
def open_onenote(text):
    return "Opening OneNote." if office("onenote") else "OneNote isn't installed."


SLIDES = {
    "slideshow_start": (("f5",), "Slideshow started.", ["start the slideshow", "present from the beginning", "start presenting"]),
    "slideshow_here": (("shift", "f5"), "Presenting from this slide.", ["present from this slide", "start from the current slide"]),
    "next_slide": (("right",), "Next slide.", ["next slide", "go to the next slide"]),
    "previous_slide": (("left",), "Previous slide.", ["previous slide", "go back a slide", "last slide please"]),
    "black_screen": (("b",), "Screen black - say it again to come back.", ["black screen", "blank the screen during the presentation"]),
    "end_slideshow": (("esc",), "Slideshow ended.", ["end the slideshow", "stop presenting", "exit the presentation"]),
}


def make_slide(keys, reply):
    def go(text):
        focus("PowerPoint")
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in SLIDES.items():
    add(name, make_slide(keys, reply), says, "office", does=("keys", "powerpoint", "+".join(keys)))

WORD_KEYS = {
    "insert_date": (("alt", "shift", "d"), "Date inserted.", ["insert today's date", "put the date in the document"]),
    "word_count_box": (("ctrl", "shift", "g"), "Word count is open.", ["word count of this document", "how many words in this document"]),
    "spell_check": (("f7",), "Spell check is open.", ["spell check", "check my spelling", "check the document for mistakes"]),
    "read_aloud": (("ctrl", "alt", "space"), "Reading it out.", ["read this document aloud", "read aloud in word"]),
    "excel_autosum": (("alt", "shift", "plus"), "Added a sum.", ["sum this column", "autosum", "add up the column"]),
    "excel_new_sheet": (("shift", "f11"), "New sheet.", ["add a new sheet", "new worksheet"]),
    "excel_filter": (("ctrl", "shift", "l"), "Filter toggled.", ["add a filter", "filter this table", "remove the filter"]),
}


def make_word(keys, reply):
    def go(text):
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in WORD_KEYS.items():
    add(name, make_word(keys, reply), says, "office", does=("keys", "office", "+".join(keys)))
