"""Restaurant-name normalisation, aliases and fuzzy scoring."""
import re
from difflib import SequenceMatcher

MATCH = 80  # minimum score for a verified name match
FOOD_AMENITY = {"restaurant", "cafe", "fast_food", "food_court", "ice_cream", "bar", "pub", "biergarten"}
FOOD_SHOP = {"bakery", "confectionery", "ice_cream", "deli", "pastry", "coffee", "tea", "frozen_yogurt"}
HINTS = {"froyo": ["frozen yogurt", "froyo", "ice cream", "dessert"], "yogurt": ["frozen yogurt", "froyo", "ice cream", "dessert"],
         "icecream": ["ice cream", "dessert"], "pizza": ["pizza"], "burger": ["burger"], "cafe": ["cafe", "coffee"],
         "biryani": ["biryani"], "bakery": ["bakery"], "sweet": ["sweets"], "momo": ["momos"], "dosa": ["dosa"]}

def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").casefold())

def _core(c: str) -> str:
    c = re.sub(r"^(?:my|the)(?=[a-z0-9]{4})", "", c)
    return re.sub(r"(?<=[a-z0-9]{4})(?:restaurant|cafe|outlet)$", "", c)

def score(query: str, candidate: str) -> int:
    q, c = compact(query), compact(candidate)
    if not q or not c: return 0
    if q == c: return 100
    qc, cc = _core(q), _core(c)
    if qc == cc: return 95
    if len(qc) >= 4 and qc in cc: return 85  # candidate adds branch words; the reverse is NOT accepted
    return int(SequenceMatcher(None, qc, cc).ratio() * 100)

def is_food_place(tags: dict) -> bool:
    return tags.get("amenity") in FOOD_AMENITY or tags.get("shop") in FOOD_SHOP

def search_variants(name: str) -> list[str]:
    split = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    return list(dict.fromkeys([name, split, _core(compact(name))]))

def fuzzy_regex(name: str) -> str:
    """Overpass regex tolerant of spaces/apostrophes between letters (Froyo Land, FroyoLand, My Froyo Land)."""
    return "[ '.-]?".join(_core(compact(name))[:30])

def category_hint(name: str) -> list[str]:
    key = compact(name)
    return next((v for k, v in HINTS.items() if k in key), [])

def recover_case(query: str, lowered: str) -> str:
    m = re.search(re.escape(lowered or "~"), query or "", re.I)
    return m.group(0) if m else (lowered or "")


SYNONYMS = {"ice cream": ["ice cream", "gelato", "kulfi", "creamery", "frozen yogurt", "froyo"],
            "frozen yogurt": ["frozen yogurt", "froyo", "ice cream"], "biryani": ["biryani", "biriyani"],
            "sweets": ["sweets", "mithai", "confectionery"], "coffee": ["coffee", "coffee shop", "cafe"]}


def _plain(text: str) -> str:
    return re.sub(r"[\s_;,/-]+", " ", (text or "").casefold())


def term_in(term: str, text: str) -> bool:
    """Whole-word/phrase match, so 'ice' can never match inside 'juice'."""
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(_plain(term))}(?![a-z0-9])", _plain(text)))


def expand_terms(terms: list[str]) -> list[str]:
    return list(dict.fromkeys(x for t in terms for x in SYNONYMS.get(t, [t])))
