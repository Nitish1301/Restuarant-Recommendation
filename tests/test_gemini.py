import httpx

from app.services import gemini


class FakeResponse:
    status_code = 200

    def json(self):
        return {"candidates": [{"content": {"parts": [{
            "text": "Rajhans is a match. Its saved menu snapshot lists a thali at ₹245."
        }]}}]}


def test_key_is_read_from_environment(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert gemini.get_api_key() is None
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert gemini.get_api_key() == "test-key"


def test_uses_stable_generate_content_default(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert gemini.DEFAULT_MODEL == "gemini-3.8-flash"
    assert gemini._candidate_models()[:2] == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_grounded_reply_uses_generate_content_and_only_supplied_facts(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(gemini.httpx, "post", fake_post)
    gemini._cache.clear()
    reply, status = gemini.generate_grounded_reply(
        "best thali under 300",
        [{"id": "node/1", "name": "Rajhans Restaurant", "km": 1.2,
          "cuisine": "North Indian", "veg_status": "provider-listed", "featured": True,
          "price_status": "snapshot", "provider": "Zomato",
          "menu": [{"name": "Rajhans Thali", "price": 245, "description": "Saved listing"}]}],
        300, 10,
    )
    assert status == "used"
    assert "Rajhans" in reply
    assert captured["url"].endswith("/v1beta/models/gemini-3.8-flash:generateContent")
    assert captured["headers"]["x-goog-api-key"] == "test-key"
    assert captured["json"]["contents"][0]["parts"][0]["text"].find("Rajhans Restaurant") >= 0
    assert "Rajhans Thali" in captured["json"]["contents"][0]["parts"][0]["text"]
    assert "ratings" in captured["json"]["systemInstruction"]["parts"][0]["text"].lower()


def test_falls_back_when_primary_model_unavailable(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    class NotFound:
        status_code = 404
        def json(self):
            return {"error": {"message": "model not found"}}

    def fake_post(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return NotFound()
        return FakeResponse()

    monkeypatch.setattr(gemini.httpx, "post", fake_post)
    reply, status, error = gemini._call_gemini("Reply with OK")
    assert status == "used"
    assert calls[0].endswith("gemini-3.8-flash:generateContent")
    assert calls[1].endswith("gemini-3.5-flash-lite:generateContent")


def test_api_error_is_not_silently_hidden(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "bad-key")

    class Forbidden:
        status_code = 403
        def json(self):
            return {"error": {"message": "API key does not have access to this project"}}

    monkeypatch.setattr(gemini.httpx, "post", lambda *a, **k: Forbidden())
    reply, status, error = gemini._call_gemini("Reply OK")
    assert reply is None
    assert status == "unavailable"
    assert "HTTP 403" in gemini.get_last_status()["message"]
    assert "does not have access" in gemini.get_last_status()["message"]


def test_timeout_returns_helpful_status(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "bad-key")
    def fail_post(*args, **kwargs):
        raise httpx.TimeoutException("timeout")
    monkeypatch.setattr(gemini.httpx, "post", fail_post)
    gemini._call_gemini("test")
    assert "timed out" in gemini.get_last_status()["message"]


def test_missing_key_skips_gemini_request(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    called = False
    def unexpected_post(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("Gemini must not be called without a key")
    monkeypatch.setattr(gemini.httpx, "post", unexpected_post)
    reply, status = gemini.generate_grounded_reply("find thali", [], None, 10)
    assert reply is None
    assert status == "not_configured"
    assert called is False


def test_restaurant_name_resolver_uses_local_name_if_gemini_key_is_missing(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert gemini.resolve_restaurant_name("MyFroyoLand near me", "myfroyoland") == "myfroyoland"
