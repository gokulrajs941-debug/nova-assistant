"""Writes TASKS.md - every task Nova has, plus the plan to reach 1,000.
Built tasks are read from the code (core intents + plugins), so the list never goes stale.
Run: python tools/task_list.py"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import assistant.plugins as plugins            # noqa: E402

PLANNED = {
    "Files": """find files bigger than 1 GB / find files changed today / find duplicate files / move a file to a folder /
copy a file to a folder / rename a file / zip a folder / unzip a file / clean up Downloads by type / delete empty folders /
sort Desktop into folders / open the last downloaded file / open the newest screenshot / show folder size / show file size /
create a folder / create a text file / open a file by name / reveal a file in Explorer / copy a file path /
rename photos by date / convert image to PNG / convert image to JPG / resize an image / compress a PDF / merge PDFs /
split a PDF / image to PDF / Word to PDF / count files in a folder / back up a folder to D: / restore last backup /
empty Downloads (with confirm) / move old downloads to archive / find my resume / find photos from last week /
open recent Word file / open recent Excel file / search inside text files / hide a folder / unhide a folder /
make a file read-only / show hidden files / hide hidden files / show file extensions / hide file extensions /
open file location of an app / sync a folder to OneDrive / share a file by email (draft) / pin a folder to Quick Access /
unpin from Quick Access / list the biggest folders on C: / clean temp files / clear thumbnail cache""",
    "Web": """search Amazon / search Flipkart / search Wikipedia / search Reddit / search GitHub / search Stack Overflow /
search Google Images / search Google Scholar / search Google News / search IMDb / search Spotify / search Netflix /
search LinkedIn jobs / search Indeed jobs / search eBay / search Pinterest / search Twitter/X / search Hugging Face models /
search Kaggle datasets / search arXiv papers / search PyPI / search npm / search MDN / search Python docs /
search YouTube Music / search Google Maps nearby / restaurants near me / petrol stations near me / hospitals near me /
ATMs near me / train times / flight status / track a parcel / check a website is down / shorten a link /
open my last browser session / read the page title / summarise this web page (brain) / translate this page /
open Gmail unread / open Google Calendar / open Google Drive / open Google Docs / open Google Sheets / open Google Slides /
open Google Photos / open Google Keep / open Google Translate / open ChatGPT / open Claude / open Netflix / open Prime Video /
open Hotstar / open Zee5 / open WhatsApp Web / open Instagram / open Facebook / open Twitter/X / open LinkedIn /
open Reddit / open Discord / open Twitch / open Coursera / open Udemy / open LeetCode / open HackerRank / open Kaggle /
open Hugging Face / open GitHub / open my GitHub repos / open Stack Overflow / open BBC News / open The Hindu /
open NDTV / open Times of India / open ESPN Cricinfo / open Cricbuzz / open Yahoo Finance / open Moneycontrol /
open Zomato / open Swiggy / open Uber / open Ola / open IRCTC / open MakeMyTrip / open Booking.com / open Airbnb /
open Canva / open Figma / open Notion / open Trello / open Overleaf / open Google Colab / open Replit / open CodePen /
open W3Schools / open GeeksforGeeks / open the weather radar / open speedtest / open Wikipedia random article""",
    "Media": """play a Spotify playlist / play liked songs / shuffle on / shuffle off / repeat on / repeat off / like this song /
what song is this / who sings this / play the next album / play a radio station / play rain sounds / play white noise /
play lofi / play focus music / play a podcast / skip 30 seconds / rewind 10 seconds / play YouTube video by name /
pause YouTube / YouTube full screen / YouTube captions on / YouTube speed 1.5x / next YouTube video / like the YouTube video /
open VLC / VLC play / VLC pause / VLC volume up / VLC full screen / open a movie from my Videos / play the last video /
set a sleep timer for music / fade out music / volume to 50 / balance left / balance right / switch to headphones /
switch to speakers / switch microphone / mute microphone / unmute microphone / take a photo with the webcam /
record a video clip / record audio / play my voice notes / open Spotify / close Spotify / open Apple Music /
lyrics of this song / song recommendations (brain) / music for studying / music for sleeping / party mode playlist""",
    "Productivity": """set an alarm for tomorrow / snooze the alarm / list my alarms / delete an alarm / repeat alarm on weekdays /
