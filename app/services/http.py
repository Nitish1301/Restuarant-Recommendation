"""Resilient JSON HTTP: timeouts, retry with backoff+jitter, content checks, per-provider cooldown."""
from __future__ import annotations
import random, threading, time
import httpx

class Upstream(Exception):
    """A data provider is unreachable or returned unusable data (never treat as 'no results')."""

_state: dict[str, dict] = {}
_lock = threading.Lock()
FAILS_BEFORE_COOLDOWN, COOLDOWN_SECONDS = 3, 120
TIMEOUT = httpx.Timeout(connect=6.0, read=20.0, write=10.0, pool=5.0)

def _mark(provider: str, ok: bool) -> None:
    with _lock:
        st = _state.setdefault(provider, {"fails": 0, "until": 0.0})
        if ok:
            st["fails"] = 0
        else:
            st["fails"] += 1
            if st["fails"] >= FAILS_BEFORE_COOLDOWN:
                st["until"] = time.time() + COOLDOWN_SECONDS

def reset() -> None:
    with _lock: _state.clear()

def request_json(method: str, url: str, *, provider: str, retries: int = 2, timeout=TIMEOUT, **kwargs):
    with _lock:
        until = _state.get(provider, {}).get("until", 0.0)
    if until > time.time():
        raise Upstream(f"{provider} is cooling down after repeated failures")
    last = "unknown error"
    for attempt in range(retries + 1):
        try:
            r = httpx.request(method, url, timeout=timeout, **kwargs)
            if r.status_code in (429, 500, 502, 503, 504):
                last = f"HTTP {r.status_code}"
            elif r.status_code >= 400:
                _mark(provider, False)
                raise Upstream(f"{provider}: HTTP {r.status_code}")  # client errors are not retried
            elif "json" not in r.headers.get("content-type", "").lower():
                last = "non-JSON response"  # e.g. Overpass XHTML error pages
            elif not r.content.strip():
                last = "empty response"
            else:
                try:
                    data = r.json()
                except ValueError:
                    last = "invalid JSON"
                else:
                    _mark(provider, True)
                    return data
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        if attempt < retries:
            time.sleep(min(8.0, 0.6 * 2 ** attempt) + random.random() * 0.4)
    _mark(provider, False)
    raise Upstream(f"{provider} unavailable ({last})")
