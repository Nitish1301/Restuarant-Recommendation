from app.rag.retriever import retrieve_restaurants

def test_retrieve_restaurants():
    """Verify that the FAISS vector database initialization and retrieval loop works."""
    query = "Best biryani restaurants"
    documents = retrieve_restaurants(query)

    # Validate that a response container was returned
    assert documents is not None, "Retrieval returned a None object instead of a list."

    # Validate that the object type is a standard sequence array
    assert isinstance(documents, list), f"Expected response type to be a list, got {type(documents)}."

    # Validate that the database contains matching data and returned results
    assert len(documents) > 0, "Retrieval executed successfully but returned zero document matches."

if __name__ == "__main__":
    try:
        print("Executing local vector storage retrieval integration checks...")
        test_retrieve_restaurants()
        print("RAG retrieval test passed successfully!")
    except AssertionError as error:
        print(f"Test Execution Failed! Assertion Check Violated: {error}")
    except Exception as e:
        print(f"Test Execution Blocked! Unexpected Runtime Error: {e}")
