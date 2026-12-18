from types import SimpleNamespace

from app.services import photos


def test_commons_photo_metadata_is_attached(monkeypatch):
    payload = {
        "query": {
            "pages": [
                {
                    "title": "File:Indian thali.jpg",
                    "imageinfo": [
                        {
                            "thumburl": "https://upload.wikimedia.org/example/thumb.jpg",
                            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Indian_thali.jpg",
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"},
                                "Artist": {"value": "Example Author"},
                            },
                        }
                    ],
                }
            ]
        }
    }
    monkeypatch.setattr(photos, "_CACHE", {})
    monkeypatch.setattr(
        photos.httpx,
        "get",
        lambda *args, **kwargs: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: payload,
        ),
    )

    rows = [{"name": "Restaurant A"}, {"name": "Restaurant B"}]
    found = photos.attach_photos(rows, "veg thali under 400")

    assert found is True
    assert all(row["photo_kind"] == "commons" for row in rows)
    assert rows[0]["photo_url"].startswith("https://upload.wikimedia.org/")
    assert rows[0]["photo_credit"] == "Example Author"
    assert rows[0]["photo_license"] == "CC BY-SA 4.0"
    assert rows[1]["photo_page_url"].endswith("Indian_thali.jpg")


def test_local_food_art_is_used_when_commons_unavailable(monkeypatch):
    monkeypatch.setattr(photos, "_CACHE", {})
    monkeypatch.setattr(photos, "_commons_search", lambda query, limit=12: [])
    rows = [{"name": "Restaurant A"}, {"name": "Restaurant B"}]

    found = photos.attach_photos(rows, "bakery coffee")

    assert found is False
    assert rows[0]["photo_url"] == "/assets/food-thali.svg"
    assert rows[1]["photo_kind"] == "illustration"


def test_curated_commons_thali_photos_are_used_when_api_search_is_empty(monkeypatch):
    monkeypatch.setattr(photos, "_CACHE", {})
    monkeypatch.setattr(photos, "_commons_search", lambda query, limit=12: [])
    rows = [{"name": "Restaurant A"}, {"name": "Restaurant B"}, {"name": "Restaurant C"}]
    assert photos.attach_photos(rows, "veg thali under 300") is True
    assert all(row["photo_kind"] == "commons" for row in rows)
    assert all(row["photo_url"].startswith("https://") for row in rows)
    assert rows[0]["photo_credit"] == "PrashuKalyan"
    assert rows[1]["photo_credit"] == "Kaynatkazi"
    assert rows[2]["photo_credit"] == "Shuchi999"


def test_provider_listing_photo_is_preferred_for_curated_restaurant(monkeypatch):
    monkeypatch.setattr(photos, "_CACHE", {})
    monkeypatch.setattr(photos, "_commons_search", lambda query, limit=12: [])
    rows = [{"name": "Rajhans", "image_url": "https://example.com/restaurant.jpg", "provider": "Zomato", "provider_url": "https://zomato.com/example"}]
    photos.attach_photos(rows, "veg thali")
    assert rows[0]["photo_url"] == "https://example.com/restaurant.jpg"
    assert rows[0]["photo_kind"] == "provider"
