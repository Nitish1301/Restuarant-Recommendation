"""Provider orchestration: keyed providers first, OpenStreetMap as fallback. A failed provider is reported, never treated as 'no results'."""
from dataclasses import dataclass
from app.services import names, osm, providers
from app.services.http import Upstream

@dataclass
class Fetched:
    elements: list
    status: dict
    error: str | None
    stale: bool = False

def _dedupe(elements):
    seen, out = set(), []
    for e in elements:  # keyed providers come first, so they win over OSM duplicates
        key = (names.compact((e.get("tags") or {}).get("name", "")), round(float((e.get("center") or e).get("lat", 0)), 3), round(float((e.get("center") or e).get("lon", 0)), 3))
        ident = (e.get("type"), e.get("id"))
        if key in seen or ident in seen: continue
        seen.update({key, ident}); out.append(e)
    return out

def fetch(parsed: dict, lat: float, lon: float, km: float) -> Fetched:
    is_name = parsed.get("intent") == "restaurant_name_search"
    name = parsed.get("restaurant_name") or ""
    terms = parsed.get("terms") or []
    queries = names.search_variants(name)[:2] if is_name else [terms[0] if terms else "restaurant"]
    status, elements = {}, []
    osm.reset_stale()
    for label, fn in providers.configured():
        try:
            for q in queries: elements += fn(q, lat, lon, km)
            status[label] = "ok"
        except Upstream as exc:
            status[label] = f"failed: {exc}"
    if not elements:
        try:
            elements += osm.search_named(name, lat, lon, km) if is_name else osm.nearby(lat, lon, km)
            status["openstreetmap"] = "ok"
        except Upstream as exc:
            status["openstreetmap"] = f"failed: {exc}"
    ok = any(v == "ok" for v in status.values())
    return Fetched(_dedupe(elements), status, None if ok else "No restaurant data provider answered. " + "; ".join(f"{k}: {v}" for k, v in status.items()), osm.was_stale())
