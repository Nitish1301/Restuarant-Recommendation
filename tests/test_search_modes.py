import httpx, pytest
from fastapi.testclient import TestClient
from app.api.server import app
from app.services import discovery, gemini, names, osm, photos, providers
from app.services import http as H


def node(i, name, amenity="restaurant", lat=23.2500, lon=77.4100, **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": {"name": name, "amenity": amenity, **tags}}


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    H.reset()
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    monkeypatch.setattr(gemini, "extract_intent", lambda q: None)
    monkeypatch.setattr(gemini, "generate_grounded_reply", lambda *a: (None, "not_configured"))
    for k in ("FOURSQUARE_API_KEY", "GOOGLE_PLACES_API_KEY", "ENABLE_GOOGLE_PLACES"):
        monkeypatch.delenv(k, raising=False)


def get(q, **kw):
    return TestClient(app).get("/api/restaurants", params={"q": q, "lat": 23.25, "lon": 77.41, "radius": 5, **kw}).json()


def test_name_scoring_variants_and_rejections():
    for cand in ("MyFroyoLand", "My Froyo Land", "Froyoland", "FroyoLand - Arera Colony"):
        assert names.score("MyFroyoLand", cand) >= names.MATCH, cand
    assert names.score("Domino's", "Domino's Pizza") >= names.MATCH
    assert names.score("Pizza Hut", "Pizza Hut Arera") >= names.MATCH
    for cand in ("Rajhans Thali", "Sheesham Bakers", "Froyo", "Pizza"):
        assert names.score("MyFroyoLand" if "Froyo" in cand or "Raj" in cand or "Sheesham" in cand else "Pizza Hut", cand) < names.MATCH, cand


def test_exact_name_never_returns_unrelated_places(monkeypatch):
    unrelated = [node(1, "Rajhans Thali"), node(2, "Sheesham Bakers", "cafe")]
    monkeypatch.setattr(osm, "search_named", lambda *a: unrelated)
    data = get("Find MyFroyoLand near me")
    assert data["results"] == [] and data["similar"] == []
    assert data["assistant_message"] == "Sorry, I couldn't find a verified MyFroyoLand listing near your location."


def test_spelling_variants_found_and_ranked_before_distance(monkeypatch):
    els = [node(1, "My Froyo Land", "ice_cream", lat=23.28), node(2, "FroyoLand", "ice_cream", lat=23.2501), node(3, "Rajhans Thali")]
    monkeypatch.setattr(osm, "search_named", lambda *a: els)
    names_found = [r["name"] for r in get("Find MyFroyoLand near me")["results"]]
    assert names_found == ["My Froyo Land", "FroyoLand"] and "Rajhans Thali" not in names_found  # exact-ish name outranks closer partial


def test_similar_places_are_separate_and_labelled(monkeypatch):
    monkeypatch.setattr(osm, "search_named", lambda *a: [])
    monkeypatch.setattr(osm, "nearby", lambda *a: [node(5, "Cold Stone Frozen Yogurt", "ice_cream"), node(6, "Rajhans Thali")])
    data = get("Find MyFroyoLand near me")
    assert data["results"] == [] and [r["name"] for r in data["similar"]] == ["Cold Stone Frozen Yogurt"]
    assert data["similar"][0]["why"] == "Similar place, not MyFroyoLand"


def test_provider_failure_is_reported_not_treated_as_empty(monkeypatch):
    def down(*a): raise H.Upstream("Overpass down")
    monkeypatch.setattr(osm, "search_named", down)
    data = get("Pizza Hut near me")
    assert data["results"] == [] and data["search_error"] and data["providers"]["openstreetmap"].startswith("failed")
    assert "couldn't verify live restaurant data" in data["assistant_message"]


def test_category_search_requires_relevance_and_respects_radius(monkeypatch):
    els = [node(1, "Spice Hub", cuisine="pizza", lat=23.2501), node(2, "Pizza Palace", lat=23.5), node(3, "Dosa Corner", cuisine="dosa")]
    monkeypatch.setattr(osm, "nearby", lambda *a: els)
    assert [r["name"] for r in get("pizza near me")["results"]] == ["Spice Hub"]


def test_general_discovery_lists_nearby(monkeypatch):
    monkeypatch.setattr("app.api.server.nearby_catalog", lambda *a: [])
    monkeypatch.setattr(osm, "nearby", lambda *a: [node(1, "A", lat=23.26), node(2, "B", lat=23.2501)])
    data = get("restaurants near me")
    assert data["search_mode"] == "general_discovery" and [r["name"] for r in data["results"]] == ["B", "A"]


def test_http_retries_validates_content_and_cools_down(monkeypatch):
    calls = []
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    def fake(method, url, **kw):
        calls.append(url)
        return httpx.Response(200, text="<html>runtime error</html>", headers={"content-type": "application/xhtml+xml"}, request=httpx.Request(method, url))
    monkeypatch.setattr(H.httpx, "request", fake)
    for _ in range(3):
        with pytest.raises(H.Upstream): H.request_json("POST", "https://x.test", provider="t", retries=1)
    n = len(calls)
    with pytest.raises(H.Upstream, match="cooling down"): H.request_json("POST", "https://x.test", provider="t")
    assert len(calls) == n and n == 6


def test_keyed_providers_off_without_keys_and_google_needs_explicit_enable(monkeypatch):
    assert providers.configured() == []
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "k")
    assert providers.configured() == []  # key alone never enables billable calls
    monkeypatch.setenv("ENABLE_GOOGLE_PLACES", "true")
    assert [n for n, _ in providers.configured()] == ["google_places"]


