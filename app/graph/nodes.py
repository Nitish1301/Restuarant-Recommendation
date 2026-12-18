# app/graph/nodes.py

import pandas as pd
from langchain_core.prompts import ChatPromptTemplate

from app.chains.llm import get_llm
from app.chains.restaurant_chain import understand_query

from app.graph.state import RestaurantAgentState
from app.prompts.restaurant_prompts import (
    RESTAURANT_RESPONSE_PROMPT,
)

from app.rag.retriever import retrieve_restaurants

from app.tools.restaurant_tools import (
    filter_restaurants,
    rank_restaurants,
)

# ============================================================
# 1. UNDERSTAND QUERY
# ============================================================
def understand_query_node(state: RestaurantAgentState) -> dict:
    """Understand the user's query and extract structured filters."""
    query = state.get("query", "")
    result = understand_query(query)

    filters = {
        "dish": result.get("dish"),
        "cuisine": result.get("cuisine"),
        "budget": result.get("budget"),
        "location": result.get("location"),
        "availability": result.get("availability"),
    }

    print(f"[Graph] Intent: {result.get('intent')}")
    print(f"[Graph] Filters: {filters}")

    return {
        "intent": result.get("intent", "general_question"),
        "filters": filters,
    }

# ============================================================
# 2. RETRIEVE RESTAURANTS
# ============================================================
def retrieve_restaurants_node(state: RestaurantAgentState) -> dict:
    """Retrieve relevant documents from the vector store."""
    query = state.get("query", "")
    documents = retrieve_restaurants(query)

    print(f"[Graph] Retrieved documents: {len(documents)}")

    return {
        "documents": documents,
        "retrieved_documents": documents,
    }

# ============================================================
# 3. CONVERT DOCUMENTS TO RESTAURANTS
# ============================================================
def convert_documents_to_restaurants_node(state: RestaurantAgentState) -> dict:
    documents = state.get("retrieved_documents", [])

    if isinstance(documents, list) and len(documents) == 1 and isinstance(documents[0], list):
        documents = documents[0]

    restaurants = []

    for document in documents:
        if hasattr(document, "metadata"):
            metadata = document.metadata
        elif isinstance(document, dict):
            metadata = document.get("metadata", document)
        else:
            continue

        if not isinstance(metadata, dict):
            continue

        restaurant = {
            "restaurant_name": metadata.get("restaurant_name"),
            "dish": metadata.get("dish"),
            "cuisine": metadata.get("cuisine"),
            "price": metadata.get("price"),
            "rating": metadata.get("rating"),
            "distance": metadata.get("distance"),
            "availability": metadata.get("availability"),
            "description": metadata.get("description", getattr(document, "page_content", "")),
        }
        restaurants.append(restaurant)

    print(f"[Graph] Restaurants converted: {len(restaurants)}")
    return {"restaurants": restaurants}

# ============================================================
# 4. FILTER RESTAURANTS
# ============================================================
def filter_restaurants_node(state: RestaurantAgentState) -> dict:
    """Apply user filters to retrieved restaurants."""
    restaurants = state.get("restaurants", [])
    filters = state.get("filters", {})

    if not restaurants:
        return {"filtered_restaurants": []}

    restaurant_df = pd.DataFrame(restaurants)
    filtered = filter_restaurants(restaurants=restaurant_df, filters=filters)
    filtered_records = filtered.to_dict(orient="records")
    
    print(f"[Graph] After filtering: {len(filtered_records)}")
    return {"filtered_restaurants": filtered_records}

# ============================================================
# 5. RANK RESTAURANTS
# ============================================================
def rank_restaurants_node(state: RestaurantAgentState) -> dict:
    """Rank filtered restaurants by relevance."""
    filtered_restaurants = state.get("filtered_restaurants", [])
    filters = state.get("filters", {})

    print(f"[Graph] Restaurants entering ranking: {len(filtered_restaurants)}")

    if not filtered_restaurants:
        return {"ranked_restaurants": [], "restaurants": []}

    restaurant_df = pd.DataFrame(filtered_restaurants)
    ranked = rank_restaurants(restaurants=restaurant_df, filters=filters)
    ranked_records = ranked.to_dict(orient="records")
    
    print(f"[Graph] Restaurants after ranking: {len(ranked_records)}")
    return {
        "ranked_restaurants": ranked_records,
        "restaurants": ranked_records,
    }

# ============================================================
# 6. GENERATE FINAL RESPONSE
# ============================================================
def generate_response_node(state: RestaurantAgentState) -> dict:
    """Generate the final natural-language response."""
    query = state.get("query", "")
    restaurants = state.get("ranked_restaurants", state.get("restaurants", []))

    # 🛠️ FIXED: Return final_response key if no items matched filter criteria
    if not restaurants:
        return {
            "final_response": "I could not find any restaurants matching your requirements."
        }

    restaurant_context = "\n\n".join(
        [
            (
                f"Restaurant: {r.get('restaurant_name', 'Unknown')}\n"
                f"Dish: {r.get('dish', 'Unknown')}\n"
                f"Cuisine: {r.get('cuisine', 'Unknown')}\n"
                f"Price: ₹{r.get('price', 'Unknown')}\n"
                f"Rating: {r.get('rating', 'Unknown')}\n"
                f"Distance: {r.get('distance', 'Unknown')} km\n"
                f"Availability: {r.get('availability', 'Unknown')}"
            )
            for r in restaurants
        ]
    )

    prompt = ChatPromptTemplate.from_template(RESTAURANT_RESPONSE_PROMPT)
    llm = get_llm()
    chain = prompt | llm

    response = chain.invoke(
        {
            "query": query,
            "restaurant_context": restaurant_context,
        }
    )

    # 🛠️ FIXED: Return final_response key to match the state and assertion checks
    return {
        "final_response": response.content,
    }
