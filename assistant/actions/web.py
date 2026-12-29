"""Web tasks - all free services, no API keys.

speed test     speed.cloudflare.com
weather        open-meteo.com (geocoding + forecast)
wikipedia      wikipedia REST API
news           Google News RSS
currency       frankfurter.app (ECB rates)
stocks         Yahoo Finance chart endpoint (unofficial)
translate      Google's free web endpoint, mymemory.translated.net as backup
dictionary     dictionaryapi.dev
recipes        themealdb.com
the rest just opens the browser / Spotify at the right page
"""
import re
import time
import webbrowser
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus, quote

import requests
from rapidfuzz import process, fuzz

from .base import action
from .pc import has, number
from .. import config

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NovaAssistant/0.1"}
TIMEOUT = 8


def get(url, **params):
    r = requests.get(url, params=params or None, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r


def first_sentences(text, n=2):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


# ---------------------------------------------------------------- speed test

@action("internet_speed")
def internet_speed(text, slots):
    size = 25_000_000
    t0 = time.time()
    r = requests.get(f"https://speed.cloudflare.com/__down?bytes={size}", headers=HEADERS, timeout=60, stream=True)
    got = sum(len(chunk) for chunk in r.iter_content(256 * 1024))
    mbps = got * 8 / (time.time() - t0) / 1e6
    t0 = time.time()
    requests.get("https://speed.cloudflare.com/__down?bytes=0", headers=HEADERS, timeout=TIMEOUT)
    ping = (time.time() - t0) * 1000
    return f"Download about {mbps:.0f} megabits per second, ping {ping:.0f} milliseconds."


# ---------------------------------------------------------------- open in browser

@action("google_search")
def google_search(text, slots):
    q = slots.get("query") or re.sub(r"^.*?\b(search( google| the web)?( for)?|google|look up|find)\s+", "", text)
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(q))
    return f"Here's what Google found for {q}."


@action("youtube")
def youtube(text, slots):
    q = slots.get("video") or re.sub(r"^.*?\b(youtube|play|search youtube for)\s+", "", text)
    url = "https://www.youtube.com/results?search_query=" + quote_plus(q)
    if has(text, "play", "put on"):
        # grab the first video id from the results page and play that one straight away
        try:
            ids = re.findall(r'"videoId":"([\w-]{11})"', get(url).text)
            if ids:
                webbrowser.open(f"https://www.youtube.com/watch?v={ids[0]}")
                return f"Playing {q} on YouTube."
        except requests.RequestException:
            pass
    webbrowser.open(url)
    return f"Here's {q} on YouTube."


WEBSITES = {
    "github": "github.com", "gmail": "mail.google.com", "google drive": "drive.google.com",
    "amazon": "amazon.co.uk", "netflix": "netflix.com", "linkedin": "linkedin.com",
    "stack overflow": "stackoverflow.com", "chatgpt": "chatgpt.com", "claude": "claude.ai",
    "bbc news": "bbc.co.uk/news", "bbc": "bbc.co.uk", "flipkart": "flipkart.com",
    "hugging face": "huggingface.co", "kaggle": "kaggle.com", "instagram": "instagram.com",
    "reddit": "reddit.com", "youtube": "youtube.com", "facebook": "facebook.com", "x": "x.com",
    "twitter": "x.com", "wikipedia": "wikipedia.org", "outlook": "outlook.live.com",
    "google": "google.com", "maps": "maps.google.com", "whatsapp web": "web.whatsapp.com",
}


@action("open_website")
def open_website(text, slots):
    name = (slots.get("website") or text).lower()
    name = re.sub(r"\b(dot com|website|site|the)\b", "", name).strip()
    hit = process.extractOne(name, list(WEBSITES), scorer=fuzz.WRatio, score_cutoff=85)
    if hit:
        url = WEBSITES[hit[0]]
    elif re.fullmatch(r"[a-z0-9-]+", name.replace(" ", "")):
        url = name.replace(" ", "") + ".com"      # best guess
    else:
        return google_search(text, {"query": name})
    webbrowser.open("https://" + url)
    return f"Opening {hit[0] if hit else url}."