start a pomodoro / stop the pomodoro / how long left on the timer / pause the timer / add a calendar event /
what's my next meeting / what's on tomorrow / move a meeting / cancel a meeting / free time today / week overview /
add to shopping list / read shopping list / clear shopping list / mark a to-do done / what's left to do /
prioritise my to-dos (brain) / daily planner (brain) / morning briefing / evening summary / habit tracker check-in /
water reminder every hour / stand-up reminder / medicine reminder / birthday reminders / save a quick idea /
search my notes / delete a note / read my last note / dictate a long note / start a stopwatch / stop the stopwatch /
lap the stopwatch / study session log / how much did I study this week / count working days / start my workday apps /
close my workday apps / focus mode (mute notifications + music) / meeting mode / break time / log my mood /
expense tracker add / how much did I spend this week / set a budget / bill due reminder / track a package reminder""",
    "Messages": """draft an email / reply to the last email (draft) / read my unread emails / how many unread emails /
email a file (draft) / email my notes (draft) / WhatsApp a contact (draft) / WhatsApp voice call / WhatsApp video call /
Telegram a contact (draft) / open Telegram / Discord message (draft) / open Teams / Teams call / Zoom meeting join /
Google Meet join / Skype call / add a contact / find a contact's number / read my contacts / send my location (draft) /
text a template (I'm running late) / schedule a message (draft) / read the last notification / clear notifications /
do not disturb for an hour / call mum (phone link) / missed calls (phone link) / read my last SMS (phone link)""",
    "Smart answers (brain + offline)": """define a word / synonyms / antonyms / spell a word / pronounce a word / rhymes with /
translate a sentence / what does this abbreviation mean / explain a concept simply / summarise text in the clipboard /
rewrite text more politely / fix grammar of the clipboard / write a short poem / tell a story / give me an idea /
quiz me / general knowledge question / history fact / science fact / how does X work / recipe idea from ingredients /
calories in food / healthy snack idea / workout of the day / stretch routine / breathing exercise / meditation guide /
gift ideas / name ideas / movie suggestion / book suggestion / travel tips / packing list / study tips / interview tips /
code explanation / write a Python function / regex helper / SQL helper / Excel formula helper / explain an error message""",
    "Fun": """flip a coin / roll a dice / roll two dice / random number / rock paper scissors / magic 8 ball / tell a joke /
tell a riddle / fun fact / quote of the day / compliment me / motivate me / would you rather / truth or dare /
trivia game / guess the number game / word of the day / tongue twister / count down from 10 / sing happy birthday /
random colour / pick a movie at random / pick a restaurant at random / random name / dad joke / pun / knock knock joke /
this day in history / random Wikipedia fact / horoscope (for fun)""",
    "Text tools": """read the clipboard / clipboard to uppercase / clipboard to lowercase / clipboard to title case / count words /
count characters / reverse text / remove extra spaces / remove line breaks / sort lines / remove duplicate lines /
copy today's date / copy the time / copy my IP / generate a password / generate a UUID / URL encode / URL decode /
base64 encode / base64 decode / make a slug / text to speech the clipboard / type my email address / type my address /
type a signature / save clipboard to a note / clear the clipboard / pretty-print JSON in clipboard / CSV to table""",
    "Developer": """open VS Code / open this project in VS Code / git status / git pull / git log summary / new Python venv /
pip list / pip install a package (confirm) / run a Python file / open Jupyter / open the Python docs / check if a port is free /
kill a process on a port (confirm) / start a local web server / open localhost / ping a host / DNS lookup / traceroute /
show my GPU stats / CUDA available? / show environment PATH / open Windows Terminal / open WSL / docker ps /
docker start / open GitHub Desktop / open Postman / format JSON file / count lines of code / today's commits""",
    "System care": """check for Windows updates / install updates (confirm) / restart for updates (confirm) / run a virus scan /
quick scan / check disk health / battery report / energy report / clear DNS cache / reset network (confirm) /
renew IP / flush temp files / clear browser cache / restart Explorer / restart audio service /
fix no sound / fix Wi-Fi / fix Bluetooth / high performance power plan / battery saver on / battery saver off /
create a restore point (confirm) / list startup apps / disable a startup app / sleep the PC / hibernate /
schedule shutdown in an hour / cancel scheduled shutdown / sign out (confirm) / turn the screen off""",
    "Office apps": """new Word document / new Excel sheet / new PowerPoint / open last Word file / save as PDF / print this /
Excel sum the column / Excel add a row / PowerPoint next slide / PowerPoint previous slide / start the slideshow /
end the slideshow / Word count / insert today's date / insert a table / spell check / read this document aloud /
dictate into Word / OneNote new page / Outlook new email / Outlook today's calendar""",
    "Smart home (Arduino, later)": """turn on the light / turn off the light / dim the light / light colour red / light colour blue /
fan on / fan off / fan speed up / fan speed down / room temperature / room humidity / is the door open /
motion alert on / motion alert off / plug 1 on / plug 1 off / plug 2 on / plug 2 off / goodnight scene /
good morning scene / movie scene / party lights / all off / water the plant / plant soil moisture""",
    "Face & security": """who is at the camera / how many people can you see / add a family member's face / forget a face /
list known faces / intruder photos today / delete intruder photos / lock when I leave on/off / unlock with face /
guest mode / private mode (camera off) / mic off for an hour / show what Nova saved about me / delete my data (confirm)""",
    "Money & shopping": """currency rate today / gold price / petrol price / crypto price (read only) / stock watchlist /
add a stock to my watchlist / my watchlist today / market open or closed / Sensex today / Nifty today / FTSE today /
compare prices on Amazon and Flipkart / add to wishlist note / price drop reminder / split an expense / loan EMI calculator /
simple interest / compound interest / savings goal tracker / monthly budget left / convert salary per hour / VAT calculator /
GST calculator / discount calculator / unit price compare""",
    "Travel & maps": """directions home / directions to work / how far is a place / travel time by car / travel time by train /
nearest metro station / weather at my destination / time difference with a city / pack for a trip (brain) /
visa info search / currency for a country / emergency numbers of a country / translate a phrase for travel /
open Google Maps here / save a place / my saved places / traffic now / sunrise time / sunset time / moon phase /
high tide time / UV index / air quality / pollen count / is it going to rain in the next hour""",
    "Learning & study": """start a study timer / flashcard quiz / add a flashcard / review flashcards / explain like I'm 5 (brain) /
practice maths questions / spelling test / vocabulary quiz / periodic table lookup / element facts / formula lookup /
physics constant lookup / solve an equation / plot a function / unit circle values / derivative of a function /
integral of a function / matrix multiply / statistics of numbers / open my course page / today's lecture notes /
exam countdown / study streak / homework reminder / read a PDF aloud""",
    "Health & wellbeing": """drink water reminder / eye break every 20 minutes (20-20-20) / posture check reminder /
log a workout / log sleep hours / steps today (phone link) / heart rate (watch, later) / calories burned estimate /
guided breathing 1 minute / box breathing / calm music / sleep sounds / bedtime reminder / wake up gently alarm /
medicine taken log / doctor appointment reminder / period tracker reminder / mood check-in / gratitude note /
screen time today""",
    "News & info": """tech news / sports news / business news / science news / India news / UK news /
world news / football score / F1 standings / match schedule today / IPL table / Premier League table /
new movies this week / trending on YouTube / trending on GitHub / Hacker News top / weather alerts / earthquake alerts /
holiday today / public holidays this month / festival dates / on this day in history / word of the day""",
    "Camera & photos": """take a selfie / take a photo in 3 seconds / photo burst / record a 10 second video / open the camera app /
show my last photo / slideshow of my photos / photos from today / set my last photo as wallpaper / blur the background (video calls) /
mirror the camera / camera brightness up / camera brightness down / scan a QR code / scan a document / read text from a photo (OCR) /
copy text from the screen (OCR) / describe what the camera sees (later) / count people on camera / is the camera on""",
    "Accessibility & screen": """night light on / night light off / airplane mode on / airplane mode off / hotspot on / hotspot off /
make text bigger / make text smaller / bigger mouse pointer / high contrast on / high contrast off / colour filters on /
colour filters off / live captions on / live captions off / read the selected text aloud / read the screen title /
slow down speech / mono audio on / mono audio off / sticky keys off / screen rotate / screen refresh rate / second screen only /
duplicate screens / extend screens / PC screen only / brightness 100 for presenting""",
    "Nova itself": """what can you do / help with files / list my tasks by group / change your voice / speak faster /
speak slower / be quieter / stop listening for 10 minutes / sleep mode / wake up / restart Nova / show Nova's log /
how accurate are you / what did you hear / repeat that slower / change the wake word sensitivity / switch to typing mode /
check for Nova updates / report a bug (note) / show my learning fixes / retrain now / brain on / brain off /
which model are you using / how much GPU are you using / goodnight Nova""",
}


