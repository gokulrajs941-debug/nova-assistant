"""Web: search a particular site. "search amazon for headphones", "look up pandas on stack overflow".
(Plain google search and youtube stay in the core tasks.)"""
import re
import webbrowser
from urllib.parse import quote_plus

from .base import add

# site -> (search url, other names)
SITES = {
    "amazon": ("https://www.amazon.co.uk/s?k={}", ["amazon"]),
    "flipkart": ("https://www.flipkart.com/search?q={}", ["flipkart"]),
    "ebay": ("https://www.ebay.co.uk/sch/i.html?_nkw={}", ["ebay"]),
    "wikipedia": ("https://en.wikipedia.org/w/index.php?search={}", ["wikipedia", "wiki"]),
    "reddit": ("https://www.reddit.com/search/?q={}", ["reddit"]),
    "github": ("https://github.com/search?q={}", ["github"]),
    "stack overflow": ("https://stackoverflow.com/search?q={}", ["stack overflow", "stackoverflow"]),
    "google images": ("https://www.google.com/search?tbm=isch&q={}", ["google images", "images of", "pictures of"]),
    "google scholar": ("https://scholar.google.com/scholar?q={}", ["google scholar", "research papers on"]),
    "google news": ("https://news.google.com/search?q={}", ["google news", "news about"]),
    "google maps": ("https://www.google.com/maps/search/{}", ["google maps", "on the map", "near me"]),
    "imdb": ("https://www.imdb.com/find/?q={}", ["imdb", "the movie"]),
    "spotify": ("https://open.spotify.com/search/{}", ["spotify"]),
    "linkedin jobs": ("https://www.linkedin.com/jobs/search/?keywords={}", ["linkedin jobs", "jobs for"]),
    "indeed": ("https://uk.indeed.com/jobs?q={}", ["indeed"]),
    "pinterest": ("https://www.pinterest.com/search/pins/?q={}", ["pinterest"]),
    "twitter": ("https://x.com/search?q={}", ["twitter", "x"]),
    "hugging face": ("https://huggingface.co/models?search={}", ["hugging face", "huggingface"]),
    "kaggle": ("https://www.kaggle.com/search?q={}", ["kaggle"]),
    "arxiv": ("https://arxiv.org/a/search?query={}", ["arxiv"]),
    "pypi": ("https://pypi.org/search/?q={}", ["pypi", "pip package"]),
    "npm": ("https://www.npmjs.com/search?q={}", ["npm"]),
    "mdn": ("https://developer.mozilla.org/en-US/search?q={}", ["mdn", "mozilla docs"]),
    "python docs": ("https://docs.python.org/3/search.html?q={}", ["python docs", "python documentation"]),
    "youtube music": ("https://music.youtube.com/search?q={}", ["youtube music"]),
    "netflix": ("https://www.netflix.com/search?q={}", ["netflix"]),
    "bing": ("https://www.bing.com/search?q={}", ["bing"]),
    "duckduckgo": ("https://duckduckgo.com/?q={}", ["duckduckgo", "privately"]),
    "geeksforgeeks": ("https://www.geeksforgeeks.org/search/?gq={}", ["geeksforgeeks", "geeks for geeks"]),
    "w3schools": ("https://www.w3schools.com/search/search.php?q={}", ["w3schools"]),
    "leetcode": ("https://leetcode.com/problemset/?search={}", ["leetcode"]),
    "dictionary": ("https://www.merriam-webster.com/dictionary/{}", ["the dictionary", "merriam webster"]),
    "thesaurus": ("https://www.thesaurus.com/browse/{}", ["thesaurus", "synonyms for"]),
    "zomato": ("https://www.zomato.com/search?q={}", ["zomato"]),
    "swiggy": ("https://www.swiggy.com/search?query={}", ["swiggy"]),
    "booking": ("https://www.booking.com/searchresults.html?ss={}", ["booking.com", "hotels in"]),
    "airbnb": ("https://www.airbnb.co.uk/s/{}/homes", ["airbnb"]),
    "tripadvisor": ("https://www.tripadvisor.co.uk/Search?q={}", ["tripadvisor", "things to do in"]),
}


def query(text, names):
    low = text.lower()
    for n in names:
        low = re.sub(rf"\b(on|in|at|from)\s+{re.escape(n)}\b|\b{re.escape(n)}\b", " ", low)
    low = re.sub(r"\b(search|look up|find|look for|for|show me|nova|please|me)\b", " ", low)
    return re.sub(r"\s+", " ", low).strip(" .?!")


def make(site, url, names):
    def go(text):
        q = query(text, names)
        if not q:
            return f"What should I search {site} for?"
        webbrowser.open(url.format(quote_plus(q)))
        return f"Searching {site} for {q}."
    return go


EXAMPLE = {"amazon": "headphones", "github": "voice assistant", "stack overflow": "python list error",
           "google images": "red pandas", "google maps": "coffee shops", "imdb": "inception", "kaggle": "titanic"}

for site, (url, names) in SITES.items():
    thing = EXAMPLE.get(site, "python")
    says = [f"search {site} for {thing}", f"look up {thing} on {site}", f"find {thing} on {site}", f"{site} search {thing}"]
    says += [f"search {names[0]} for something"] if names[0] != site else []
    add("search_" + site.replace(" ", "_").replace(".", ""), make(site, url, names), says, "web search", does=("search", url))