@action("directions")
def directions(text, slots):
    place = slots.get("place") or re.sub(r"^.*?\b(to|is)\s+", "", text)
    webbrowser.open("https://www.google.com/maps/dir/?api=1&destination=" + quote_plus(place))
    return f"Here's the route to {place}."


@action("sports_score")
def sports_score(text, slots):
    team = slots.get("team")
    q = f"{team} score" if team else ("cricket score" if "cricket" in text else "football scores")
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(q))
    return f"Here are the latest {q}s." if not team else f"Here's the latest {team} score."


@action("play_music")
def play_music(text, slots):
    what = slots.get("music")
    if not what:
        webbrowser.open("spotify:")       # just open Spotify where it left off
        return "Opening Spotify."
    webbrowser.open("spotify:search:" + quote(what))
    return f"Searching Spotify for {what}. Press play on the top result."


# ---------------------------------------------------------------- answers

@action("wikipedia")
def wikipedia(text, slots):
    topic = slots.get("topic") or re.sub(r"^.*?\b(about|who was|who is|what is|wikipedia)\s+", "", text)
    hits = get("https://en.wikipedia.org/w/api.php", action="opensearch", search=topic, limit=1,
               namespace=0, format="json").json()
    if not hits[1]:
        return f"I couldn't find anything about {topic}."
    title = hits[1][0]
    page = get("https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(title.replace(" ", "_"))).json()
    return first_sentences(page.get("extract", ""), 2) or f"I found {title} but it has no summary."


WMO = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy",
       51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
       65: "heavy rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
       81: "rain showers", 82: "heavy showers", 95: "thunderstorms", 96: "thunderstorms with hail"}


@action("weather")
def weather(text, slots):
    city = slots.get("city") or config.HOME_CITY
    geo = get("https://geocoding-api.open-meteo.com/v1/search", name=city, count=1).json().get("results")
    if not geo:
        return f"I couldn't find {city}."
    g = geo[0]
    w = get("https://api.open-meteo.com/v1/forecast", latitude=g["latitude"], longitude=g["longitude"],
            current="temperature_2m,weather_code", daily="temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,weather_code", timezone="auto", forecast_days=2).json()
    tomorrow = has(text, "tomorrow")
    d = 1 if tomorrow else 0
    hi, lo = round(w["daily"]["temperature_2m_max"][d]), round(w["daily"]["temperature_2m_min"][d])
    rain = w["daily"]["precipitation_probability_max"][d]
    sky = WMO.get(w["daily"]["weather_code"][d], "mixed")
    if tomorrow:
        return f"Tomorrow in {g['name']}: {sky}, {lo} to {hi} degrees, {rain} percent chance of rain."
    now = round(w["current"]["temperature_2m"])
    return f"It's {now} degrees in {g['name']}, {WMO.get(w['current']['weather_code'], sky)}. " \
           f"High of {hi}, {rain} percent chance of rain."


@action("news")
def news(text, slots):
    region = config.NEWS_REGION
    topic = slots.get("topic")
    if not topic and has(text, "tech", "technology"):
        topic = "technology"
    base = "https://news.google.com/rss"
    url = f"{base}/search?q={quote_plus(topic)}" if topic else base
    rss = get(f"{url}{'&' if topic else '?'}hl=en-{region}&gl={region}&ceid={region}:en").text
    titles = [item.findtext("title") for item in ET.fromstring(rss).iter("item")][:3]
    titles = [re.sub(r"\s+-\s+[^-]+$", "", t) for t in titles]        # drop " - BBC News"
    if not titles:
        return "I couldn't get the news right now."
    return "Here are the top headlines. " + ". ".join(titles) + "."


