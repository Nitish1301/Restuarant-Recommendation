"""Small, clearly attributed food-platform catalogue for Bhopal.

These are stored public listing snapshots, not a live Swiggy/Zomato API. Links open
provider pages where users can verify current prices, delivery availability and
checkout charges. Location coordinates are approximate map pins from public
place directories and should be treated as navigation hints.
"""
from __future__ import annotations

from copy import deepcopy

CATALOG = [
    {
        "id": "rajhans-peer-gate",
        "name": "Rajhans Restaurant",
        "branch": "Peer Gate · Ghora Nikkas",
        "lat": 23.2639207,
        "lon": 77.4039877,
        "address": "Mandir Kamali Road, Ghora Nikkas, near Nadara Bus Stand, Peer Gate Area, Bhopal, Madhya Pradesh 462001, India",
        "cuisine": "Pure veg · North Indian · Thali",
        "veg": "Vegetarian only (provider listing)",
        "veg_status": "provider-listed",
        "phone": "+91 755 424 4263",
        "hours": "Provider listing: 11:00 AM–10:45 PM; confirm before visiting",
        "image_url": "https://b.zmtcdn.com/data/pictures/1/2600411/297751ee4169d014f7d60b7b594f8c0e.jpg",
        "provider": "Zomato",
        "provider_url": "https://www.zomato.com/bhopal/rajhans-restaurant-peer-gate-area/order",
        "menu": [
            {"name": "Rajhans Thali", "price": 245, "description": "Butter paneer, mix veg, dal fry, dahi vada, 2 gulab jamun, 5 tawa / 3 tandoori rotis, jeera rice, snacks, papad, achar and sprouts salad."},
            {"name": "Mini Thali", "price": 198, "description": "Butter paneer, dal fry, rotis, gulab jamun, jeera rice, onion salad, achar and papad."},
            {"name": "Sada Thali", "price": 158, "description": "Mix veg, dal fry, rotis, plain rice, onion salad and achar."},
            {"name": "Jain Mini Thali", "price": 188.57, "description": "Customizable; check the provider listing for the current configuration."},
            {"name": "Jain Sada Thali", "price": 150.48, "description": "Customizable; check the provider listing for the current configuration."},
        ],
        "location_precision": "Approximate pin near the restaurant; open directions to confirm the entrance",
        "coordinate_source": "https://in.near-place.com/suvidha-road-lines-mandir-kamali-road-near-rajhans-restaurant-navbahar-sabji-mandi-ghora-nakkas-peer-gate-area-bhopal/pl",
        "source_note": "Stored public Zomato menu snapshot for this project demo; not a live API. Check the provider page for current prices, taxes and availability.",
        "cost_for_two": "About ₹500 (Zomato listing; separate from individual thali prices)",
        "priority": 1,
    },
    {
        "id": "rajhans-mp-nagar",
        "name": "Rajhans Thali",
        "branch": "Maharana Pratap Nagar · MP Nagar",
        "lat": 23.2271545,
        "lon": 77.4363831,
        "address": "268, Obedulla Ganj Road, opposite Taste of India, near Sargam Cinema, Zone-II, Maharana Pratap Nagar, Bhopal, Madhya Pradesh 462011, India",
        "cuisine": "Vegetarian · North Indian · Thali",
        "veg": "Vegetarian listing",
        "veg_status": "provider-listed",
        "phone": "+91 755 403 3400",
        "hours": "Call to confirm today's service hours",
        "image_url": "https://media-assets.swiggy.com/swiggy/image/upload/f_auto%2Cq_auto%2Cfl_lossy/RX_THUMBNAIL/IMAGES/VENDOR/2025/5/28/46fe7e08-1a7c-4904-b06a-99c600307ac1_78553%20%281%29.jpg",
        "provider": "Swiggy",
        "provider_url": "https://www.swiggy.com/city/bhopal/rajhans-thali-maharana-pratap-nagar-rest78553",
        "menu": [
            {"name": "Rajhans Thali", "price": 380, "description": "Butter paneer, mix veg, dal fry, 4 tawa rotis, dahi vada, jeera rice, salad, fried snack and 2 gulab jamun."},
            {"name": "Rajhans Falahari Thali", "price": 395, "description": "Sabudana khichdi, curd, aloo sabzi, 4 singhare-flour pooris, fried peanuts, rasgulla and banana."},
        ],
        "location_precision": "Approximate pin for the MP Nagar branch area; open directions to confirm the entrance",
        "coordinate_source": "https://datagemba.com/b/v/in/bhopal/restaurants",
        "source_note": "Stored public Swiggy menu snapshot for this project demo; not a live API. Check the provider page for current prices and delivery availability.",
        "cost_for_two": "Swiggy listing showed about ₹300 for two; individual thali menu items are priced separately.",
        "priority": 2,
    },
]


def nearby_catalog(lat: float, lon: float, radius_km: float, distance_fn) -> list[dict]:
    """Return a safe copy of catalog rows within the requested radius."""
    output = []
    for original in CATALOG:
        row = deepcopy(original)
        row["km"] = distance_fn(lat, lon, row["lat"], row["lon"])
        if row["km"] > radius_km:
            continue
        prices = [item["price"] for item in row["menu"] if isinstance(item.get("price"), (int, float))]
        row["menu_price_min"] = min(prices) if prices else None
        row["featured"] = True
        row["score"] = 10 if row["id"] == "rajhans-peer-gate" else 8
        row["why"] = "Rajhans thali listing with menu and price details from a food platform"
        row["price_status"] = "public-listing-snapshot"
        row["map_id"] = row["id"]
        output.append(row)
    return output
