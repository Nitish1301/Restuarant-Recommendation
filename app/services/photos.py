"""Free food-photo lookup using Wikimedia Commons, with local fallbacks.

Photos are illustrative food photos, not claims that a photo depicts the
restaurant itself. Commons file links and license/credit metadata are retained
so the UI can attribute each remote image.
"""
from __future__ import annotations

import html
import re
import threading
import time
from typing import Any

import httpx

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TablewiseCollegeProject/1.0 (gnittuu139@gmail.com)"
HEADERS = {"User-Agent": USER_AGENT}
_CACHE: dict[str, tuple[float, list[dict[str, str]]]] = {}
_CACHE_LOCK = threading.Lock()
CACHE_TTL_SECONDS = 24 * 60 * 60

# Pre-verified Wikimedia Commons food photos. These are generic dish photos,
# never presented as photos of the restaurant itself. CC BY-SA 4.0 attribution
# is displayed beside each image so cards still have real food photos when the
# Commons search endpoint is temporarily unavailable.
CURATED_THALI_PHOTOS = [
    {
        "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/5/55/Vegetarian_Thali.jpg/960px-Vegetarian_Thali.jpg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Vegetarian_Thali.jpg",
        "title": "Vegetarian Thali.jpg", "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "credit": "PrashuKalyan",
    },
    {
        "url": "https://upload.wikimedia.org/wikipedia/commons/d/d6/SOUTH_INDIAN_VEGETARIAN_THALI.jpg",
        "page_url": "https://commons.wikimedia.org/wiki/File:SOUTH_INDIAN_VEGETARIAN_THALI.jpg",
        "title": "SOUTH INDIAN VEGETARIAN THALI.jpg", "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "credit": "Kaynatkazi",
    },
    {
        "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/aa/Indian_vegetarian_thali.jpg/960px-Indian_vegetarian_thali.jpg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Indian_vegetarian_thali.jpg",
        "title": "Indian vegetarian thali.jpg", "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "credit": "Shuchi999",
    },
]


def _plain(value: Any) -> str:
    """Strip HTML from Commons metadata and decode entities."""
    return html.unescape(re.sub(r"<[^>]*>", " ", str(value or ""))).strip()


def _search_phrase(query: str) -> str:
    text = (query or "").casefold()
    if "thali" in text:
        return "Indian thali meal food"
    if "biryani" in text:
        return "Indian biryani food"
    if "dosa" in text or "south indian" in text or "idli" in text:
        return "South Indian dosa idli food"
    if "pizza" in text:
        return "pizza food"
    if "chinese" in text or "momos" in text:
        return "Indian Chinese food"
    if "burger" in text:
        return "burger food"
    if "cafe" in text or "coffee" in text:
        return "cafe coffee food"
    return "Indian vegetarian meal food"


def _commons_search(query: str, limit: int = 12) -> list[dict[str, str]]:
    phrase = _search_phrase(query)
    with _CACHE_LOCK:
        cached = _CACHE.get(phrase)
        if cached and time.time() - cached[0] < CACHE_TTL_SECONDS:
            return list(cached[1])

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": phrase,
        "gsrnamespace": 6,
        "gsrlimit": max(6, min(limit * 2, 30)),
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 900,
        "format": "json",
        "formatversion": 2,
    }
    try:
        response = httpx.get(COMMONS_API, params=params, headers=HEADERS, timeout=12)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError, TypeError):
        return []

    pages = ((payload or {}).get("query") or {}).get("pages") or []
    if isinstance(pages, dict):
        pages = list(pages.values())

    photos: list[dict[str, str]] = []
    for page in pages:
        info_list = page.get("imageinfo") or []
        if not info_list:
            continue
        info = info_list[0]
        image_url = info.get("thumburl") or info.get("url")
        page_url = info.get("descriptionurl")
        meta = info.get("extmetadata") or {}
        license_name = _plain((meta.get("LicenseShortName") or {}).get("value")) or _plain((meta.get("UsageTerms") or {}).get("value")) or "See file page for reuse terms"
        artist = _plain((meta.get("Artist") or {}).get("value"))
        credit = _plain((meta.get("Credit") or {}).get("value"))
        license_url = _plain((meta.get("LicenseUrl") or {}).get("value"))
        if not image_url or not page_url or not license_name:
            continue
        if not image_url.startswith("https://") or "upload.wikimedia.org" not in image_url:
            continue
        photos.append({
            "url": image_url,
            "page_url": page_url,
            "title": str(page.get("title") or "Wikimedia Commons food photo"),
            "license": license_name,
            "license_url": license_url,
            "credit": artist or credit or "Wikimedia Commons contributor",
        })
        if len(photos) >= limit:
            break

    with _CACHE_LOCK:
        _CACHE[phrase] = (time.time(), list(photos))
    return photos


def _fallback_asset(query: str, index: int) -> str:
    text = (query or "").casefold()
    if "dosa" in text or "south indian" in text or "idli" in text:
        return "/assets/food-dosa.svg"
    if "thali" in text:
        return "/assets/food-thali.svg"
    if "biryani" in text or "curry" in text or "indian" in text:
        return "/assets/food-curry.svg"
    return ("/assets/food-thali.svg", "/assets/food-curry.svg", "/assets/food-dosa.svg")[index % 3]


def _curated_food_photos(query: str) -> list[dict[str, str]]:
    text = (query or "").casefold()
    if "thali" in text or "veg meal" in text or "vegetarian meal" in text:
        return list(CURATED_THALI_PHOTOS)
    return []


def attach_photos(rows: list[dict[str, Any]], query: str) -> bool:
    """Attach a different relevant Commons photo where possible.

    Returns True if at least one Commons image was attached. Local SVG
    illustrations are always used as the fallback, so cards never have blanks.
    """
    if not rows:
        return False
    photos = _commons_search(query, limit=max(9, len(rows) * 4))
    if not photos:
        photos = _curated_food_photos(query)
    for index, row in enumerate(rows):
        # Curated provider listing photos are the best available match for that
        # branch. The previous UI ignored this image_url field and showed SVG art.
        provider_image = str(row.get("image_url") or "").strip()
        if provider_image.startswith("https://"):
            row["photo_url"] = provider_image
            row["photo_page_url"] = str(row.get("provider_url") or "")
            row["photo_title"] = f"{row.get('provider') or 'Restaurant'} listing photo"
            row["photo_license"] = "Provider listing image; view on provider page"
            row["photo_license_url"] = ""
            row["photo_credit"] = str(row.get("provider") or "Food-platform listing")
            row["photo_kind"] = "provider"
            if photos:
                backup = photos[index % len(photos)]
                row["photo_fallback_url"] = backup["url"]
                row["photo_fallback_page_url"] = backup["page_url"]
                row["photo_fallback_credit"] = backup["credit"]
        elif photos:
            photo = photos[index % len(photos)]
            row["photo_url"] = photo["url"]
            row["photo_page_url"] = photo["page_url"]
            row["photo_title"] = photo["title"]
            row["photo_license"] = photo["license"]
            row["photo_license_url"] = photo["license_url"]
            row["photo_credit"] = photo["credit"]
            row["photo_kind"] = "commons"
        else:
            row["photo_url"] = _fallback_asset(query, index)
            row["photo_page_url"] = ""
            row["photo_title"] = "Illustrative food artwork"
            row["photo_license"] = "Included project artwork"
            row["photo_license_url"] = ""
            row["photo_credit"] = "Tablewise project illustration"
            row["photo_kind"] = "illustration"
    return bool(photos)
