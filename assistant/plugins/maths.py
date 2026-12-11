"""Smart answers: maths and unit conversion, done in Python - exact, instant, offline.
(The core calculator task does plain sums; these are the rest.)"""
import math
import re
from datetime import date, datetime

from .base import task, numbers, nice

# unit -> (kind, how many base units). base: metre, kilogram, litre, m/s, square metre, byte, second
UNITS = {
    "mm": ("len", 0.001), "millimetre": ("len", 0.001), "millimeter": ("len", 0.001),
    "cm": ("len", 0.01), "centimetre": ("len", 0.01), "centimeter": ("len", 0.01),
    "m": ("len", 1), "metre": ("len", 1), "meter": ("len", 1),
    "km": ("len", 1000), "kilometre": ("len", 1000), "kilometer": ("len", 1000),
    "inch": ("len", 0.0254), "inches": ("len", 0.0254), "in": ("len", 0.0254),
    "foot": ("len", 0.3048), "feet": ("len", 0.3048), "ft": ("len", 0.3048),
    "yard": ("len", 0.9144), "mile": ("len", 1609.344), "nautical mile": ("len", 1852),
    "mg": ("mass", 1e-6), "milligram": ("mass", 1e-6), "g": ("mass", 0.001), "gram": ("mass", 0.001),
    "kg": ("mass", 1), "kilo": ("mass", 1), "kilogram": ("mass", 1), "tonne": ("mass", 1000), "ton": ("mass", 1000),
    "pound": ("mass", 0.45359237), "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237),
    "ounce": ("mass", 0.0283495), "oz": ("mass", 0.0283495), "stone": ("mass", 6.35029),
    "ml": ("vol", 0.001), "millilitre": ("vol", 0.001), "milliliter": ("vol", 0.001),
    "litre": ("vol", 1), "liter": ("vol", 1), "l": ("vol", 1),
    "cup": ("vol", 0.2365882), "pint": ("vol", 0.568261), "gallon": ("vol", 4.54609),
    "us gallon": ("vol", 3.785411), "teaspoon": ("vol", 0.00492892), "tablespoon": ("vol", 0.0147868),
    "fluid ounce": ("vol", 0.0284131),
    "kmh": ("speed", 1 / 3.6), "km/h": ("speed", 1 / 3.6), "kilometres per hour": ("speed", 1 / 3.6),
    "mph": ("speed", 0.44704), "miles per hour": ("speed", 0.44704), "knot": ("speed", 0.514444),
    "m/s": ("speed", 1), "metres per second": ("speed", 1),
    "square metre": ("area", 1), "square meter": ("area", 1), "square foot": ("area", 0.092903),
    "square feet": ("area", 0.092903), "acre": ("area", 4046.86), "hectare": ("area", 10000),
    "square kilometre": ("area", 1e6), "square mile": ("area", 2.58999e6),
    "byte": ("data", 1), "kb": ("data", 1e3), "kilobyte": ("data", 1e3), "mb": ("data", 1e6),
    "megabyte": ("data", 1e6), "gb": ("data", 1e9), "gigabyte": ("data", 1e9), "tb": ("data", 1e12),
    "terabyte": ("data", 1e12), "bit": ("data", 0.125), "megabit": ("data", 125000),
    "second": ("time", 1), "minute": ("time", 60), "hour": ("time", 3600), "day": ("time", 86400),
    "week": ("time", 604800), "month": ("time", 2629746), "year": ("time", 31556952),
    "calorie": ("energy", 4.184), "kcal": ("energy", 4184), "kilocalorie": ("energy", 4184),
    "joule": ("energy", 1), "kj": ("energy", 1000), "kwh": ("energy", 3.6e6),
}
NAMES = sorted(UNITS, key=len, reverse=True)
UNIT_RE = "|".join(re.escape(u) + "(?:e?s)?" for u in NAMES)


def unit(word):
    w = word.lower().strip()
    for cand in (w, w.rstrip("s"), w[:-2] if w.endswith("es") else w):
        if cand in UNITS:
            return cand
    return None


def convert_units(text):
    m = re.search(rf"(-?[\d.,]+)\s*({UNIT_RE})\b.*?\b(?:to|in|into)\s+({UNIT_RE})\b", text.lower())
    if not m:
        return None
    x, a, b = float(m.group(1).replace(",", "")), unit(m.group(2)), unit(m.group(3))
    if not a or not b or UNITS[a][0] != UNITS[b][0]:
        return None
    y = x * UNITS[a][1] / UNITS[b][1]
    return f"{nice(x)} {m.group(2)} is {nice(round(y, 4))} {m.group(3)}."


