import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[2]

from app.services import discovery, gemini, names, osm, photos, search
from app.services.http import Upstream
from app.services.provider_catalog import nearby_catalog

app = FastAPI(title="Tablewise Restaurant Assistant", version="1.1.0")
app.mount("/assets", StaticFiles(directory=ROOT / "web" / "assets"), name="assets")

DEFAULT_RADIUS_KM = 10.0
MAX_RESULTS = 3


@app.exception_handler(Upstream)
def upstream(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=502)


@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "environment_file_required": False,
        "gemini_configured": gemini.is_configured(),
        "gemini_model": gemini.get_model(),
        "gemini_last_status": gemini.get_last_status(),
        "default_radius_km": DEFAULT_RADIUS_KM,
        "maximum_recommendations": MAX_RESULTS,
    }


@app.get("/api/gemini-check")
def gemini_check():
    ok, model, message = gemini.test_connection()
    return {"ok": ok, "model": model, "message": message}


@app.get("/api/geocode")
def geocode(q: str = Query(min_length=2, max_length=100)):
    return osm.geocode(q.strip())


@app.get("/api/reverse-geocode")
def reverse_geocode(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
):
    return osm.reverse_geocode(lat, lon)


def _assistant_reply(query: str, rows: list[dict], budget: int | None, parsed: dict, radius: float, search_error: str | None = None) -> str:
    if not rows:
        if search_error:
            return f"I couldn't verify live restaurant data for this search. {search_error} No unrelated restaurants were substituted."
        if parsed.get("intent") == "restaurant_name_search":
            name = parsed.get("restaurant_name") or query
            return f"Sorry, I couldn't find a verified {name} listing near your location."
        if parsed.get("intent") == "food_search":
            return (f"I couldn't find restaurants with map or menu data matching your search within {radius:g} km. "
                    "Try a larger radius or a different food term; unrelated places are hidden.")
        return "I couldn't find named food places in this search radius. Try another locality or increase the radius."

    lines = [f"Here are the top {len(rows)} relevant matches within {radius:g} km:"]
    thali_query = "thali" in query.casefold()
    for index, row in enumerate(rows[:3], start=1):
        line = f"{index}. {row.get('name', 'Restaurant')} — {row.get('km', '–')} km away"
        items = row.get("menu") or []
        if thali_query:
            items = [item for item in items if "thali" in str(item.get("name", "")).casefold()]
        if budget is not None:
            priced = [item for item in items if isinstance(item.get("price"), (int, float))]
            within = [item for item in priced if item["price"] <= budget]
            if within:
                item = within[0]
                line += f"\n   Menu: {item.get('name')} — ₹{item.get('price'):g} (within your ₹{budget} budget; listing snapshot)"
            elif priced:
                item = min(priced, key=lambda item: item["price"])
                line += f"\n   Lowest saved menu price: ₹{item.get('price'):g} (above your budget)"
            else:
                line += "\n   Menu price: not verified"
        elif items:
            item = items[0]
            line += f"\n   Menu snapshot: {item.get('name')} — ₹{item.get('price'):g}"
        else:
            line += "\n   Menu: not listed in the available map data"
        line += "\n   Reviews: open the public listing to read customer reviews"
        lines.append(line)
    lines.append("Prices are shown only when a saved public listing snapshot exists; they may change.")
    return "\n\n".join(lines)


def _rank_rows(rows: list[dict], parsed: dict, query: str, sort: str) -> list[dict]:
    budget = parsed.get("budget")
    thali_preference = "thali" in query.casefold() or "rajhans" in query.casefold()
    for row in rows:
        row["preference_match"] = bool(thali_preference and row.get("featured"))

    def price_rank(row: dict) -> int:
        prices = [item.get("price") for item in row.get("menu", []) if isinstance(item.get("price"), (int, float))]
        if budget is None or not prices:
            return 1
        return 0 if any(price <= budget for price in prices) else 2

    if sort == "near":
        return sorted(rows, key=lambda row: (row.get("km", 99), price_rank(row)))
    if sort == "name":
        return sorted(rows, key=lambda row: row.get("name", "").casefold())

    return sorted(rows, key=lambda row: (
        price_rank(row),
        0 if thali_preference and row.get("featured") else 1,
        -int(row.get("score", 0)),
        row.get("km", 99),
        row.get("name", "").casefold(),
    ))


