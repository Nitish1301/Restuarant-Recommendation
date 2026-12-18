# Restaurant data providers (checked 18 Dec 2026 against official docs)

| Provider | Endpoint | Free? | Used when |
|---|---|---|---|
| OpenStreetMap Overpass + Nominatim | overpass-api.de, private.coffee, kumi.systems; nominatim.openstreetmap.org | Free, no key. Fair-use only; public Overpass servers are often overloaded; Nominatim max 1 request/sec and is geocoding only (small named backup lookups) | Always, as the fallback |
| Foursquare Places API | GET https://places-api.foursquare.com/places/search, `Authorization: Bearer <service key>`, `X-Places-Api-Version: 2025-06-17` (old api.foursquare.com/v3 is legacy) | Sandbox + $200 credit, then pay-as-you-go. Check whether a card is required when you sign up | Only if `FOURSQUARE_API_KEY` is set. Core fields only (name, coordinates, address, categories); no rating/hours/photos/prices are requested |
| Google Places API (New) | POST https://places.googleapis.com/v1/places:searchText with a field mask | Billing account required; pay-as-you-go per SKU (billed at the highest-SKU field in the mask). Only Pro fields are requested | Only if `GOOGLE_PLACES_API_KEY` is set AND `ENABLE_GOOGLE_PLACES=true`. Hard daily cap `GOOGLE_PLACES_DAILY_LIMIT` (default 50) |

Zomato/Swiggy are not called (no public API); the app only shows outbound listing links.
Ratings, reviews, prices and opening hours are shown only if a provider returned them; otherwise "Not available".
