from app.graph.state import RestaurantAgentState

def route_by_intent(state: RestaurantAgentState) -> str:
    """
    Decide the next LangGraph execution node path based on normalized user intent.
    """
    # Extract intent string, defaulting to a fallback string if missing
    intent = state.get("intent") or "general_question"
    
    # Normalize text to guarantee safe matching strings
    normalized_intent = str(intent).strip().lower()

    if normalized_intent == "restaurant_search":
        return "retrieve"

    # Default fallback path for off-topic queries, greetings, or generic questions
    return "general_response"

if __name__ == "__main__":
    try:
        # Test Case 1: Search Intent
        restaurant_state: RestaurantAgentState = {
            "query": "Best biryani under ₹500",
            "intent": "restaurant_search",
            "filters": {},
            "retrieved_documents": [],
            "filtered_restaurants": [],
            "ranked_restaurants": [],
            "final_response": ""
        }

        # Test Case 2: General/Off-topic Intent
        general_state: RestaurantAgentState = {
            "query": "What is RAG?",
            "intent": "general_question",
            "filters": {},
            "retrieved_documents": [],
            "filtered_restaurants": [],
            "ranked_restaurants": [],
            "final_response": ""
        }

        print("--- Testing Conditional Edge Router ---")
        
        route_1 = route_by_intent(restaurant_state)
        print(f"Query 1 Target Node: -> '{route_1}'")

        route_2 = route_by_intent(general_state)
        print(f"Query 2 Target Node: -> '{route_2}'")
        
    except Exception as e:
        print(f"Router test failed: {e}")
