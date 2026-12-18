from fastapi.testclient import TestClient

from app.api.server import app
from app.services import gemini, osm, photos

EL = [
    {"type": "node", "id": 1, "lat": 23.26, "lon": 77.41,
     "tags": {"name": "Test Biryani", "cuisine": "biryani", "diet:vegetarian": "only"}},
    {"type": "node", "id": 2, "lat": 23.261, "lon": 77.411,
     "tags": {"name": "Unknown Diet Cafe", "amenity": "cafe"}},
    {"type": "node", "id": 3, "lat": 23.262, "lon": 77.412,
     "tags": {"name": "Non Veg Grill", "diet:vegetarian": "no"}},
    {"type": "node", "id": 4, "lat": 23.9, "lon": 77.9, "tags": {"name": "Far"}},
]


def test_search_keeps_untagged_places_and_includes_provider_menu(monkeypatch):
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    monkeypatch.setattr(gemini, "generate_grounded_reply", lambda *args: (None, "not_configured"))
    monkeypatch.setattr(osm, "nearby", lambda *args: EL)
    monkeypatch.setattr(osm, "geocode", lambda *args: (_ for _ in ()).throw(AssertionError("selected coordinates must be preserved")))

    client = TestClient(app)
    response = client.get("/api/restaurants", params={
        "q": "my budget is 300 and veg thali best in bhopal",
        "lat": 23.26,
        "lon": 77.41,
        "radius": 3,
    })
    assert response.status_code == 200
    data = response.json()
    names = [row["name"] for row in data["results"]]
    assert "Rajhans Restaurant" in names
    # A thali query must not pad its results with unrelated nearby food places.
    assert "Test Biryani" not in names
    assert "Unknown Diet Cafe" not in names
    assert "Non Veg Grill" not in names
    rajhans = next(row for row in data["results"] if row["name"] == "Rajhans Restaurant")
    assert next(item for item in rajhans["menu"] if item["name"] == "Rajhans Thali")["price"] == 245
    assert "within your ₹300 budget" in data["assistant_message"] or "within your ₹300 budget" in data["assistant_message"]
    assert "₹245" in data["assistant_message"]
    assert data["budget"] == 300
    assert client.get("/api/restaurants").status_code == 400
    assert client.get("/").status_code == 200


def test_restaurant_endpoint_requires_both_coordinates(monkeypatch):
    monkeypatch.setattr(osm, "nearby", lambda *args: [])
    client = TestClient(app)
    response = client.get("/api/restaurants", params={"lat": 23.26})
    assert response.status_code == 400


def test_reverse_geocode_endpoint_returns_label(monkeypatch):
    monkeypatch.setattr(osm, "reverse_geocode", lambda lat, lon: {"label": "MP Nagar, Bhopal"})
    client = TestClient(app)

    response = client.get("/api/reverse-geocode", params={"lat": 23.23, "lon": 77.43})

    assert response.status_code == 200
    assert response.json() == {"label": "MP Nagar, Bhopal"}
    assert client.get("/api/reverse-geocode", params={"lat": 100, "lon": 77.43}).status_code == 422


def test_default_radius_is_ten_km_and_only_three_results_are_returned(monkeypatch):
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    captured = {}

    def fake_nearby(lat, lon, km):
        captured["radius"] = km
        return [
            {"type": "node", "id": idx, "lat": 28.0 + idx * 0.001, "lon": 77.0,
             "tags": {"name": f"Cafe {idx}", "amenity": "cafe"}}
            for idx in range(1, 9)
        ]

    monkeypatch.setattr(osm, "nearby", fake_nearby)
    client = TestClient(app)
    response = client.get("/api/restaurants", params={"lat": 28.0, "lon": 77.0})

    assert response.status_code == 200
    data = response.json()
    assert captured["radius"] == 10
    assert data["radius"] == 10
    assert data["display_limit"] == 3
    assert len(data["results"]) == 3


def test_health_reports_no_api_key_or_env_file_requirement():
    client = TestClient(app)
    data = client.get("/api/health").json()
    assert data["environment_file_required"] is False
    assert "gemini_configured" in data
    assert data["gemini_model"] == gemini.get_model()
    assert data["maximum_recommendations"] == 3


def test_restaurant_endpoint_uses_grounded_gemini_reply_when_available(monkeypatch):
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    monkeypatch.setattr(osm, "nearby", lambda *args: EL)
    monkeypatch.setattr(gemini, "generate_grounded_reply", lambda *args: (
        "I found three nearby options. Rajhans has a listed thali snapshot at ₹245.", "used"
    ))
    client = TestClient(app)
    response = client.get("/api/restaurants", params={"q": "veg thali under 300", "lat": 23.26, "lon": 77.41})

    assert response.status_code == 200
    data = response.json()
    assert data["ai"] is True
    assert data["ai_provider"] == "Gemini"
    assert data["ai_status"] == "used"
    assert "Rajhans" in data["assistant_message"]


def test_local_assets_are_served():
    client = TestClient(app)
    response = client.get("/assets/food-thali.svg")
    assert response.status_code == 200
    assert "<svg" in response.text


def test_gemini_check_endpoint_reports_connection_without_exposing_key(monkeypatch):
    monkeypatch.setattr(gemini, "test_connection", lambda: (True, "gemini-4-hydrogen", "Gemini connection successful."))
    client = TestClient(app)
    response = client.get("/api/gemini-check")
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["model"] == "gemini-4-hydrogen"
    assert "key" not in data["message"].lower()


def test_exact_restaurant_search_does_not_return_unrelated_curated_or_nearby_places(monkeypatch):
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    monkeypatch.setattr(gemini, "extract_intent", lambda q: None)
    monkeypatch.setattr(gemini, "generate_grounded_reply", lambda *args: (None, "not_configured"))
    called = {}

    def named_search(name, lat, lon, radius):
        called.update(name=name, lat=lat, lon=lon, radius=radius)
        return []

    monkeypatch.setattr(osm, "search_named", named_search)
    monkeypatch.setattr(osm, "nearby", lambda *args: [])
    client = TestClient(app)
    response = client.get("/api/restaurants", params={
        "q": "Find MyFroyoLand near me", "lat": 23.24965, "lon": 77.49768, "radius": 10,
    })

    assert response.status_code == 200
    data = response.json()
    assert data["search_mode"] == "restaurant_name_search"
    assert data["search_name"] == "MyFroyoLand"
    assert data["results"] == []
    assert data["assistant_message"] == "Sorry, I couldn't find a verified MyFroyoLand listing near your location."
    assert called == {"name": "MyFroyoLand", "lat": 23.24965, "lon": 77.49768, "radius": 10.0}


def test_exact_restaurant_search_returns_only_name_match(monkeypatch):
    monkeypatch.setattr(photos, "attach_photos", lambda rows, q: False)
    monkeypatch.setattr(gemini, "extract_intent", lambda q: None)
    monkeypatch.setattr(gemini, "generate_grounded_reply", lambda *args: (None, "not_configured"))
    monkeypatch.setattr(osm, "search_named", lambda *args: [
        {"type": "node", "id": 90, "lat": 23.25, "lon": 77.50,
         "tags": {"name": "MyFroyoLand", "amenity": "ice_cream"}},
        {"type": "node", "id": 91, "lat": 23.251, "lon": 77.501,
         "tags": {"name": "Rajhans Thali", "amenity": "restaurant"}},
    ])
    client = TestClient(app)
    data = client.get("/api/restaurants", params={
        "q": "MyFroyoLand near me", "lat": 23.24965, "lon": 77.49768,
    }).json()
    assert [row["name"] for row in data["results"]] == ["MyFroyoLand"]
