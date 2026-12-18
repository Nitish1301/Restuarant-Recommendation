import httpx

from app.services import osm



def test_nominatim_backup_converts_results_to_overpass_shape(monkeypatch):
    requested_kinds = []

    def fake_nominatim(params):
        requested_kinds.append(params["q"])
        assert params["bounded"] == 1
        assert params["viewbox"]
        if params["q"] == "[restaurant]":
            return [{
                "osm_type": "node",
                "osm_id": 456,
                "lat": "23.2600",
                "lon": "77.4100",
                "name": "Thali House",
                "type": "restaurant",
                "extratags": {"cuisine": "indian"},
            }]
        return []

    monkeypatch.setattr(osm, "_nominatim", fake_nominatim)

    result = osm._nominatim_backup(23.26, 77.41, 3)

    assert requested_kinds == ["[restaurant]", "[cafe]"]
    assert result == [{
        "type": "node",
        "id": 456,
        "lat": 23.26,
        "lon": 77.41,
        "tags": {
            "cuisine": "indian",
            "name": "Thali House",
            "amenity": "restaurant",
        },
    }]


def test_nearby_rejects_invalid_coordinates_and_radius():
    import pytest

    with pytest.raises(ValueError):
        osm.nearby(100, 77.41, 3)
    with pytest.raises(ValueError):
        osm.nearby(23.26, 77.41, 0)


def test_reverse_geocode_returns_readable_location_label(monkeypatch):
    from types import SimpleNamespace

    osm._CACHE.clear()
    monkeypatch.setattr(osm, "_wait_for_nominatim", lambda: None)
    requested = {}

    def fake_get(url, **kwargs):
        requested["url"] = url
        requested.update(kwargs)
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "display_name": "Plot 5, Zone 1, Maharana Pratap Nagar, Bhopal, Madhya Pradesh, India",
                "address": {
                    "road": "Zone 1",
                    "suburb": "Maharana Pratap Nagar",
                    "city": "Bhopal",
                    "state": "Madhya Pradesh",
                },
            },
        )

    monkeypatch.setattr(osm.httpx, "get", fake_get)
    result = osm.reverse_geocode(23.23, 77.43)

    assert result["label"] == "Zone 1, Maharana Pratap Nagar, Bhopal, Madhya Pradesh"
    assert requested["url"].endswith("/reverse")
    assert requested["params"]["lat"] == 23.23
    assert requested["params"]["lon"] == 77.43


def test_reverse_geocode_rejects_invalid_coordinates():
    import pytest

    with pytest.raises(ValueError):
        osm.reverse_geocode(91, 77.43)