def test_foursquare_adapter_and_dedupe(monkeypatch):
    monkeypatch.setenv("FOURSQUARE_API_KEY", "k")
    seen = {}
    def fake(method, url, **kw):
        seen.update(url=url, headers=kw["headers"])
        return {"results": [{"fsq_place_id": "a1", "name": "Domino's Pizza", "latitude": 23.2501, "longitude": 77.4101,
                             "location": {"formatted_address": "Arera Colony, Bhopal"}, "categories": [{"name": "Pizzeria"}]},
                            {"fsq_place_id": "a2", "name": "City ATM", "latitude": 23.25, "longitude": 77.41, "categories": [{"name": "Bank"}]}]}
    monkeypatch.setattr(providers, "request_json", fake)
    monkeypatch.setattr(osm, "search_named", lambda *a: (_ for _ in ()).throw(AssertionError("OSM is only a fallback")))
    data = get("Domino's near me")
    assert seen["url"].startswith("https://places-api.foursquare.com/") and seen["headers"]["X-Places-Api-Version"] == "2025-06-17"
    assert [r["name"] for r in data["results"]] == ["Domino's Pizza"] and data["results"][0]["source"] == "Foursquare"
    assert data["providers"] == {"foursquare": "ok"} and "Foursquare" in data["sources"]
    dup = discovery._dedupe([node(1, "Domino's Pizza"), {**node(2, "Dominos Pizza"), "lat": 23.25005}])
    assert len(dup) == 1


def test_gemini_intent_is_validated(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    def reply(text):
        monkeypatch.setattr(gemini, "_call_gemini", lambda *a, **k: (text, "used", None))
    reply('{"intent":"restaurant_name_search","restaurant_name":"Burger King","vegetarian":false}')
    assert gemini.extract_intent("Find MyFroyoLand near me") is None  # invented name rejected
    reply("not json")
    assert gemini.extract_intent("pizza") is None
    reply('{"intent":"restaurant_name_search","restaurant_name":"MyFroyoLand","max_price":"abc","radius_km":99999}')
    out = gemini.extract_intent("Find MyFroyoLand near me")
    assert out["restaurant_name"] == "MyFroyoLand" and out["max_price"] is None and out["radius_km"] is None
    reply('{"intent":"food_category_search","category":"vegetarian thali","max_price":300,"vegetarian":true}')
    assert gemini.extract_intent("Find vegetarian thali under ₹300 near me")["max_price"] == 300.0


def test_ice_cream_never_matches_inside_juice(monkeypatch):
    els = [node(1, "Fruit Crush Cafe", "cafe", lat=23.2501, cuisine="coffee_shop;juice;fast_food"),
           node(2, "Cool Scoops", "ice_cream", lat=23.2502), node(3, "Honey's Kitchen", cuisine="ice_cream;dessert", lat=23.2503)]
    monkeypatch.setattr(osm, "nearby", lambda *a: els)
    monkeypatch.setattr("app.api.server.nearby_catalog", lambda *a: [])
    data = get("ice cream parlour near me")
    assert data["search_mode"] == "food_search"
    assert [r["name"] for r in data["results"]] == ["Cool Scoops", "Honey's Kitchen"]


def test_gemini_assist_picks_only_real_places_and_labels_them(monkeypatch):
    els = [node(1, "Nawab Dum House", cuisine="indian", lat=23.2501), node(2, "Pasta Point", cuisine="italian", lat=23.2502)]
    monkeypatch.setattr(osm, "nearby", lambda *a: els)
    monkeypatch.setattr("app.api.server.nearby_catalog", lambda *a: [])
    monkeypatch.setattr(gemini, "is_configured", lambda: True)
    monkeypatch.setattr(gemini, "_call_gemini", lambda *a, **k: ('{"matches":[{"id":"node/1","reason":"name says biryani"},{"id":"node/999","reason":"invented"}]}', "used", None))
    data = get("best biryani restaurant near me")
    assert [r["name"] for r in data["results"]] == ["Nawab Dum House"]
    assert data["results"][0]["inferred"] is True and data["results"][0]["why"].startswith("Possible match")


def test_gemini_selection_without_key_changes_nothing(monkeypatch):
    monkeypatch.setattr(osm, "nearby", lambda *a: [node(2, "Pasta Point", cuisine="italian")])
    monkeypatch.setattr("app.api.server.nearby_catalog", lambda *a: [])
    assert get("best biryani restaurant near me")["results"] == []
