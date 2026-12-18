"""OpenStreetMap search helpers with caching and polite Nominatim rate limiting.

Restaurant discovery tries several public Overpass instances first. If all of
those are unavailable, it makes a small, bounded Nominatim search so the UI can
still return nearby named places instead of failing immediately.
"""
from __future__ import annotations

import math
import os
import re
import threading
import time
from typing import Any, Callable

import httpx
from pathlib import Path
from dotenv import load_dotenv

from app.services import names
from app.services.http import Upstream, request_json

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
USER_AGENT = os.getenv("NOMINATIM_USER_AGENT", "TablewiseCollegeProject/0.6 (set NOMINATIM_USER_AGENT in .env)")
HEADERS = {"User-Agent": USER_AGENT}

OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)

_CACHE: dict[tuple[Any, ...], tuple[float, Any]] = {}
_CACHE_LOCK = threading.Lock()
_NOMINATIM_LOCK = threading.Lock()
_LAST_NOMINATIM_REQUEST = 0.0

CACHE_MAX_ITEMS = 500
NOMINATIM_MIN_INTERVAL = 1.1
OVERPASS_TIMEOUT = httpx.Timeout(connect=6.0, read=22.0, write=10.0, pool=5.0)


_LOCAL = threading.local()


def reset_stale() -> None:
    _LOCAL.stale = False


def was_stale() -> bool:
    return getattr(_LOCAL, "stale", False)


def _cached(key: tuple[Any, ...], ttl_seconds: int, make: Callable[[], Any]) -> Any:
    """Return a cached value or fetch and cache it for the requested TTL."""
    now = time.time()
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if hit and now - hit[0] < ttl_seconds:
            return hit[1]

    try:
        value = make()
    except Upstream:
        with _CACHE_LOCK:
            old = _CACHE.get(key)
        if old and time.time() - old[0] < 24 * 3600:  # live providers down: serve last verified copy and say so
            _LOCAL.stale = True
            return old[1]
        raise

    with _CACHE_LOCK:
        if len(_CACHE) >= CACHE_MAX_ITEMS:
            _CACHE.clear()
        _CACHE[key] = (time.time(), value)
    return value


def _wait_for_nominatim() -> None:
    """Respect Nominatim's shared one-request-per-second limit."""
    global _LAST_NOMINATIM_REQUEST

    with _NOMINATIM_LOCK:
        delay = NOMINATIM_MIN_INTERVAL - (time.monotonic() - _LAST_NOMINATIM_REQUEST)
        if delay > 0:
            time.sleep(delay)
        _LAST_NOMINATIM_REQUEST = time.monotonic()


def _nominatim(params: dict[str, Any]) -> list[dict[str, Any]]:
    """Call Nominatim search while respecting its request policy."""
    _wait_for_nominatim()

    payload = request_json("GET", "https://nominatim.openstreetmap.org/search", provider="nominatim", retries=1, timeout=15,
                           headers=HEADERS, params={"format": "jsonv2", "countrycodes": "in", **params})
    if not isinstance(payload, list):
        raise ValueError("Unexpected Nominatim response format")
    return payload


def geocode(query: str) -> list[dict[str, Any]]:
    """Find up to five matching places in India."""
    query = query.strip()
    if not query:
        return []

    def make() -> list[dict[str, Any]]:
        try:
            places = _nominatim({"q": query, "limit": 5})
            return [
                {
                    "label": ", ".join(item["display_name"].split(", ")[:3]),
                    "lat": float(item["lat"]),
                    "lon": float(item["lon"]),
                }
                for item in places
                if item.get("display_name") and item.get("lat") and item.get("lon")
            ]
        except (Upstream, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise Upstream(
                "Location search is unavailable right now. Please try again shortly."
            ) from exc

    return _cached(("geocode", query.casefold()), 24 * 60 * 60, make)


def reverse_geocode(lat: float, lon: float) -> dict[str, str]:
    """Turn GPS coordinates into a short, human-readable location label."""
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Latitude or longitude is outside its valid range")

    def make() -> dict[str, str]:
        try:
            _wait_for_nominatim()
            response = httpx.get(
                "https://nominatim.openstreetmap.org/reverse",
                headers=HEADERS,
                timeout=15,
                params={
                    "format": "jsonv2",
                    "lat": lat,
                    "lon": lon,
                    "zoom": 18,
                    "addressdetails": 1,
                },
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not payload.get("display_name"):
                raise ValueError("Nominatim did not return an address for these coordinates")

            address = payload.get("address") or {}
            locality = next((address.get(key) for key in (
                "neighbourhood", "suburb", "quarter", "residential", "village",
                "town", "city_district", "city",
            ) if address.get(key)), None)
            city = next((address.get(key) for key in (
                "city", "town", "municipality", "county", "state_district",
            ) if address.get(key)), None)
            state = address.get("state")
            road = address.get("road")

            parts: list[str] = []
            for part in (road, locality, city, state):
                if part and part not in parts:
                    parts.append(str(part))
            if not parts:
                parts = [part.strip() for part in payload["display_name"].split(",")[:4] if part.strip()]

            return {"label": ", ".join(parts[:4]) or "Current location"}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise Upstream(
                "Could not convert your GPS coordinates into an address. Your map location is still set."
            ) from exc

    return _cached(("reverse_geocode", round(lat, 5), round(lon, 5)), 7 * 24 * 60 * 60, make)


def _nominatim_backup(lat: float, lon: float, radius_km: float) -> list[dict[str, Any]]:
    """Return a limited nearby POI set when every Overpass mirror is down.

    Nominatim is a geocoder, not a full POI database, so this deliberately
    requests a small set of named restaurants/cafes and is only a fallback.
    """
    north_south_delta = radius_km / 111.0
    cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
    east_west_delta = north_south_delta / cos_lat
    viewbox = (
        f"{lon - east_west_delta:.5f},{lat + north_south_delta:.5f},"
        f"{lon + east_west_delta:.5f},{lat - north_south_delta:.5f}"
    )

    found: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()

    for kind in ("restaurant", "cafe"):
        # Nominatim requires the bracketed special phrase for amenity-only search.
        places = _nominatim(
            {
                "q": f"[{kind}]",
                "limit": 40,
                "bounded": 1,
                "extratags": 1,
                "viewbox": viewbox,
            }
        )
        for item in places:
            name = item.get("name")
            osm_type = item.get("osm_type")
            osm_id = item.get("osm_id")
            if not name or not osm_type or osm_id is None:
                continue
            try:
                item_id = int(osm_id)
                item_lat = float(item["lat"])
                item_lon = float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue

            identity = (str(osm_type), item_id)
            if identity in seen:
                continue
            seen.add(identity)

            tags = dict(item.get("extratags") or {})
            tags.update({"name": name, "amenity": item.get("type") or kind})
            found.append(
                {
                    "type": str(osm_type),
                    "id": item_id,
                    "lat": item_lat,
                    "lon": item_lon,
                    "tags": tags,
                }
            )

    return found



def _viewbox(lat: float, lon: float, km: float) -> str:
    dy = km / 111.0
    dx = dy / max(abs(math.cos(math.radians(lat))), 0.01)
    return f"{lon - dx:.5f},{lat + dy:.5f},{lon + dx:.5f},{lat - dy:.5f}"


def _haversine_km(a: float, b: float, c: float, d: float) -> float:
    return 12742 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2
           + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2))