_GENERIC = {"vegetarian", "veg", "food", "restaurant", "restaurants", "shop", "shops", "best", "good", "vegan", "jain", "places"}


def _apply_ai(parsed: dict, ai: dict) -> None:
    """Merge Gemini's validated intent over the rule-based parse (rules remain the fallback)."""
    parsed["ai"] = True
    if ai["intent"] == "restaurant_name_search":
        parsed.update(intent="restaurant_name_search", restaurant_name=ai["restaurant_name"], terms=[])
    elif ai["intent"] == "food_category_search":
        cat = re.sub(r"\s+", " ", re.sub(r"\b(?:parlou?rs?|shops?|restaurants?|places?|joints?|stores?|best|good|vegetarian|veg|vegan|jain|food)\b", " ", (ai["category"] or "").lower())).strip()
        parsed.update(intent="food_search", restaurant_name=None, terms=list(dict.fromkeys(parsed["terms"] + ([cat] if cat else []))))
    else:
        parsed.update(intent="general_discovery", restaurant_name=None, terms=[])
    if ai["max_price"] and parsed.get("budget") is None:
        parsed["budget"] = int(ai["max_price"])
    if ai["radius_km"] and not parsed.get("radius"):
        parsed["radius"] = ai["radius_km"]
    parsed["veg"] = parsed["veg"] or ai["vegetarian"]