@task("convert_length", "how many feet in 3 metres", "convert 10 km to miles", "5 inches in cm",
      "how tall is 180 cm in feet", "convert 100 yards to metres", group="maths")
def convert_length(text):
    return convert_units(text) or feet_inches(text) or "Say it like: convert 10 kilometres to miles."


def feet_inches(text):
    n = numbers(text)
    if n and re.search(r"\bcm\b|centimet", text) and "feet" in text:
        inches = n[0] / 2.54
        return f"{nice(n[0])} cm is {int(inches // 12)} feet {inches % 12:.0f} inches."
    return None


@task("convert_weight", "convert 70 kg to pounds", "how many grams in a pound", "10 stone in kg", "200 g in ounces",
      group="maths")
def convert_weight(text):
    if not numbers(text):
        text = "1 " + text
    return convert_units(re.sub(r"how many (\w+) in an? (\w+)", r"1 \2 to \1", text)) or "Say it like: convert 70 kg to pounds."


@task("convert_volume", "convert 2 litres to cups", "how many ml in a tablespoon", "3 pints in litres", group="maths")
def convert_volume(text):
    return convert_units(re.sub(r"how many (\w+) in an? (\w+)", r"1 \2 to \1", text)) or "Say it like: convert 2 litres to cups."


@task("convert_speed", "convert 60 mph to km/h", "100 kmh in mph", "how fast is 20 knots in mph", group="maths")
def convert_speed(text):
    return convert_units(text) or "Say it like: convert 60 mph to km/h."


@task("convert_area", "convert 2 acres to square metres", "how many square feet in 50 square metres",
      "1 hectare in acres", group="maths")
def convert_area(text):
    return convert_units(text) or "Say it like: convert 2 acres to square metres."


@task("convert_data", "how many mb in 3 gb", "convert 500 mb to gb", "1 terabyte in gigabytes", group="maths")
def convert_data(text):
    return convert_units(re.sub(r"how many (\w+) in ([\d.]+) (\w+)", r"\2 \3 to \1", text)) or "Say it like: convert 500 MB to GB."


@task("convert_time_units", "how many seconds in a day", "convert 90 minutes to hours", "how many hours in a week",
      "how many days in 3 years", group="maths")
def convert_time_units(text):
    text = re.sub(r"how many (\w+) (?:are )?in (?:an? )?([\d.]+ )?(\w+)", lambda m: f"{m.group(2) or '1 '}{m.group(3)} to {m.group(1)}", text)
    return convert_units(text) or "Say it like: convert 90 minutes to hours."


@task("convert_energy", "convert 500 calories to kilojoules", "how many joules in a kwh", group="maths")
def convert_energy(text):
    return convert_units(re.sub(r"how many (\w+) in an? (\w+)", r"1 \2 to \1", text)) or "Say it like: convert 500 calories to kilojoules."


@task("convert_temperature", "convert 30 celsius to fahrenheit", "what's 100 fahrenheit in celsius",
      "20 degrees in fahrenheit", "convert 300 kelvin to celsius", group="maths")
def convert_temperature(text):
    n = numbers(text)
    if not n:
        return "Say it like: convert 30 celsius to fahrenheit."
    t, low = n[0], text.lower()
    first = re.search(r"celsius|centigrade|fahrenheit|kelvin|degrees", low)
    src = first.group(0) if first else "celsius"
    dst = "celsius" if src == "fahrenheit" or "to celsius" in low or "in celsius" in low else "fahrenheit"
    if "kelvin" in low and src != "kelvin":
        dst = "kelvin"
    c = (t - 32) * 5 / 9 if src == "fahrenheit" else t - 273.15 if src == "kelvin" else t
    out = c if dst == "celsius" else c + 273.15 if dst == "kelvin" else c * 9 / 5 + 32
    return f"{nice(t)} degrees {src if src != 'degrees' else 'celsius'} is {out:.1f} {dst}."


@task("percent_of", "what's 15 percent of 80", "20% of 350", "calculate 7.5 percent of 1200", group="maths")
def percent_of(text):
    n = numbers(text)
    return f"{nice(n[0])} percent of {nice(n[1])} is {nice(n[0] * n[1] / 100)}." if len(n) >= 2 else "Say it like: 15 percent of 80."


