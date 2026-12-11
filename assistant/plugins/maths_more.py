"""Smart answers, part 2: more maths, money and dates - all worked out in Python, nothing online."""
import math
import re
import statistics
from datetime import date, datetime, timedelta, timezone

from .base import task, numbers, nice, after

SAFE = True


def need(n, k, msg):
    return msg if len(n) < k else None


@task("area_circle", "area of a circle with radius 5", "circle area radius 3", group="maths")
def area_circle(text):
    n = numbers(text)
    return need(n, 1, "What's the radius?") or f"The area is {nice(round(math.pi * n[0] ** 2, 3))}."


@task("circumference", "circumference of a circle radius 4", "perimeter of a circle with radius 10", group="maths")
def circumference(text):
    n = numbers(text)
    return need(n, 1, "What's the radius?") or f"The circumference is {nice(round(2 * math.pi * n[0], 3))}."


@task("area_rectangle", "area of a rectangle 4 by 6", "room area 3.5 by 4 metres", group="maths")
def area_rectangle(text):
    n = numbers(text)
    return need(n, 2, "Give me the two sides.") or f"The area is {nice(n[0] * n[1])}."


@task("area_triangle", "area of a triangle base 6 height 4", group="maths")
def area_triangle(text):
    n = numbers(text)
    return need(n, 2, "Give me the base and height.") or f"The area is {nice(n[0] * n[1] / 2)}."


@task("volume_box", "volume of a box 2 by 3 by 4", "how many litres in a tank 50 by 30 by 40 cm", group="maths")
def volume_box(text):
    n = numbers(text)
    if len(n) < 3:
        return "Give me length, width and height."
    v = n[0] * n[1] * n[2]
    extra = f", which is {nice(v / 1000)} litres" if "cm" in text or "litre" in text else ""
    return f"The volume is {nice(v)}{extra}."


@task("volume_cylinder", "volume of a cylinder radius 2 height 5", group="maths")
def volume_cylinder(text):
    n = numbers(text)
    return need(n, 2, "Give me the radius and height.") or f"The volume is {nice(round(math.pi * n[0] ** 2 * n[1], 3))}."


@task("hypotenuse", "hypotenuse of 3 and 4", "pythagoras 5 and 12", group="maths")
def hypotenuse(text):
    n = numbers(text)
    return need(n, 2, "Give me the two short sides.") or f"The hypotenuse is {nice(round(math.hypot(n[0], n[1]), 4))}."


@task("quadratic", "solve x squared plus 5x plus 6", "solve 2x^2 - 4x - 6 = 0", "quadratic 1 -3 2", group="maths")
def quadratic(text):
    low = (text.lower().replace("x squared", "x^2").replace("x²", "x^2")
           .replace(" plus ", "+").replace(" minus ", "-").replace(" ", ""))
    m = re.search(r"([+-]?\d*\.?\d*)x\^2([+-]\d*\.?\d*)x([+-]\d+\.?\d*)", low)
    if m:
        f = lambda s, d: float(s) if s not in ("", "+", "-") else (d if s != "-" else -d)
        a, b, c = f(m.group(1), 1), f(m.group(2), 1), float(m.group(3))
    else:
        n = numbers(text)
        if len(n) < 3:
            return "Say it like: solve 2x^2 - 4x - 6 = 0, or quadratic 1 -3 2."
        a, b, c = n[:3]
    d = b * b - 4 * a * c
    if d < 0:
        return "No real answers - the curve never touches zero."
    x1, x2 = (-b + math.sqrt(d)) / (2 * a), (-b - math.sqrt(d)) / (2 * a)
    return f"x = {nice(round(x1, 4))}" + (f" or x = {nice(round(x2, 4))}." if d > 0 else ".")


@task("gcd_lcm", "hcf of 12 and 18", "lcm of 4 and 6", "greatest common divisor of 48 and 36", group="maths")
def gcd_lcm(text):
    n = [int(x) for x in numbers(text)]
    if len(n) < 2:
        return "Give me two numbers."
    if "lcm" in text.lower() or "least common" in text.lower() or "lowest common" in text.lower():
        return f"The LCM is {math.lcm(*n)}."
    return f"The HCF is {math.gcd(*n)}."


