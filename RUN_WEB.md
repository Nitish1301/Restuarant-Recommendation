# Run Tablewise on macOS

## 1. Open the project

Extract the ZIP and open the extracted `Restaurant-RAG-Agent-Gemini` folder in VS Code. Stop an older Tablewise server (`Ctrl+C`) before starting this build.

## 2. Create the virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-web.txt
```

## 3. Add your Gemini API key

Create `.env` in the project root (same folder as `run_web.sh`) with:

```env
GEMINI_API_KEY=PASTE_YOUR_GOOGLE_AI_STUDIO_KEY_HERE
GEMINI_MODEL=gemini-3.8-flash
```

Do not add quotes or spaces around the `=`. Do not share or commit `.env`; it is ignored by Git. The app loads it automatically. **The run script does not ask you to paste the key again.** Gemini helps interpret a typed restaurant name and summarize the actual retrieved data; live map coordinates still come from OpenStreetMap, not Gemini's training memory.

## 4. Start the app and verify Gemini

```bash
chmod +x run_web.sh
./run_web.sh
```

Open <http://127.0.0.1:8000> and click **Test Gemini**. The app calls Google's Gemini Developer API `generateContent` endpoint using `gemini-3.8-flash`, then tries `gemini-3.5-flash-lite` if the selected model is unavailable. The page shows which model responded or the actual error. HTTP 401 usually means an invalid/restricted key; HTTP 403 indicates API/project access; HTTP 429 indicates quota/rate limits. A Gemini Pro/Advanced chat subscription does not itself provide Gemini API quota.

## 5. Search

1. Click **Use my location** and allow browser location access, or enter a locality and click **Set**.
2. Enter a dish or request, for example `veg thali under 300`.
3. Search radius defaults to 10 km. Open **More options** to choose 3, 5, 10, 15, 20, 30 or 50 km.
4. The app displays up to three relevant matches. Exact restaurant-name searches use a name-targeted OpenStreetMap lookup (Overpass, then a bounded Nominatim name search). Food/category searches only show places whose available map or saved menu data match the requested term. Generic nearby places are shown only for general discovery queries.
5. If a specific restaurant is not found, the app says so instead of filling the result list with unrelated places. Larger radii may help. Public OpenStreetMap services can be incomplete or rate-limited; successful results are cached for 15 minutes.
6. Restaurant cards keep the key actions: **Menu info**, **Directions**, and **Zomato menu**. The review link opens a public listing; review text and ratings are never fabricated.

## Data limitations

OpenStreetMap does not contain reliable restaurant menu prices or customer-review data. Saved menu prices are attributed listing snapshots, not live feeds. Generic food photos are not claimed to be photos of a specific restaurant.

## Tests

```bash
python -m pytest -q tests/test_api.py tests/test_osm.py tests/test_query_parsing.py tests/test_photos.py tests/test_gemini.py
```
