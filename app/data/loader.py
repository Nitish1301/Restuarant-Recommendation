from pathlib import Path
import pandas as pd

# Find the project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Path to the restaurant dataset
DATA_PATH = BASE_DIR / "data" / "raw" / "restaurants.csv"

# Columns required by our application
REQUIRED_COLUMNS = [
    "restaurant_name",
    "location",
    "cuisine",
    "dish",
    "price",
    "rating",
    "availability",
    "distance",
    "description",
]

def load_restaurants() -> pd.DataFrame:
    """Load the restaurant dataset and validate its structure."""
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Restaurant dataset not found: {DATA_PATH}")
        
    if DATA_PATH.stat().st_size == 0:
        raise ValueError(f"The dataset file is empty: {DATA_PATH}")
        
    restaurants = pd.read_csv(DATA_PATH)
    validate_columns(restaurants)
    
    # Optional: Clean whitespace from text columns
    text_cols = restaurants.select_dtypes(include=['object']).columns
    restaurants[text_cols] = restaurants[text_cols].apply(lambda x: x.str.strip())
    
    return restaurants

def validate_columns(restaurants: pd.DataFrame) -> None:
    """Check whether all required columns exist."""
    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in restaurants.columns
    ]
    if missing_columns:
        raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")

if __name__ == "__main__":
    try:
        restaurants = load_restaurants()
        print("Restaurant data loaded successfully!\n")
        print(restaurants.head())
        print(f"\nTotal restaurants: {len(restaurants)}")
        print("\nColumns:")
        print(restaurants.columns.tolist())
    except Exception as e:
        print(f"Initialization Failed: {e}")