def main():
    core = sorted({json.loads(l)["intent"] for l in open(ROOT / "data/processed/intents_train.jsonl", encoding="utf-8")} - {"unknown"})
    by_group = defaultdict(list)
    for t in plugins.TASKS.values():
        by_group[t.group].append(t)

    planned = {g: [x.strip() for x in txt.replace("\n", " ").split(" / ") if x.strip()] for g, txt in PLANNED.items()}
    n_built = len(core) + len(plugins.TASKS)
    n_planned = sum(len(v) for v in planned.values())

    out = ["# Nova's tasks", "",
           f"**{n_built} built** ({len(core)} core + {len(plugins.TASKS)} plugin tasks) and **{n_planned} planned**, "
           f"so **{n_built + n_planned} in total**.", "",
           "This file is generated by `python tools/task_list.py`, so the built list always matches the code.", "",
           "## How Nova picks a task", "",
           "1. Whisper turns your voice into text.",
           "2. The trained intent model (DistilBERT) checks the 50 core tasks first, which takes a few milliseconds.",
           "3. The finder (`assistant/plugins/finder.py`) compares the sentence with every plugin task's example sentences and takes the closest one.",
           "4. If nothing is close enough, the AI brain gets the 5 closest tasks as options and picks one, or just answers.",
           "", "## How to add a task", "",
           "Make a function in any file in `assistant/plugins/`, give it a name and a few example sentences, and restart Nova. No retraining is needed:",
           "", "```python", "@task(\"flip_coin\", \"flip a coin\", \"heads or tails\", \"toss a coin\", group=\"fun\")",
           "def flip_coin(text):", "    return random.choice([\"Heads.\", \"Tails.\"])", "```", "",
           f"## Built: core tasks ({len(core)}, trained model)", "", ", ".join(c.replace("_", " ") for c in core), ""]
    for g, ts in sorted(by_group.items(), key=lambda kv: -len(kv[1])):
        out += [f"## Built: {g} ({len(ts)})", ""]
        out += [f"- **{t.name.replace('_', ' ')}**: \"{t.says[0]}\"" for t in ts] + [""]
    for g, items in planned.items():
        out += [f"## Planned: {g} ({len(items)})", "", ", ".join(items), ""]
    (ROOT / "TASKS.md").write_text("\n".join(out), encoding="utf-8")
    print(f"built {n_built}, planned {n_planned}, total {n_built + n_planned}")


if __name__ == "__main__":
    main()
