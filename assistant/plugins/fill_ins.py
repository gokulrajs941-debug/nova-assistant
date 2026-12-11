"""Fill-in-the-blank tasks: one task, thousands of things it can do.
    "open <any website>"          -> DuckDuckGo's "first result" jump, so it works for any site
    "time in <any of ~400 cities>" -> every city in Windows' own time zone list
    "sunrise / sunset in <city>"   -> worked out with the astral maths below, offline"""
import math
import re
import webbrowser
from datetime import datetime, date, timedelta, timezone
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo, available_timezones

from .base import task, after

# ---- every city in the tz database: "America/New_York" -> "new york" ----
CITIES = {}
for z in available_timezones():
    parts = z.split("/")
    if parts[0] in ("Etc", "SystemV", "US", "Canada", "Mexico", "Brazil", "Chile") or len(parts) < 2:
        continue
    CITIES[parts[-1].replace("_", " ").lower()] = z
CITIES.update({"india": "Asia/Kolkata", "chennai": "Asia/Kolkata", "delhi": "Asia/Kolkata", "mumbai": "Asia/Kolkata",
               "bangalore": "Asia/Kolkata", "bengaluru": "Asia/Kolkata", "hyderabad": "Asia/Kolkata",
               "coimbatore": "Asia/Kolkata", "madurai": "Asia/Kolkata", "uk": "Europe/London", "england": "Europe/London",
               "usa": "America/New_York", "america": "America/New_York", "california": "America/Los_Angeles",
               "san francisco": "America/Los_Angeles", "seattle": "America/Los_Angeles", "texas": "America/Chicago",
               "japan": "Asia/Tokyo", "china": "Asia/Shanghai", "beijing": "Asia/Shanghai", "germany": "Europe/Berlin",
               "france": "Europe/Paris", "australia": "Australia/Sydney", "canada": "America/Toronto",
               "uae": "Asia/Dubai", "abu dhabi": "Asia/Dubai", "saudi arabia": "Asia/Riyadh", "sri lanka": "Asia/Colombo",
               "malaysia": "Asia/Kuala_Lumpur", "singapore": "Asia/Singapore", "korea": "Asia/Seoul",
               "russia": "Europe/Moscow", "italy": "Europe/Rome", "spain": "Europe/Madrid", "manchester": "Europe/London",
               "birmingham": "Europe/London", "edinburgh": "Europe/London", "glasgow": "Europe/London"})
NAMES = sorted(CITIES, key=len, reverse=True)

# rough city positions for sunrise / sunset (lat, lon)
PLACES = {"london": (51.5, -0.12), "manchester": (53.48, -2.24), "chennai": (13.08, 80.27), "delhi": (28.61, 77.21),
          "mumbai": (19.08, 72.88), "bangalore": (12.97, 77.59), "new york": (40.71, -74.0), "tokyo": (35.68, 139.69),
          "dubai": (25.2, 55.27), "sydney": (-33.87, 151.21), "paris": (48.86, 2.35), "singapore": (1.35, 103.82),
          "los angeles": (34.05, -118.24), "toronto": (43.65, -79.38), "berlin": (52.52, 13.4), "colombo": (6.93, 79.85)}


def city(text):
    low = " " + re.sub(r"[^a-z ]", " ", text.lower()) + " "
    return next((c for c in NAMES if f" {c} " in low), None)


@task("time_anywhere", "what time is it in kathmandu", "time in reykjavik", "current time in nairobi",
      "what's the time in honolulu right now", "local time in lagos", "what time is it in new york now",
      "what's the time in tokyo", "time in dubai right now", "what time is it in london at the moment",
      "time in sydney", group="fill in", safe=True)
def time_anywhere(text):
    c = city(text)
    if not c:
        return "I don't know that place's time zone."
    now = datetime.now(ZoneInfo(CITIES[c]))
    diff = (now.utcoffset() - datetime.now().astimezone().utcoffset()).total_seconds() / 3600
    ahead = "" if diff == 0 else f", {abs(diff):g} hours {'ahead of' if diff > 0 else 'behind'} you"
    return f"It's {now.strftime('%I:%M %p').lstrip('0')} on {now.strftime('%A')} in {c.title()}{ahead}."


@task("time_difference", "what's the time difference with india", "how many hours ahead is tokyo",
      "time difference between london and new york", group="fill in", safe=True)
def time_difference(text):
    low = text.lower()
    found = [c for c in NAMES if re.search(rf"\b{re.escape(c)}\b", low)]
    found = [c for i, c in enumerate(found) if not any(c in o for o in found[:i])][:2]
    if not found:
        return "Which places?"
    off = lambda c: datetime.now(ZoneInfo(CITIES[c])).utcoffset().total_seconds() / 3600
    a = found[0]
    b_off, b_name = (off(found[1]), found[1].title()) if len(found) > 1 else \
        (datetime.now().astimezone().utcoffset().total_seconds() / 3600, "you")
    d = off(a) - b_off
    if d == 0:
        return f"{a.title()} is on the same time as {b_name}."
    return f"{a.title()} is {abs(d):g} hours {'ahead of' if d > 0 else 'behind'} {b_name}."


@task("open_any_website", "open the bbc weather website", "go to the irctc website", "open the nasa website",
      "take me to the python website", "open the website for tesla", group="fill in")
def open_any_website(text):
    name = re.sub(r"\b(open|go to|take me to|the|website|site|web page|for|official|please)\b", " ", text.lower())
    name = re.sub(r"\s+", " ", name).strip(" .?!")
    if not name:
        return "Which website?"
    if re.fullmatch(r"[\w.-]+\.[a-z]{2,}", name):
        webbrowser.open("https://" + name)
    else:
        webbrowser.open("https://duckduckgo.com/?q=" + quote_plus("! " + name + " official site"))
    return f"Opening the {name} website."


def sun(lat, lon, day, rising):
    """NOAA's simple sunrise equation, good to a couple of minutes - returns UTC datetime or None"""
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eq = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
    cos_ha = (math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(dec))
              - math.tan(math.radians(lat)) * math.tan(dec))
    if abs(cos_ha) > 1:
        return None
    ha = math.degrees(math.acos(cos_ha)) * (1 if rising else -1)
    mins = 720 - 4 * (lon + ha) - eq
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(minutes=mins)


@task("sunrise_sunset", "what time is sunset", "when is sunrise tomorrow", "sunset in chennai", "when does the sun rise in london",
      group="fill in", safe=True)
def sunrise_sunset(text):
    c = city(text)
    c = c if c in PLACES else "london"
    day = date.today() + timedelta(days=1 if "tomorrow" in text else 0)
    rising = "rise" in text
    t = sun(*PLACES[c], day, rising)
    if t is None:
        return "The sun doesn't rise or set there today."
    local = t.astimezone(ZoneInfo(CITIES[c]))
    return f"{'Sunrise' if rising else 'Sunset'} in {c.title()} is at {local.strftime('%I:%M %p').lstrip('0')}."


@task("moon_phase", "what's the moon phase", "is it a full moon tonight", "moon tonight", group="fill in", safe=True)
def moon_phase(text):
    age = ((datetime.now(timezone.utc) - datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)).total_seconds() / 86400) % 29.530589
    names = [(1.85, "a new moon"), (5.54, "a waxing crescent"), (9.23, "a first quarter"), (12.92, "a waxing gibbous"),
             (16.61, "a full moon"), (20.3, "a waning gibbous"), (23.99, "a last quarter"), (27.68, "a waning crescent"),
             (30, "a new moon")]
    return f"It's {next(n for d, n in names if age < d)} tonight."


def count():
    return len(CITIES)
