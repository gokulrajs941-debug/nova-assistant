"""Fun: quick games and random stuff. (The core random_pick task does "pick between X and Y".)"""
import random
import string
from datetime import date

SAFE = True       # every task here only reads or works something out - the checker runs them all

from .base import task, numbers, after, set_clipboard

JOKES = [
    "I told my computer I needed a break. It said: no problem, I'll go to sleep.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I'd tell you a UDP joke, but you might not get it.",
    "Why was the maths book sad? It had too many problems.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "Why did the scarecrow win an award? He was outstanding in his field.",
    "I asked the Wi-Fi for a joke. It said the connection was weak.",
    "Parallel lines have so much in common. It's a shame they'll never meet.",
    "Why don't skeletons fight each other? They don't have the guts.",
    "My laptop's battery and I have one thing in common. We both give up around 4 pm.",
]
FACTS = [
    "Honey never goes off. Archaeologists found 3,000 year old honey that was still fine to eat.",
    "Octopuses have three hearts and blue blood.",
    "A day on Venus is longer than a year on Venus.",
    "Bananas are berries, but strawberries aren't.",
    "The first computer bug was a real moth stuck in a relay, in 1947.",
    "Your brain uses about 20 watts, less than most light bulbs.",
    "There are more possible chess games than atoms in the observable universe.",
    "Sharks are older than trees.",
    "The Eiffel Tower grows about 15 centimetres taller in summer, because the metal expands.",
    "Wombat poo is cube shaped.",
]
RIDDLES = [
    ("What has keys but can't open locks?", "A keyboard."),
    ("What gets wetter the more it dries?", "A towel."),
    ("What has hands but can't clap?", "A clock."),
    ("The more you take, the more you leave behind. What are they?", "Footsteps."),
    ("What can travel around the world while staying in a corner?", "A stamp."),
]
QUOTES = [
    "The best way to get started is to quit talking and begin doing. Walt Disney.",
    "It always seems impossible until it's done. Nelson Mandela.",
    "Small steps every day add up to big results.",
    "Don't watch the clock. Do what it does, keep going. Sam Levenson.",
    "Dream is not that which you see while sleeping, it is something that does not let you sleep. A P J Abdul Kalam.",
]
EIGHT_BALL = ["It is certain.", "Without a doubt.", "Yes, definitely.", "Most likely.", "Ask again later.",
              "Better not tell you now.", "Don't count on it.", "My sources say no.", "Very doubtful.", "Signs point to yes."]
last_riddle = {"answer": None}


@task("flip_coin", "flip a coin", "heads or tails", "toss a coin", group="fun")
def flip_coin(text):
    return random.choice(["Heads.", "Tails."])


@task("roll_dice", "roll a dice", "roll a die", "roll two dice", "throw the dice", group="fun")
def roll_dice(text):
    n = numbers(text)
    k = 2 if "two" in text or "2 dice" in text else int(n[0]) if n and n[0] <= 10 else 1
    rolls = [random.randint(1, 6) for _ in range(k)]
    return f"You rolled {rolls[0]}." if k == 1 else f"You rolled {', '.join(map(str, rolls))}, total {sum(rolls)}."


@task("random_number", "give me a random number", "random number between 1 and 100", "pick a number from 1 to 10",
      group="fun")
def random_number(text):
    n = numbers(text)
    lo, hi = (int(min(n[:2])), int(max(n[:2]))) if len(n) >= 2 else (1, int(n[0]) if n else 100)
    return f"{random.randint(lo, hi)}."


@task("rock_paper_scissors", "rock paper scissors", "let's play rock paper scissors", "i choose rock", group="fun")
def rock_paper_scissors(text):
    me = random.choice(["rock", "paper", "scissors"])
    you = next((w for w in ("rock", "paper", "scissors") if w in text.lower().split()[-2:]), None)
    if not you or text.lower().count("rock") and "paper" in text and "scissors" in text:
        return f"I pick {me}. Now you say yours!"
    wins = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
    result = "Draw!" if me == you else "You win!" if wins[you] == me else "I win!"
    return f"I picked {me}. {result}"


@task("magic_8_ball", "magic 8 ball", "ask the magic eight ball", "will i pass my exam", "should i do it", group="fun")
def magic_8_ball(text):
    return random.choice(EIGHT_BALL)


