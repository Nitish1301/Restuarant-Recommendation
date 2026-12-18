"""Query parsing, relevance filtering and distance ranking for Tablewise."""
from __future__ import annotations

import math
import re

from app.services import names

WORDS = [
    "biryani", "thali", "pizza", "dosa", "idli", "burger", "momos", "chaat",
    "paratha", "kebab", "coffee", "sweets", "bakery", "north indian",
    "south indian", "chinese", "italian", "mexican", "cafe", "street food",
    "ice cream", "frozen yogurt", "dessert", "kulfi", "gelato", "juice", "sandwich", "pasta", "noodles",
]

_STOP_PHRASES = (
    r"\b(?:parlou?rs?|joints?|stores?|eater(?:y|ies)|outlets?)\b",
    r"\brestau\w*",
    r"\b(?:please\s+)?(?:find|search\s+for|show\s+me|show|recommend|suggest|locate)\b",
    r"\b(?:near|around)\s+(?:me|my\s+location)\b",
    r"\b(?:nearby|around\s+here)\b",
    r"\b(?:restaurants?|places?|food\s+places?|food|options?|shops?|outlets?|branches?)\b",
    r"\b(?:best|good|top|open|available|for|the|and|with)\b",
    r"\b(?:veg|vegetarian|jain|vegan)\b",
    r"\b(?:under|below|less\s+than|upto|up\s+to)\s*(?:₹|rs\.?\s*|inr\s*)?\d{2,6}\b",
    r"\b(?:my\s+)?budget(?:\s+is)?\s*(?:₹|rs\.?\s*|inr\s*)?\d{2,6}\b",
    r"₹\s*\d{2,6}",
)


def _clean_name_query(text: str, location: str | None = None) -> str:
    cleaned = text.casefold()
    for pattern in _STOP_PHRASES:
        cleaned = re.sub(pattern, " ", cleaned, flags=re.IGNORECASE)
    if location:
        cleaned = re.sub(rf"\b{re.escape(location.casefold())}\b", " ", cleaned)
        cleaned = re.sub(r"\b(?:in|at|near|around)\b", " ", cleaned)
    cleaned = re.sub(r"[^\w&' -]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -")
    return cleaned


