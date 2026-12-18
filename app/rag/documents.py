from langchain_core.documents import Document
from app.data.loader import load_restaurants

def create_restaurant_documents() -> list[Document]:
    """Convert restaurant records into LangChain Document objects efficiently."""
    restaurants = load_restaurants()
    documents = []

    # Using to_dict('records') is significantly faster than iterrows()
    for restaurant in restaurants.to_dict(orient="records"):
        
        # Formatted string optimized for LLM readability
        page_content = (
            f"Restaurant Name: {restaurant['restaurant_name']}\n"
            f"Location: {restaurant['location']}\n"
            f"Cuisine: {restaurant['cuisine']}\n"
            f"Dish: {restaurant['dish']}\n"
            f"Price: ₹{restaurant['price']}\n"
            f"Rating: {restaurant['rating']}\n"
            f"Availability: {restaurant['availability']}\n"
            f"Distance: {restaurant['distance']} km\n"
            f"Description: {restaurant['description']}"
        ).strip()

        # Metadata structured cleanly for downstream metadata filtering
        metadata = {
            "restaurant_name": restaurant["restaurant_name"],
            "location": restaurant["location"],
            "cuisine": restaurant["cuisine"],
            "dish": restaurant["dish"],
            "price": float(restaurant["price"]),
            "rating": float(restaurant["rating"]),
            "availability": restaurant["availability"],
            "distance": float(restaurant["distance"]),
        }

        documents.append(Document(page_content=page_content, metadata=metadata))

    return documents

if __name__ == "__main__":
    try:
        documents = create_restaurant_documents()
        print("Restaurant documents created successfully!\n")
        print(f"Total documents: {len(documents)}")
        
        if documents:
            print("\nFirst document content:\n")
            print(documents[0].page_content)
            print("\nMetadata:\n")
            print(documents[0].metadata)
    except Exception as e:
        print(f"Failed to process documents: {e}")
