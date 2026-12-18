from app.graph.workflow import create_workflow

def test_restaurant_search_workflow():
    """Verify the state data shape when executing a restaurant search query route."""
    app = create_workflow()
    
    result = app.invoke(
        {"query": "Show me biryani under ₹500"}
    )

    # Validate that the intent was extracted accurately by the LLM node
    assert result.get("intent") == "restaurant_search", f"Expected intent 'restaurant_search', got '{result.get('intent')}'"

    # Enforce contract shapes to verify all sequential nodes modified state properly
    assert "filters" in result, "Missing 'filters' from the final state dictionary."
    assert "retrieved_documents" in result, "Missing 'retrieved_documents' from the final state dictionary."
    assert "filtered_restaurants" in result, "Missing 'filtered_restaurants' from the final state dictionary."
    assert "ranked_restaurants" in result, "Missing 'ranked_restaurants' from the final state dictionary."
    assert "final_response" in result, "Missing 'final_response' from the final state dictionary."

def test_general_question_workflow():
    """Verify the state data shape when executing a general/off-topic query route."""
    app = create_workflow()
    
    result = app.invoke(
        {"query": "What is RAG?"}
    )

    # Validate that the router shifted the query away from data retrieval paths
    assert result.get("intent") == "general_question", f"Expected intent 'general_question', got '{result.get('intent')}'"
    assert "final_response" in result, "Missing 'final_response' from the off-topic final state dictionary."

if __name__ == "__main__":
    try:
        print("Executing End-to-End Workflow Integration Assertions...")
        print("-" * 60)
        
        test_restaurant_search_workflow()
        print("✓ Restaurant search workflow test passed successfully!")

        test_general_question_workflow()
        print("✓ General question workflow test passed successfully!")
        
        print("-" * 60)
        print("All LangGraph state pipeline integration tests passed!")
        
    except AssertionError as error:
        print(f"\n❌ Test Failed! Structural Assertion Violated:\n{error}")
    except Exception as e:
        print(f"\n❌ Test Blocked! Unexpected Runtime Pipeline Crash:\n{e}")