@task("percent_change", "what percent is 30 of 120", "30 out of 40 as a percentage", "percentage change from 50 to 65",
      group="maths")
def percent_change(text):
    n = numbers(text)
    if len(n) < 2:
        return "Give me two numbers."
    if "change" in text or "increase" in text or "decrease" in text or "from" in text:
        return f"That's a {nice((n[1] - n[0]) / n[0] * 100)} percent change."
    return f"{nice(n[0])} is {nice(n[0] / n[1] * 100)} percent of {nice(n[1])}."


@task("tip_calculator", "work out a 10 percent tip on 45", "how much tip on 60 pounds", "split 90 between 4 people",
      "split the bill of 120 three ways", group="maths")
def tip_calculator(text):
    n = numbers(text)
    if "split" in text or "between" in text or "ways" in text:
        if len(n) >= 2:
            return f"That's {nice(n[0] / n[1])} each."
        return "How much, and how many people?"
    pct = n[0] if len(n) >= 2 else 10
    amount = n[-1] if n else 0
    return f"A {nice(pct)} percent tip on {nice(amount)} is {nice(amount * pct / 100)}, total {nice(amount * (1 + pct / 100))}."


@task("square_root", "square root of 144", "what's the square root of 2", "cube root of 27", group="maths")
def square_root(text):
    n = numbers(text)
    if not n:
        return "Square root of what?"
    if "cube" in text:
        return f"The cube root of {nice(n[0])} is {nice(round(n[0] ** (1 / 3), 6))}."
    return f"The square root of {nice(n[0])} is {nice(round(math.sqrt(n[0]), 6))}."


@task("power_of", "2 to the power of 10", "what's 3 cubed", "7 squared", group="maths")
def power_of(text):
    n = numbers(text)
    if "squared" in text and n:
        return f"{nice(n[0])} squared is {nice(n[0] ** 2)}."
    if "cubed" in text and n:
        return f"{nice(n[0])} cubed is {nice(n[0] ** 3)}."
    return f"{nice(n[0])} to the power of {nice(n[1])} is {nice(n[0] ** n[1])}." if len(n) >= 2 else "Say it like: 2 to the power of 10."


@task("average_of", "average of 4 8 and 15", "what's the mean of 10 20 30", group="maths")
def average_of(text):
    n = numbers(text)
    return f"The average is {nice(sum(n) / len(n))}." if n else "Average of which numbers?"


@task("is_prime", "is 97 a prime number", "is 51 prime", group="maths")
def is_prime(text):
    n = numbers(text)
    if not n:
        return "Which number?"
    x = int(n[0])
    if x < 2:
        return f"No, {x} isn't prime."
    for d in range(2, int(x ** 0.5) + 1):
        if x % d == 0:
            return f"No, {x} is {d} times {x // d}."
    return f"Yes, {x} is prime."


@task("factorial", "factorial of 6", "what's 10 factorial", group="maths")
def factorial(text):
    n = numbers(text)
    if not n or n[0] > 100:
        return "Give me a number up to 100."
    return f"{int(n[0])} factorial is {math.factorial(int(n[0])):,}."


@task("roman_numerals", "what's 2024 in roman numerals", "convert 14 to roman numerals", group="maths")
def roman_numerals(text):
    n = numbers(text)
    if not n or not 0 < n[0] < 4000:
        return "Give me a number from 1 to 3999."
    x, out = int(n[0]), ""
    for v, s in [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                 (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]:
        while x >= v:
            out, x = out + s, x - v
    return f"{int(n[0])} is {' '.join(out)}."


@task("binary_number", "what's 42 in binary", "convert 255 to hex", "10 in binary", group="maths")
def binary_number(text):
    n = numbers(text)
    if not n:
        return "Which number?"
    x = int(n[0])
    if "hex" in text:
        return f"{x} in hex is {x:X}."
    return f"{x} in binary is {' '.join(format(x, 'b'))}."


@task("bmi", "what's my bmi at 70 kg and 175 cm", "calculate bmi 80 kilos 1.8 metres", group="maths")
def bmi(text):
    n = numbers(text)
    if len(n) < 2:
        return "Tell me your weight in kilos and height in centimetres."
    kg, h = n[0], n[1]
    h = h / 100 if h > 3 else h
    b = kg / h ** 2
    band = "underweight" if b < 18.5 else "a healthy weight" if b < 25 else "overweight" if b < 30 else "obese"
    return f"Your BMI is {b:.1f}, which counts as {band}."


@task("age_from_year", "how old is someone born in 1998", "if i was born in 2001 how old am i", group="maths")
def age_from_year(text):
    n = [x for x in numbers(text) if 1900 < x <= date.today().year]
    return f"{date.today().year - int(n[0])}, or {date.today().year - int(n[0]) - 1} if their birthday hasn't come yet." if n else "Which year?"


MONTHS = "january february march april may june july august september october november december".split()


def parse_day(text):
    """"25 december" / "december 25" / "christmas" -> a date (this year or next)"""
    low = text.lower()
    special = {"christmas": (12, 25), "new year": (1, 1), "halloween": (10, 31), "valentine": (2, 14)}
    for k, (mo, d) in special.items():
        if k in low:
            break
    else:
        m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + "|".join(MONTHS) + r")|(" + "|".join(MONTHS) + r")\s+(\d{1,2})", low)
        if not m:
            return None
        d, mo = (int(m.group(1)), MONTHS.index(m.group(2)) + 1) if m.group(1) else (int(m.group(4)), MONTHS.index(m.group(3)) + 1)
    today = date.today()
    day = date(today.year, mo, d)
    return day if day >= today else date(today.year + 1, mo, d)