# ---------------------------------------------------------------- look up (for the brain)

def look_up(query, n=4):
    """a few short lines from the web about `query`, so the brain can answer things it doesn't know
    (anything recent, prices, who won what...). Free, no keys: Wikipedia + Google News headlines.
    Returns "" when nothing came back - the brain then says it isn't sure instead of guessing."""
    notes = []
    try:      # wikipedia - facts, people, places, how things work
        hits = get("https://en.wikipedia.org/w/api.php", action="query", list="search", srsearch=query,
                   srlimit=2, format="json").json()["query"]["search"]
        for h in hits:
            page = get("https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(h["title"].replace(" ", "_"))).json()
            if page.get("extract"):
                notes.append(f"{h['title']}: {first_sentences(page['extract'], 3)}")
    except (requests.RequestException, KeyError, ValueError):
        pass
    try:      # news - anything from the last few days
        region = config.NEWS_REGION
        rss = get(f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-{region}&gl={region}&ceid={region}:en").text
        for item in list(ET.fromstring(rss).iter("item"))[:n]:
            title = re.sub(r"\s+-\s+[^-]+$", "", item.findtext("title") or "")
            when = (item.findtext("pubDate") or "")[5:16]       # "18 Dec 2026"
            if title:
                notes.append(f"News ({when}): {title}")
    except (requests.RequestException, ET.ParseError):
        pass
    return "\n".join(notes[:n + 2])


CURRENCIES = {"pound": "GBP", "pounds": "GBP", "quid": "GBP", "dollar": "USD", "dollars": "USD",
              "euro": "EUR", "euros": "EUR", "rupee": "INR", "rupees": "INR", "yen": "JPY",
              "dirham": "AED", "dirhams": "AED", "yuan": "CNY", "franc": "CHF", "francs": "CHF",
              "ringgit": "MYR", "singapore dollar": "SGD", "australian dollar": "AUD", "canadian dollar": "CAD"}


SPOKEN = {"GBP": "pound", "USD": "dollar", "EUR": "euro", "INR": "rupee", "JPY": "yen", "AED": "dirham",
          "CNY": "yuan", "CHF": "franc", "MYR": "ringgit", "SGD": "Singapore dollar", "AUD": "Australian dollar",
          "CAD": "Canadian dollar"}


def spoken(code, amount):
    """'GBP', 100 -> 'pounds' so the voice says it naturally"""
    name = SPOKEN.get(code, code)
    return name if amount == 1 or name in ("yen", code) else name + "s"


def to_code(word):
    if not word:
        return None
    word = word.lower().strip()
    if word.upper() in CURRENCIES.values():
        return word.upper()
    hit = process.extractOne(word, list(CURRENCIES), scorer=fuzz.WRatio, score_cutoff=80)
    return CURRENCIES[hit[0]] if hit else None


@action("currency")
def currency(text, slots):
    found = [CURRENCIES[w] for w in re.findall(r"[a-z]+", text.lower()) if w in CURRENCIES]
    src = to_code(slots.get("currency")) or (found[0] if found else config.HOME_CURRENCY)
    dst = to_code(slots.get("currency2")) or next((c for c in found if c != src), None)
    if dst is None:
        dst = "INR" if src != "INR" else config.HOME_CURRENCY
    amount = float(slots.get("amount") or number(text) or 1)
    data = get("https://api.frankfurter.app/latest", amount=amount, **{"from": src, "to": dst}).json()
    value = data["rates"][dst]
    return f"{amount:g} {spoken(src, amount)} is {value:,.2f} {spoken(dst, value)}.".replace(".00 ", " ")


@action("stock_price")
def stock_price(text, slots):
    company = slots.get("company") or text
    found = get("https://query2.finance.yahoo.com/v1/finance/search", q=company, quotesCount=1, newsCount=0).json()
    quotes = [q for q in found.get("quotes", []) if q.get("symbol")]
    if not quotes:
        return f"I couldn't find a stock for {company}."
    sym = quotes[0]["symbol"]
    name = quotes[0].get("shortname") or company
    meta = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", range="1d", interval="1d").json()
    meta = meta["chart"]["result"][0]["meta"]
    price, prev = meta["regularMarketPrice"], meta.get("chartPreviousClose") or meta.get("previousClose")
    move = ""
    if prev:
        pct = (price - prev) / prev * 100
        move = f", {'up' if pct >= 0 else 'down'} {abs(pct):.1f} percent today"
    return f"{name} is at {price:,.2f} {meta.get('currency', '')}{move}."


LANGS = {"tamil": "ta", "hindi": "hi", "french": "fr", "spanish": "es", "german": "de", "japanese": "ja",
         "malayalam": "ml", "telugu": "te", "kannada": "kn", "arabic": "ar", "chinese": "zh", "italian": "it",
         "korean": "ko", "russian": "ru", "portuguese": "pt", "bengali": "bn", "urdu": "ur"}


@action("translate")
def translate(text, slots):
    lang = (slots.get("lang") or "").lower()
    if lang not in LANGS:
        lang = next((l for l in LANGS if l in text.lower()), None)
    if not lang:
        return "Which language should I translate to?"
    phrase = slots.get("phrase") or re.sub(rf"^.*?\b(translate|say)\s+|\s+(in|to|into)\s+{lang}.*$", "", text)
    try:
        # Google's free web-translate endpoint, much better than MyMemory for Tamil / Hindi
        data = get("https://translate.googleapis.com/translate_a/single", client="gtx",
                   sl=config.TRANSLATE_FROM, tl=LANGS[lang], dt="t", q=phrase).json()
        out = "".join(part[0] for part in data[0])
    except (requests.RequestException, ValueError, IndexError, TypeError):
        data = get("https://api.mymemory.translated.net/get", q=phrase,
                   langpair=f"{config.TRANSLATE_FROM}|{LANGS[lang]}").json()
        out = data["responseData"]["translatedText"]
    return f"In {lang.capitalize()}, {phrase} is: {out}"


@action("define_word")
def define_word(text, slots):
    word = (slots.get("word") or text.split()[-1]).lower()
    try:
        data = get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{quote(word)}").json()
    except requests.HTTPError:
        return f"I couldn't find the word {word}."
    m = data[0]["meanings"][0]
    d = m["definitions"][0]["definition"]
    if has(text, "spell"):
        return f"{word} is spelled {' '.join(word.upper())}."
    if has(text, "synonym"):
        syn = m.get("synonyms") or [s for x in m["definitions"] for s in x.get("synonyms", [])]
        return f"Another word for {word} is {', '.join(syn[:3])}." if syn else f"I don't have synonyms for {word}."
    return f"{word.capitalize()}, {m['partOfSpeech']}: {d}"


@action("recipe")
def recipe(text, slots):
    dish = slots.get("dish")
    if not dish:
        meal = get("https://www.themealdb.com/api/json/v1/1/random.php").json()["meals"][0]
        kind = " ".join(x for x in [meal.get("strArea"), (meal.get("strCategory") or "").lower()] if x)
        return f"How about {meal['strMeal']}? It's a {kind} dish." if kind else f"How about {meal['strMeal']}?"
    meals = get("https://www.themealdb.com/api/json/v1/1/search.php", s=dish).json().get("meals")
    if not meals:
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(dish + " recipe"))
        return f"Here are some {dish} recipes."
    m = meals[0]
    ingredients = [m[f"strIngredient{i}"] for i in range(1, 21) if (m.get(f"strIngredient{i}") or "").strip()]
    if m.get("strSource") or m.get("strYoutube"):
        webbrowser.open(m.get("strYoutube") or m["strSource"])
    return f"{m['strMeal']} needs {len(ingredients)} things, like {', '.join(ingredients[:5]).lower()}. I've opened the recipe."
