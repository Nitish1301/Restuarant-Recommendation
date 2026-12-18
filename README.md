# Tablewise Restaurant Assistant

A restaurant-discovery app with OpenStreetMap/Overpass search, Nominatim location lookup, a Leaflet map, attributed food photos, available public menu snapshots, and an optional Gemini-powered chat assistant.

## Gemini API setup

1. Copy `.env.example` to `.env` in the project root.
2. Set `GEMINI_API_KEY` to your Google AI Studio API key. Keep `.env` private.
3. Keep `GEMINI_MODEL=gemini-3.8-flash` unless you have a reason to select another model.
4. Install `requirements-web.txt`, then run `./run_web.sh`.
5. Click **Test Gemini** in the web app. The server calls Google's Gemini Developer API `generateContent` endpoint, tries `gemini-3.8-flash` first and `gemini-3.5-flash-lite` as a fallback. It reports real API errors rather than silently claiming Gemini worked.

The API key is loaded by the Python server from `.env` and is never sent to browser JavaScript. A Gemini Advanced/Pro subscription is separate from Gemini API access, API quota and billing. The assistant only formats supplied restaurant facts; it must not invent restaurants, prices, ratings, review text or photos.

## Restaurant and image data

- OpenStreetMap/Overpass provides nearby place names and coordinates.
- Nominatim provides address lookup (public rate limits apply).
- Wikimedia Commons provides reusable generic food photos with attribution where available.
- Curated menu data is a small set of public listing snapshots, not a live Zomato/Swiggy feed.
- Review links open public listings; review text and ratings are not fabricated.

The app displays at most three recommendations. Search radius defaults to 10 km and can be changed from 3, 5, 10, 15, 20, 30 or 50 km in **More options**. Larger radius searches can take longer and public map services may return incomplete results.

See [RUN_WEB.md](RUN_WEB.md) for setup instructions.


## Search relevance and live-data behavior

- Exact restaurant/brand queries are sent to a name-targeted OpenStreetMap search. If Overpass is unavailable, the app tries a bounded Nominatim name search.
- Food/category queries are filtered by available name, cuisine, amenity and saved menu terms. Unmatched nearby restaurants are not added just to fill the three cards.
- General nearby restaurants appear only for general discovery queries such as `restaurants near me`.
- Gemini can clean up a named-restaurant query and write a grounded response, but it does not supply map coordinates or live outlet availability. Those must come from a location data source.
- If a specific restaurant cannot be verified, the app returns an explicit no-match message rather than unrelated restaurants.


The lightweight web app can be run with `requirements-web.txt`. The larger `requirements.txt` is for the separate LangChain/LangGraph notebook and CLI experiments.