def parse(q: str) -> dict:
    text = (q or "").strip().casefold()
    budget = None
    budget_patterns = (
        r"(?:my\s+)?budget(?:\s+is)?\s*(?:₹|rs\.?\s*|inr\s*)?(\d{2,6})",
        r"(?:under|below|less\s+than|upto|up\s+to)\s*(?:₹|rs\.?\s*|inr\s*)?(\d{2,6})",
        r"₹\s*(\d{2,6})",
    )
    for pattern in budget_patterns:
        match = re.search(pattern, text)
        if match:
            budget = int(match.group(1))
            break

    terms = [
        word for word in WORDS
        if re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text)
    ]
    parsed = {
        "terms": terms,
        "veg": bool(re.search(r"\b(veg|vegetarian|jain|vegan)\b", text)),
        "location": None,
        "radius": None,
        "budget": budget,
        "ai": False,
        "notes": [],
        "intent": "food_search" if terms else "general_discovery",
        "restaurant_name": None,
    }

    if match := re.search(r"within\s*(\d+(?:\.\d+)?)\s*km", text):
        parsed["radius"] = float(match.group(1))
    if match := re.search(r"\b(?:in|near|around)\s+(?!me\b|my\s+location\b)([a-z][a-z0-9-]*(?:\s+[a-z][a-z0-9-]*){0,2})", text):
        possible_location = match.group(1).strip()
        if possible_location not in {"me", "my location"}:
            parsed["location"] = possible_location

    # If meaningful words remain after removing search filters and food terms,
    # treat the whole phrase as a business name (e.g. "Pizza Hut"), not a broad
    # pizza category. This prevents brand queries being diluted into discovery.
    name_query = _clean_name_query(text, parsed["location"])
    residual = name_query
    for term in terms:
        residual = re.sub(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", " ", residual)
    residual = re.sub(r"\s+", " ", residual).strip()
    if name_query and (not terms or residual) and name_query not in {"me", "my location"}:
        parsed["intent"] = "restaurant_name_search"
        parsed["restaurant_name"] = name_query
        parsed["terms"] = []

    if budget is not None:
        parsed["notes"].append(
            f"Budget filter: ₹{budget}. Only stored public menu snapshots have prices; map-only places have unknown prices."
        )
    return parsed


def distance(a: float, b: float, c: float, d: float) -> float:
    radians = math.radians
    haversine = (
        math.sin(radians(c - a) / 2) ** 2
        + math.cos(radians(a)) * math.cos(radians(c)) * math.sin(radians(d - b) / 2) ** 2
    )
    return round(12742 * math.asin(math.sqrt(haversine)), 2)


def _normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").casefold())


def matches_catalog(row: dict, parsed: dict) -> bool:
    """Return True only when a curated listing is relevant to this query."""
    if parsed.get("intent") == "restaurant_name_search":
        wanted = str(parsed.get("restaurant_name") or "")
        return bool(wanted) and max(names.score(wanted, str(row.get("name", ""))), names.score(wanted, f'{row.get("name", "")} {row.get("branch", "")}')) >= names.MATCH
    terms = parsed.get("terms") or []
    if not terms:
        return True
    searchable = " ".join([
        str(row.get("name", "")), str(row.get("branch", "")),
        str(row.get("cuisine", "")),
        " ".join(str(item.get("name", "")) for item in row.get("menu", [])),
    ]).casefold()
    return any(term in searchable for term in terms)


def results(elements: list[dict], lat: float, lon: float, parsed: dict, veg: bool = False, sort: str = "match") -> list[dict]:
    found = []
    require_veg = veg or parsed.get("veg", False)
    requested_name = str(parsed.get("restaurant_name") or "")
    requested_name_normalised = _normalise(requested_name)

    for element in elements:
        tags = element.get("tags", {})
        position = element.get("center", element)
        if not tags.get("name") or "lat" not in position or "lon" not in position:
            continue

        diet = str(tags.get("diet:vegetarian", "")).lower()
        if require_veg and diet in {"no", "limited"}:
            continue

        cuisine = str(tags.get("cuisine", "")).replace("_", " ").replace(";", ", ")
        name = str(tags.get("name", ""))
        searchable = " ".join(str(tags.get(key, "")) for key in (
            "name", "name:en", "brand", "operator", "cuisine", "amenity", "shop"
        )).casefold()
        name_score = 0
        if parsed.get("intent") == "restaurant_name_search":
            candidates = [tags.get(k) for k in ("name", "name:en", "brand", "operator", "official_name", "alt_name") if tags.get(k)]
            name_score = max((names.score(requested_name, str(c)) for c in candidates), default=0)
            if name_score < names.MATCH or not names.is_food_place(tags):
                continue
            hits = [requested_name]
        else:
            hits = [t for t in names.expand_terms(parsed.get("terms", [])) if names.term_in(t, searchable)]
            if parsed.get("intent") == "food_search" and not hits:
                continue

        latitude, longitude = float(position["lat"]), float(position["lon"])
        found.append({
            "id": f"{element.get('type', 'node')}/{element.get('id', name)}",
            "name": name,
            "branch": "",
            "lat": latitude,
            "lon": longitude,
            "km": distance(lat, lon, latitude, longitude),
            "cuisine": cuisine or "Cuisine not listed",
            "veg": {"only": "Pure veg", "yes": "Veg options"}.get(diet),
            "veg_status": "verified" if diet in {"yes", "only"} else "not tagged",
            "hours": tags.get("opening_hours"),
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "website": tags.get("website"),
            "address": ", ".join(tags[key] for key in ("addr:street", "addr:suburb", "addr:city") if tags.get(key)),
            "why": f"Matches {', '.join(hits)} in its name or map tags" if hits else "Nearby food place; menu details are not listed in OpenStreetMap",
            "score": name_score or (len(hits) + (2 if diet in {"yes", "only"} else 0)),
            "name_score": name_score,
            "source": element.get("_source", "OpenStreetMap"),
            "featured": False,
            "menu": [],
            "image_url": None,
            "provider": None,
            "provider_url": None,
            "menu_price_min": None,
            "price_status": "unknown",
            "location_precision": f'{element.get("_source", "OpenStreetMap")} point',
        })

    if sort == "name":
        return sorted(found, key=lambda row: row["name"].casefold())[:100]
    if sort == "near":
        return sorted(found, key=lambda row: row["km"])[:100]
    return sorted(found, key=lambda row: (-row["score"], row["km"]))[:100]