@task("log_of", "log of 1000", "natural log of 10", "log base 2 of 64", group="maths")
def log_of(text):
    n = numbers(text)
    if not n:
        return "Log of what?"
    if "base" in text and len(n) >= 2:
        return f"Log base {nice(n[0])} of {nice(n[1])} is {nice(round(math.log(n[1], n[0]), 6))}."
    if "natural" in text or " ln" in f" {text}":
        return f"ln {nice(n[0])} is {nice(round(math.log(n[0]), 6))}."
    return f"Log of {nice(n[0])} is {nice(round(math.log10(n[0]), 6))}."


@task("trig", "sin of 30 degrees", "cos 60", "tan of 45 degrees", group="maths")
def trig(text):
    n = numbers(text)
    fn = next((f for f in ("sin", "cos", "tan") if f in text.lower()), None)
    if not n or not fn:
        return "Say it like: sin of 30 degrees."
    x = n[0] if "radian" in text else math.radians(n[0])
    return f"{fn} {nice(n[0])} is {nice(round(getattr(math, fn)(x), 6))}."


@task("median_mode", "median of 3 9 4 7 1", "mode of 2 3 3 5", "standard deviation of 2 4 4 4 5 5 7 9", group="maths")
def median_mode(text):
    n = numbers(text)
    if len(n) < 2:
        return "Give me some numbers."
    low = text.lower()
    if "mode" in low:
        return f"The mode is {nice(statistics.mode(n))}."
    if "deviation" in low:
        return f"The standard deviation is {nice(round(statistics.pstdev(n), 4))}."
    if "range" in low:
        return f"The range is {nice(max(n) - min(n))}."
    return f"The median is {nice(statistics.median(n))}."


@task("fibonacci", "first 10 fibonacci numbers", "fibonacci sequence", group="maths")
def fibonacci(text):
    n = numbers(text)
    k = int(n[0]) if n and n[0] <= 30 else 10
    a, b, out = 0, 1, []
    for _ in range(k):
        out.append(a)
        a, b = b, a + b
    return ", ".join(map(str, out)) + "."


@task("times_table", "7 times table", "the 12 times table", group="maths")
def times_table(text):
    n = numbers(text)
    k = int(n[0]) if n else 2
    return ", ".join(f"{i} times {k} is {i * k}" for i in range(1, 11)) + "."


@task("binary_to_decimal", "what is 101101 in decimal", "convert hex ff to decimal", "binary 1111 to number", group="maths")
def binary_to_decimal(text):
    low = text.lower()
    m = re.search(r"\b(0x)?([0-9a-f]+)\b(?=.*decimal|.*number)", low) if "hex" in low else re.search(r"\b([01]{2,})\b", low)
    if not m:
        return "Which number?"
    if "hex" in low:
        return f"Hex {m.group(2).upper()} is {int(m.group(2), 16)}."
    return f"Binary {m.group(1)} is {int(m.group(1), 2)}."


@task("emi_calculator", "emi for a loan of 500000 at 9 percent for 5 years", "monthly payment on 200000 at 7% for 20 years",
      group="maths")
def emi_calculator(text):
    n = numbers(text)
    if len(n) < 3:
        return "Tell me the loan amount, the interest rate and the years."
    p, rate, years = n[0], n[1], n[2]
    r, k = rate / 1200, years * 12
    emi = p * r * (1 + r) ** k / ((1 + r) ** k - 1) if r else p / k
    return f"About {nice(round(emi))} a month, {nice(round(emi * k - p))} interest in total."


@task("simple_interest", "simple interest on 10000 at 5 percent for 3 years", group="maths")
def simple_interest(text):
    n = numbers(text)
    if len(n) < 3:
        return "Amount, rate and years please."
    i = n[0] * n[1] * n[2] / 100
    return f"Interest {nice(i)}, total {nice(n[0] + i)}."


@task("compound_interest", "compound interest on 10000 at 8 percent for 10 years", "how much will 5000 grow at 6% in 5 years",
      group="maths")
def compound_interest(text):
    n = numbers(text)
    if len(n) < 3:
        return "Amount, rate and years please."
    total = n[0] * (1 + n[1] / 100) ** n[2]
    return f"It grows to {nice(round(total, 2))}, that's {nice(round(total - n[0], 2))} of interest."


@task("sip_returns", "sip of 5000 a month at 12 percent for 10 years", "if i invest 2000 monthly for 15 years at 10%",
      group="maths")
def sip_returns(text):
    n = numbers(text)
    if len(n) < 3:
        return "Monthly amount, rate and years please."
    m, r, k = n[0], n[1] / 1200, n[2] * 12
    fv = m * ((1 + r) ** k - 1) / r * (1 + r)
    return f"About {nice(round(fv))} at the end, from {nice(m * k)} paid in."


