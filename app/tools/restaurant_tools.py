import pandas as pd

def filter_restaurants(
    restaurants: pd.DataFrame,
    filters: dict,
) -> pd.DataFrame:
    """
    Filter restaurants using the user's
    structured requirements.
    """
    filtered = restaurants.copy()

    dish = filters.get("dish")
    cuisine = filters.get("cuisine")
    budget = filters.get("budget")
    location = filters.get("location")
    availability = filters.get("availability")

    # ----------------------------------
    # Dish Filter
    # ----------------------------------
    if dish:
        filtered = filtered[
            filtered["dish"]
            .astype(str)
            .str.contains(
                str(dish),
                case=False,
                na=False,
            )
        ]

    # ----------------------------------
    # Cuisine Filter
    # ----------------------------------
    if cuisine:
        filtered = filtered[
            filtered["cuisine"]
            .astype(str)
            .str.contains(
                str(cuisine),
                case=False,
                na=False,
            )
        ]

    # ----------------------------------
    # Budget Filter
    # ----------------------------------
    if budget is not None:
        filtered["price"] = pd.to_numeric(
            filtered["price"],
            errors="coerce",
        )
        filtered = filtered[
            filtered["price"] <= float(budget)
        ]

    # ----------------------------------
    # Availability Filter
    # ----------------------------------
    if availability:
        filtered = filtered[
            filtered["availability"]
            .astype(str)
            .str.contains(
                str(availability),
                case=False,
                na=False,
            )
        ]

    # ----------------------------------
    # Location Filter
    # ----------------------------------
    # "near_me" is NOT a real location.
    # We therefore do not filter by location.
    # Distance will be used during ranking.
    if location and location != "near_me":
        filtered = filtered[
            filtered["location"]
            .astype(str)
            .str.contains(
                str(location),
                case=False,
                na=False,
            )
        ]

    return filtered.reset_index(drop=True)

def rank_restaurants(
    restaurants: pd.DataFrame,
    filters: dict,
) -> pd.DataFrame:
    """
    Rank restaurants using:
    Rating        = 40%
    Distance      = 25%
    Budget Fit    = 20%
    Relevance     = 15%
    """
    if restaurants.empty:
        return restaurants.copy()

    ranked = restaurants.copy()

    # ----------------------------------
    # Convert Numeric Columns
    # ----------------------------------
    ranked["rating"] = pd.to_numeric(
        ranked["rating"],
        errors="coerce",
    ).fillna(0)

    ranked["distance"] = pd.to_numeric(
        ranked["distance"],
        errors="coerce",
    ).fillna(999)

    ranked["price"] = pd.to_numeric(
        ranked["price"],
        errors="coerce",
    ).fillna(0)

    # ----------------------------------
    # Rating Score
    # ----------------------------------
    ranked["rating_score"] = (
        ranked["rating"] / 5
    ).clip(0, 1)

    # ----------------------------------
    # Distance Score
    # ----------------------------------
    ranked["distance_score"] = (
        1 / (1 + ranked["distance"])
    )

    # ----------------------------------
    # Budget Score
    # ----------------------------------
    budget = filters.get("budget")
    if budget is not None:
        budget = float(budget)
        ranked["budget_score"] = (
            1
            - (
                abs(ranked["price"] - budget)
                / max(budget, 1)
            )
        ).clip(0, 1)
    else:
        ranked["budget_score"] = 1.0

    # ----------------------------------
    # Relevance Score
    # ----------------------------------
    ranked["relevance_score"] = 0.0

    dish = filters.get("dish")
    cuisine = filters.get("cuisine")

    if dish:
        dish_match = (
            ranked["dish"]
            .astype(str)
            .str.contains(
                str(dish),
                case=False,
                na=False,
            )
        )
        ranked.loc[dish_match, "relevance_score"] += 0.7

    if cuisine:
        cuisine_match = (
            ranked["cuisine"]
            .astype(str)
            .str.contains(
                str(cuisine),
                case=False,
                na=False,
            )
        )
        ranked.loc[cuisine_match, "relevance_score"] += 0.3

    # ----------------------------------
    # Final Ranking Score
    # ----------------------------------
    ranked["final_score"] = (
        0.40 * ranked["rating_score"]
        + 0.25 * ranked["distance_score"]
        + 0.20 * ranked["budget_score"]
        + 0.15 * ranked["relevance_score"]
    )

    # Highest score first
    ranked = ranked.sort_values(
        by="final_score",
        ascending=False,
    )

    return ranked.reset_index(drop=True)

# ==================================================
# TEST FILTER + RANKING
# ==================================================
if __name__ == "__main__":
    from app.data.loader import load_restaurants

    print("\n" + "=" * 60)
    print("FILTER + RANKING TEST")
    print("=" * 60)

    # Load dataset
    restaurants = load_restaurants()

    print(
        f"\nTotal restaurants: "
        f"{len(restaurants)}"
    )

    # Test filters
    filters = {
        "dish": "biryani",
        "cuisine": None,
        "budget": 250,
        "location": "near_me",
        "availability": None,
    }

    print("\nFilters:")
    print(filters)

    # ----------------------------------
    # FILTER
    # ----------------------------------
    filtered = filter_restaurants(
        restaurants,
        filters,
    )

    print(
        f"\nRestaurants after filtering: "
        f"{len(filtered)}"
    )

    if filtered.empty:
        print("\n❌ No restaurants matched.")
    else:
        print("\n✅ Filtered restaurants:")
        print(
            filtered[
                [
                    "restaurant_name",
                    "dish",
                    "price",
                    "rating",
                    "distance",
                ]
            ].to_string(index=False)
        )

        # ----------------------------------
        # RANK
        # ----------------------------------
        ranked = rank_restaurants(
            filtered,
            filters,
        )

        print(
            f"\nRestaurants after ranking: "
            f"{len(ranked)}"
        )

        if ranked.empty:
            print("\n❌ Ranking returned no restaurants.")
        else:
            print("\n✅ Ranked restaurants:")
            print(
                ranked[
                    [
                        "restaurant_name",
                        "price",
                        "rating",
                        "distance",
                        "final_score",
                    ]
                ].to_string(index=False)
            )
