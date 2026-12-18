"""Optional keyed place providers. Each is used ONLY when its key is configured; OpenStreetMap is the free fallback.

Foursquare Places API (current): https://places-api.foursquare.com/places/search, Bearer service key,
  X-Places-Api-Version header. Free sandbox/credits, then pay-as-you-go. We request core fields only.
Google Places API (New): POST https://places.googleapis.com/v1/places:searchText. Billing account required and
  every request is billable, so it needs ENABLE_GOOGLE_PLACES=true plus a daily request cap. Only Pro-tier fields are requested.
"""
import os, time, threading
from app.services.http import request_json

FSQ_URL = "https://places-api.foursquare.com/places/search"
FSQ_VERSION = "2025-06-17"
GOOGLE_URL = "https://places.googleapis.com/v1/places:searchText"
FOODISH = ("restaurant", "cafe", "café", "coffee", "pizz", "gelat", "creamery", "donut", "chinese", "indian", "fast food", "bakery", "dessert", "yogurt", "ice cream", "food", "diner", "snack",
           "sweet", "burger", "sandwich", "tea", "dhaba", "eatery", "biryani", "thali", "chaat", "juice", "bistro", "kebab", "bar")
_g = {"day": "", "count": 0}
_g_lock = threading.Lock()

def _foodish(labels) -> bool:
    return any(w in str(x).lower().replace("_", " ") for x in labels for w in FOODISH)

def foursquare(query, lat, lon, km):
    data = request_json("GET", FSQ_URL, provider="foursquare", timeout=10, params={
        "query": query, "ll": f"{lat},{lon}", "radius": min(int(km * 1000), 100000), "limit": 50,
        "fields": "fsq_place_id,name,latitude,longitude,location,categories,distance"},
        headers={"Authorization": f"Bearer {os.environ['FOURSQUARE_API_KEY']}", "X-Places-Api-Version": FSQ_VERSION, "Accept": "application/json"})
    out = []
    for p in data.get("results") or []:
        cats = [c.get("name") for c in p.get("categories") or [] if c.get("name")]
        la, lo = p.get("latitude"), p.get("longitude")
        if not p.get("name") or la is None or lo is None or not p.get("fsq_place_id") or not _foodish(cats): continue
        out.append({"type": "foursquare", "id": p["fsq_place_id"], "lat": float(la), "lon": float(lo), "_source": "Foursquare",
                    "tags": {"name": p["name"], "amenity": "restaurant", "cuisine": ", ".join(cats).lower(),
                             "addr:street": (p.get("location") or {}).get("formatted_address", "")}})
    return out

def google_enabled() -> bool:
    return bool(os.getenv("GOOGLE_PLACES_API_KEY")) and os.getenv("ENABLE_GOOGLE_PLACES", "").lower() == "true"

def google(query, lat, lon, km):
    limit = int(os.getenv("GOOGLE_PLACES_DAILY_LIMIT", "50"))
    with _g_lock:  # never silently spend: hard daily cap on billable requests
        today = time.strftime("%Y-%m-%d")
        if _g["day"] != today: _g.update(day=today, count=0)
        if _g["count"] >= limit: raise_cap(limit)
        _g["count"] += 1
    data = request_json("POST", GOOGLE_URL, provider="google_places", timeout=10,
        json={"textQuery": query, "regionCode": "IN", "maxResultCount": 20,
              "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": min(km * 1000.0, 50000.0)}}},
        headers={"X-Goog-Api-Key": os.environ["GOOGLE_PLACES_API_KEY"],
                 "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.formattedAddress,places.types"})
    out = []
    for p in data.get("places") or []:
        loc, name = p.get("location") or {}, (p.get("displayName") or {}).get("text")
        types = p.get("types") or []
        if not name or "latitude" not in loc or not p.get("id") or not _foodish(types): continue
        out.append({"type": "google", "id": p["id"], "lat": loc["latitude"], "lon": loc["longitude"], "_source": "Google Maps",
                    "tags": {"name": name, "amenity": "restaurant", "cuisine": ", ".join(t for t in types if t not in ("point_of_interest", "establishment")),
                             "addr:street": p.get("formattedAddress", "")}})
    return out

def raise_cap(limit):
    from app.services.http import Upstream
    raise Upstream(f"Google Places daily safety cap of {limit} requests reached (no further billable calls made)")

def configured():
    out = []
    if os.getenv("FOURSQUARE_API_KEY"): out.append(("foursquare", foursquare))
    if google_enabled(): out.append(("google_places", google))
    return out