@task("tell_joke", "tell me a joke", "make me laugh", "say something funny", "another joke", group="fun")
def tell_joke(text):
    return random.choice(JOKES)


@task("fun_fact", "tell me a fun fact", "random fact", "teach me something interesting", group="fun")
def fun_fact(text):
    return random.choice(FACTS)


@task("riddle", "tell me a riddle", "give me a riddle", "what's the answer to the riddle", group="fun")
def riddle(text):
    if "answer" in text and last_riddle["answer"]:
        return last_riddle["answer"]
    q, a = random.choice(RIDDLES)
    last_riddle["answer"] = a
    return q + " Ask me for the answer when you give up."


@task("motivate_me", "motivate me", "quote of the day", "inspire me", "i need some motivation", group="fun")
def motivate_me(text):
    return random.choice(QUOTES)


@task("compliment", "say something nice", "compliment me", "am i doing good", group="fun")
def compliment(text):
    return random.choice(["You built a voice assistant from scratch. That's seriously impressive.",
                          "Your code's getting cleaner every week.", "You ask the right questions.",
                          "You're the reason this PC has a personality."])


@task("password_maker", "make me a password", "generate a strong password", "random password", group="fun", safe=False)
def password_maker(text):
    n = numbers(text)
    k = int(n[0]) if n and 8 <= n[0] <= 64 else 16
    pw = "".join(random.SystemRandom().choice(string.ascii_letters + string.digits + "!@#$%&*?") for _ in range(k))
    set_clipboard(pw)
    return f"Done, a {k} character password is on your clipboard. I won't say it out loud."


@task("spell_word", "how do you spell necessary", "spell the word rhythm", "spell accommodation", group="fun")
def spell_word(text):
    w = after(text, "spell the word", "spell", "how do you spell").split()
    return " ".join(w[0].upper()) + "." if w else "Which word?"


@task("count_letters", "how many letters in banana", "count the letters in nova", group="fun")
def count_letters(text):
    w = after(text, "letters in", "letters of").split()
    return f"{w[0]} has {len(w[0])} letters." if w else "Which word?"


@task("random_colour", "pick a random colour", "random color", group="fun")
def random_colour(text):
    return random.choice(["Red.", "Blue.", "Green.", "Purple.", "Orange.", "Teal.", "Gold.", "Pink.", "Cyan."])


@task("yes_or_no", "yes or no", "just say yes or no", "decide for me", group="fun")
def yes_or_no(text):
    return random.choice(["Yes.", "No."])


@task("would_you_rather", "would you rather", "ask me a would you rather", group="fun")
def would_you_rather(text):
    return random.choice(["Would you rather never use a phone again, or never use a laptop again?",
                          "Would you rather speak every language, or play every instrument?",
                          "Would you rather live without music, or without films?",
                          "Would you rather be able to fly, or be invisible?"])


@task("tongue_twister", "tongue twister", "say a tongue twister", group="fun")
def tongue_twister(text):
    return random.choice(["She sells seashells by the seashore.", "Red lorry, yellow lorry.",
                          "Peter Piper picked a peck of pickled peppers.", "Unique New York, unique New York."])


@task("happy_birthday", "sing happy birthday", "it's my birthday", group="fun")
def happy_birthday(text):
    from assistant.core.users import me_name
    return f"Happy birthday to you, happy birthday to you, happy birthday dear {me_name('friend')}, happy birthday to you!"


@task("count_down", "count down from 10", "countdown from five", group="fun")
def count_down(text):
    n = numbers(text)
    k = int(n[0]) if n and n[0] <= 20 else 10
    return ", ".join(str(i) for i in range(k, 0, -1)) + ", go!"


@task("day_fact", "what's special about today", "is today a special day", group="fun")
def day_fact(text):
    d = date.today()
    special = {(1, 1): "New Year's Day", (1, 26): "Republic Day in India", (2, 14): "Valentine's Day",
               (3, 14): "Pi Day", (8, 15): "Independence Day in India", (10, 31): "Halloween",
               (12, 25): "Christmas", (12, 31): "New Year's Eve"}
    return f"It's {special[(d.month, d.day)]}!" if (d.month, d.day) in special else \
        f"Nothing official, but it's day {d.timetuple().tm_yday} of the year. Make it a good one."