@app.get("/api/restaurants")
def restaurants(
    q: str = Query("", max_length=200),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    radius: float = Query(DEFAULT_RADIUS_KM, ge=0.5, le=50),
    veg: bool = False,
    sort: str = "match",
):
    parsed = search.parse(q.strip())
    ai = gemini.extract_intent(q) if q.strip() else None
    if ai:
        _apply_ai(parsed, ai)
    if (lat is None) != (lon is None):
        raise HTTPException(400, "Both latitude and longitude are required.")
    if veg or parsed.get("veg"):
        parsed["notes"].append("Vegetarian preference excludes places explicitly tagged non-vegetarian; places without a diet tag remain unverified.")
    if lat is None or lon is None:
        if not parsed["location"]:
            raise HTTPException(400, "Choose your location first using GPS or the location box.")
        matches = osm.geocode(parsed["location"])
        if not matches:
            raise HTTPException(400, f'Could not find "{parsed["location"]}" in India.')
        lat, lon = matches[0]["lat"], matches[0]["lon"]

    radius = min(max(parsed["radius"] or radius, 0.5), 50)
    parsed["radius"] = radius
    is_name = parsed.get("intent") == "restaurant_name_search"
    display = names.recover_case(q, parsed.get("restaurant_name") or "") if is_name else None
    if is_name:
        parsed["restaurant_name"] = display

    fetched = discovery.fetch(parsed, lat, lon, radius)
    search_error = fetched.error
    map_rows = [r for r in search.results(fetched.elements, lat, lon, parsed, veg, sort) if r["km"] <= radius]
    curated = [r for r in nearby_catalog(lat, lon, radius, search.distance) if search.matches_catalog(r, parsed)]
    curated_names = {r["name"].casefold() for r in curated}
    map_rows = [r for r in map_rows if r["name"].casefold() not in curated_names]

    if is_name:  # name relevance beats distance; only verified name matches are ever returned
        for r in curated:
            r["name_score"] = r["score"] = max(names.score(display, r["name"]), names.score(display, f'{r["name"]} {r.get("branch", "")}'))
        combined = sorted(curated + map_rows, key=lambda r: (-r["name_score"], r["km"]))[:5]
    else:
        combined = _rank_rows(curated + map_rows, parsed, q, sort)[:MAX_RESULTS]

    similar: list[dict] = []
    if is_name and not combined and not search_error:
        hint = names.category_hint(display) or (ai or {}).get("category") and [ai["category"].lower()] or []
        if hint:
            sim_parsed = {**parsed, "intent": "food_search", "terms": hint, "restaurant_name": None}
            try:
                sim = discovery.fetch(sim_parsed, lat, lon, radius)
                similar = [r for r in search.results(sim.elements, lat, lon, sim_parsed, veg, "near") if r["km"] <= radius][:3]
            except Upstream:
                similar = []
            for r in similar:
                r["similar"], r["why"] = True, f"Similar place, not {display}"

    if parsed.get("intent") == "food_search" and len(combined) < MAX_RESULTS and fetched.elements and gemini.is_configured():
        taken = {r["id"] for r in combined}  # weak tag matches: let Gemini choose among REAL nearby places only
        pool = [r for r in search.results(fetched.elements, lat, lon, {**parsed, "intent": "general_discovery", "terms": []}, veg, "near")
                if r["km"] <= radius and r["id"] not in taken]
        picks = gemini.select_matches(q, pool, MAX_RESULTS - len(combined))
        for r in pool:
            if r["id"] in picks:
                r.update(inferred=True, why="Possible match (AI-suggested from its name/tags, not verified)" + (f": {picks[r['id']]}" if picks[r["id"]] else ""))
                combined.append(r)

    photos.attach_photos(combined + similar, q)
    if combined:
        ai_reply, ai_status = gemini.generate_grounded_reply(q, combined, parsed.get("budget"), radius)
        assistant_message = ai_reply or _assistant_reply(q, combined, parsed.get("budget"), parsed, radius)
    else:
        ai_status = "not_used_no_results"
        assistant_message = _assistant_reply(q, [], parsed.get("budget"), parsed, radius, search_error)
        if similar:
            assistant_message += f" Similar nearby places are listed separately below. They are not {display}."
    if veg or parsed.get("veg"):
        assistant_message += " Places without a vegetarian tag are not confirmed vegetarian; check their menu before ordering."

    used = {r.get("source", "OpenStreetMap") for r in combined + similar}
    sources = [{"foursquare": "Foursquare", "google_places": "Google Maps", "openstreetmap": "OpenStreetMap"}[k]
               for k, v in fetched.status.items() if v == "ok"] or ["No live listing source available"]
    if fetched.stale:
        sources.append("Cached copy of earlier verified results (live provider unavailable)")
    if any(r.get("featured") for r in combined):
        sources.append("Stored public food-platform menu snapshots (not live feeds)")
    if any(r.get("photo_kind") == "provider" for r in combined):
        sources.append("Food-platform listing photos where provided")
    if any(r.get("photo_kind") == "commons" for r in combined):
        sources.append("Wikimedia Commons food photos with file-page attribution")
    if combined and not any(r.get("photo_kind") in ("provider", "commons") for r in combined):
        sources.append("Local illustrative food artwork")

    status = gemini.get_last_status()
    return {
        "results": combined, "similar": similar, "center": [lat, lon], "radius": radius, "query": q,
        "budget": parsed.get("budget"), "notes": parsed["notes"], "ai": ai_status == "used",
        "ai_provider": "Gemini" if ai_status == "used" else "Local search response", "ai_status": ai_status,
        "ai_model": status.get("model") if ai_status == "used" else None,
        "ai_error": status.get("message") if status.get("state") == "error" or ai_status == "unavailable" else None,
        "gemini_configured": gemini.is_configured(), "assistant_message": assistant_message, "sources": sources,
        "providers": fetched.status, "stale": fetched.stale, "search_mode": parsed.get("intent"),
        "search_name": parsed.get("restaurant_name"), "search_error": search_error,
        "empty_message": assistant_message if not combined else None, "display_limit": 5 if is_name else MAX_RESULTS,
        "result_count": len(combined),
        "photo_source": "Food-platform listing photos, Wikimedia Commons or local fallback artwork",
        "price_disclaimer": "Menu snapshots are not live. Map-only restaurants have unknown prices.",
    }