@task("gst_calculator", "add 18 percent gst to 1000", "gst on 2500 at 12%", "remove gst from 1180", group="maths")
def gst_calculator(text):
    n = numbers(text)
    if not n:
        return "How much?"
    rate = next((x for x in n if x in (3, 5, 12, 18, 20, 28)), 18)
    amount = next((x for x in n if x != rate), n[0])
    if "remove" in text or "without" in text or "excluding" in text:
        base = amount / (1 + rate / 100)
        return f"Before {nice(rate)} percent tax it was {nice(round(base, 2))}, tax {nice(round(amount - base, 2))}."
    return f"{nice(amount)} plus {nice(rate)} percent is {nice(round(amount * (1 + rate / 100), 2))}."


@task("discount_price", "what's 25 percent off 1200", "price after 30% discount on 899", group="maths")
def discount_price(text):
    n = numbers(text)
    if len(n) < 2:
        return "Give me the discount and the price."
    pct, price = (n[0], n[1]) if n[0] <= 100 else (n[1], n[0])
    return f"You pay {nice(round(price * (1 - pct / 100), 2))}, saving {nice(round(price * pct / 100, 2))}."


@task("profit_margin", "profit margin if i buy at 80 and sell at 100", "markup from 50 to 75", group="maths")
def profit_margin(text):
    n = numbers(text)
    if len(n) < 2:
        return "Cost and selling price please."
    cost, sell = n[0], n[1]
    return f"Profit {nice(sell - cost)}, margin {nice(round((sell - cost) / sell * 100, 1))} percent, markup {nice(round((sell - cost) / cost * 100, 1))} percent."


@task("hourly_from_salary", "my salary is 30000 a year how much per hour", "hourly rate for 500000 a year", group="maths")
def hourly_from_salary(text):
    n = numbers(text)
    if not n:
        return "What's the salary?"
    yearly = n[0] * (12 if "month" in text else 1)
    return f"About {nice(round(yearly / (52 * 40), 2))} an hour, at 40 hours a week."


@task("fuel_cost", "fuel cost for 300 km at 15 km per litre and 100 a litre", "petrol for 200 miles at 40 mpg", group="maths")
def fuel_cost(text):
    n = numbers(text)
    if len(n) < 2:
        return "Distance and fuel economy please, and the price if you know it."
    used = n[0] / n[1]
    unit = "gallons" if "mpg" in text or "mile" in text else "litres"
    cost = f", costing {nice(round(used * n[2], 2))}" if len(n) >= 3 else ""
    return f"You'd use about {nice(round(used, 2))} {unit}{cost}."


@task("speed_distance_time", "how long to drive 120 km at 60 km/h", "speed if i go 10 km in 50 minutes",
      "how far in 2 hours at 70 mph", group="maths")
def speed_distance_time(text):
    n = numbers(text)
    if len(n) < 2:
        return "Give me two of: distance, speed, time."
    low = text.lower()
    if "how long" in low:
        h = n[0] / n[1]
        return f"About {int(h)} hours {round(h % 1 * 60)} minutes."
    if "how far" in low:
        hours = n[0] if "hour" in low else n[0] / 60
        return f"About {nice(round(hours * n[1], 1))}."
    hours = n[1] / 60 if "minute" in low else n[1]
    return f"That's {nice(round(n[0] / hours, 1))} per hour."


@task("running_pace", "pace for 5 km in 25 minutes", "what pace is a 10k in 55 minutes", group="maths")
def running_pace(text):
    n = numbers(text)
    if len(n) < 2:
        return "Distance and time please."
    km, mins = n[0], n[1]
    p = mins / km
    return f"{int(p)} minutes {round(p % 1 * 60)} seconds per kilometre."


@task("calories_burned", "calories burned walking 30 minutes", "calories for running 20 minutes", "how many calories cycling for an hour",
      group="maths")
def calories_burned(text):
    n = numbers(text)
    mins = n[0] * (60 if "hour" in text else 1) if n else 30
    mets = {"run": 9.8, "jog": 7, "cycl": 7.5, "swim": 6, "walk": 3.5, "yoga": 2.5, "skip": 12, "dance": 5}
    met = next((v for k, v in mets.items() if k in text.lower()), 4)
    return f"Roughly {round(met * 70 * mins / 60)} calories for someone around 70 kilos."