@task("days_until", "how many days until christmas", "days until 25 march", "how long until new year",
      "how many days till my birthday on 14 june", group="maths")
def days_until(text):
    day = parse_day(text)
    if not day:
        return "Until which date?"
    n = (day - date.today()).days
    return "That's today!" if n == 0 else f"{n} days, it's a {day.strftime('%A')}."


@task("day_of_week", "what day is 25 december", "which day of the week is 1 january", group="maths")
def day_of_week(text):
    day = parse_day(text)
    return f"{day.strftime('%d %B %Y')} is a {day.strftime('%A')}." if day else "Which date?"


@task("week_number", "what week number is it", "which week of the year are we in", group="maths")
def week_number(text):
    return f"It's week {date.today().isocalendar()[1]}."


@task("leap_year", "is 2028 a leap year", "is this a leap year", group="maths")
def leap_year(text):
    n = numbers(text)
    y = int(n[0]) if n else date.today().year
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    return f"{'Yes' if leap else 'No'}, {y} {'is' if leap else 'is not'} a leap year."


@task("time_in_city", "what time is it in new york", "time in tokyo", "current time in india", "what's the time in dubai",
      group="maths")
def time_in_city(text):
    from zoneinfo import ZoneInfo
    zones = {"new york": "America/New_York", "london": "Europe/London", "india": "Asia/Kolkata", "chennai": "Asia/Kolkata",
             "delhi": "Asia/Kolkata", "mumbai": "Asia/Kolkata", "tokyo": "Asia/Tokyo", "dubai": "Asia/Dubai",
             "sydney": "Australia/Sydney", "paris": "Europe/Paris", "berlin": "Europe/Berlin", "singapore": "Asia/Singapore",
             "los angeles": "America/Los_Angeles", "california": "America/Los_Angeles", "chicago": "America/Chicago",
             "toronto": "America/Toronto", "beijing": "Asia/Shanghai", "china": "Asia/Shanghai", "moscow": "Europe/Moscow",
             "hong kong": "Asia/Hong_Kong", "kuala lumpur": "Asia/Kuala_Lumpur", "sri lanka": "Asia/Colombo",
             "colombo": "Asia/Colombo", "germany": "Europe/Berlin", "japan": "Asia/Tokyo", "usa": "America/New_York",
             "america": "America/New_York", "australia": "Australia/Sydney", "uk": "Europe/London", "qatar": "Asia/Qatar",
             "saudi": "Asia/Riyadh", "canada": "America/Toronto", "brazil": "America/Sao_Paulo", "seoul": "Asia/Seoul"}
    low = text.lower()
    for place, z in zones.items():
        if place in low:
            now = datetime.now(ZoneInfo(z))
            return f"It's {now.strftime('%I:%M %p').lstrip('0')} on {now.strftime('%A')} in {place.title()}."
    return "I don't know that city's time zone yet."


@task("countdown_seconds", "how many seconds until midnight", "how long until midnight", group="maths")
def countdown_seconds(text):
    now = datetime.now()
    left = 86400 - (now.hour * 3600 + now.minute * 60 + now.second)
    return f"{left // 3600} hours and {left % 3600 // 60} minutes until midnight."