def _overpass(query: str) -> list[dict[str, Any]]:
    for url in OVERPASS_MIRRORS:
        host = url.split("/")[2]
        try:
            data = request_json("POST", url, provider=f"overpass:{host}", retries=1, timeout=OVERPASS_TIMEOUT,
                                data={"data": query}, headers=HEADERS)
            elements = data.get("elements") if isinstance(data, dict) else None
            if isinstance(elements, list):
                return elements
        except Upstream as exc:
            print(f"[Overpass failed] {exc}")
    raise Upstream("OpenStreetMap Overpass servers are unavailable")


def _nominatim_named_backup(name: str, lat: float, lon: float, km: float) -> list[dict[str, Any]]:
    """Name-only Nominatim lookup (bounded to the radius); never returns generic POIs."""
    out, seen = [], set()
    for variant in names.search_variants(name)[:3]:
        for item in _nominatim({"q": variant, "limit": 20, "bounded": 1, "viewbox": _viewbox(lat, lon, km),
                                "extratags": 1, "namedetails": 1, "addressdetails": 1}):
            try:
                key = (str(item["osm_type"]), int(item["osm_id"]))
                ilat, ilon = float(item["lat"]), float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            title = item.get("name") or str(item.get("display_name", "")).split(",")[0]
            if key in seen or names.score(name, title) < names.MATCH or _haversine_km(lat, lon, ilat, ilon) > km:
                continue
            seen.add(key)
            tags = dict(item.get("extratags") or {})
            tags.update({"name": title, "amenity": item.get("type") if item.get("type") in names.FOOD_AMENITY else "restaurant"})
            tags.update({k: v for k, v in (item.get("address") or {}).items() if k.startswith("addr:")})
            out.append({"type": key[0], "id": key[1], "lat": ilat, "lon": ilon, "tags": tags})
    return out


def search_named(name: str, lat: float, lon: float, km: float) -> list[dict[str, Any]]:
    """Find one named restaurant/brand (fuzzy spelling) within the radius. Raises Upstream if providers fail."""
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not name or len(name) > 100:
        return []
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or not (0 < km <= 50):
        raise ValueError("Invalid location or search radius")

    def make() -> list[dict[str, Any]]:
        rx, around = names.fuzzy_regex(name), f"(around:{int(km * 1000)},{lat},{lon})"
        query = f'[out:json][timeout:18];(nwr["name"~"{rx}",i]{around};nwr["brand"~"{rx}",i]{around};);out center 50;'
        try:
            elements = _overpass(query)
            if elements:
                return elements
            overpass_ok = True
        except Upstream:
            overpass_ok = False
        try:
            return _nominatim_named_backup(name, lat, lon, km)
        except (Upstream, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            if overpass_ok:
                return []  # Overpass genuinely answered "none"
            raise Upstream("Live name search is temporarily unavailable.") from exc

    return _cached(("named2", names.compact(name), round(lat, 3), round(lon, 3), float(km)), 15 * 60, make)


def nearby(lat: float, lon: float, km: float) -> list[dict[str, Any]]:
    """Named food places near a coordinate (restaurants, cafes, fast food, ice-cream shops)."""
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or not (0 < km <= 50):
        raise ValueError("Invalid location or search radius")

    def make() -> list[dict[str, Any]]:
        query = ('[out:json][timeout:25];nwr["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream)$"]["name"]'
                 f"(around:{int(km * 1000)},{lat},{lon});out center 300;")
        try:
            return _overpass(query)
        except Upstream:
            try:
                return _nominatim_backup(lat, lon, km)
            except (Upstream, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                raise Upstream("OpenStreetMap is temporarily unavailable. Please retry in a minute.") from exc

    return _cached(("nearby2", round(lat, 3), round(lon, 3), float(km)), 15 * 60, make)