@task("water_intake", "how much water should i drink", "daily water for 70 kg", group="maths")
def water_intake(text):
    n = numbers(text)
    kg = n[0] if n else 70
    return f"About {nice(round(kg * 0.033, 1))} litres a day, more if it's hot or you exercise."


@task("days_between", "days between 1 january and 15 march", "how many days from 5 june to 20 august", group="maths")
def days_between(text):
    from .maths import MONTHS
    found = re.findall(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + "|".join(MONTHS) + ")", text.lower())
    if len(found) < 2:
        return "Give me two dates, like 1 january and 15 march."
    y = date.today().year
    a, b = [date(y, MONTHS.index(m) + 1, int(d)) for d, m in found[:2]]
    return f"{abs((b - a).days)} days."


@task("date_after", "what's the date in 90 days", "date 2 weeks from today", "what date was 100 days ago", group="maths")
def date_after(text):
    n = numbers(text)
    if not n:
        return "How many days?"
    days = n[0] * (7 if "week" in text else 30 if "month" in text else 1)
    d = date.today() + timedelta(days=-days if "ago" in text or "before" in text else days)
    return f"{d.strftime('%A %d %B %Y')}."


@task("day_of_year", "what day of the year is it", "how many days are left this year", group="maths")
def day_of_year(text):
    d = date.today()
    left = (date(d.year, 12, 31) - d).days
    return f"Day {d.timetuple().tm_yday}, with {left} days left this year."


@task("unix_time", "unix timestamp", "what's the epoch time", "convert 1700000000 to a date", group="maths")
def unix_time(text):
    n = [x for x in numbers(text) if x > 100000000]
    if n:
        return f"{datetime.fromtimestamp(n[0]).strftime('%d %B %Y, %H:%M')}."
    return f"{int(datetime.now(timezone.utc).timestamp())}."


@task("working_days", "working days until 31 december", "how many weekdays left this month", group="maths")
def working_days(text):
    from .maths import parse_day
    today = date.today()
    end = parse_day(text) if parse_day(text) else (date(today.year + (today.month == 12), today.month % 12 + 1, 1) - timedelta(days=1))
    n = sum(1 for i in range((end - today).days + 1) if (today + timedelta(days=i)).weekday() < 5)
    return f"{n} working days, not counting holidays."


@task("next_weekday", "when is next friday", "date of next monday", group="maths")
def next_weekday(text):
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    w = next((i for i, d in enumerate(days) if d in text.lower()), None)
    if w is None:
        return "Which day?"
    t = date.today()
    d = t + timedelta(days=(w - t.weekday()) % 7 or 7)
    return f"Next {days[w].title()} is {d.strftime('%d %B')}."


@task("age_exact", "how old am i if i was born on 5 march 2001", "age from birthday 12 august 1999", group="maths")
def age_exact(text):
    from .maths import MONTHS
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + "|".join(MONTHS) + r")\s+(\d{4})", text.lower())
    if not m:
        return "Tell me the birthday like 5 march 2001."
    born = date(int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1)))
    t = date.today()
    years = t.year - born.year - ((t.month, t.day) < (born.month, born.day))
    nxt = born.replace(year=t.year) if (t.month, t.day) <= (born.month, born.day) else born.replace(year=t.year + 1)
    return f"{years} years old, next birthday in {(nxt - t).days} days."


@task("dog_years", "how old is a 5 year old dog in human years", "my cat is 3 how old in human years", group="maths")
def dog_years(text):
    n = numbers(text)
    if not n:
        return "How old is it?"
    a = n[0]
    human = 15 if a <= 1 else 24 if a <= 2 else 24 + (a - 2) * (4 if "cat" in text else 5)
    return f"About {nice(human)} in human years."


@task("light_travel", "how long does light take from the sun", "light from the moon to earth", group="maths")
def light_travel(text):
    dist = {"moon": 384400, "sun": 149.6e6, "mars": 225e6, "jupiter": 778e6}
    k = next((d for d in dist if d in text.lower()), "sun")
    s = dist[k] / 299792
    return f"About {nice(round(s, 1))} seconds" + (f", that's {nice(round(s / 60, 1))} minutes." if s > 60 else ".")


@task("random_dice_odds", "odds of rolling a six", "chance of getting heads twice", group="maths")
def random_dice_odds(text):
    low = text.lower()
    if "head" in low or "tail" in low:
        k = 2 if "twice" in low else 3 if "three" in low else 1
        return f"1 in {2 ** k}, or {nice(100 / 2 ** k)} percent."
    return "1 in 6, about 16.7 percent."
