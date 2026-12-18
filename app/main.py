from app.graph.workflow import create_workflow

def main():
    """
    Start the interactive chat interface loop for the Restaurant RAG Agent.
    """
    print("\n" + "=" * 60)
    print("               RESTAURANT RAG AGENT")
    print("=" * 60)

    print("\nAsk me for restaurant recommendations, budgets, or general queries.")
    print("Type 'exit' or 'quit' to stop the application.\n")

    # Compile the LangGraph state machine application graph
    try:
        app = create_workflow()
    except Exception as e:
        print(f"❌ Failed to compile LangGraph workflow structure: {e}")
        return

    # Continuous conversational evaluation loop
    while True:
        try:
            # Capture user interaction
            query = input("You: ").strip()

            # Session exit termination hook
            if query.lower() in ["exit", "quit"]:
                print("\nRestaurant RAG Agent stopped. Goodbye!")
                break

            # Catch accidental empty entries before passing to graph state
            if not query:
                print("\nPlease enter a question.\n")
                continue

            # Push context state dictionary down into the LangGraph framework runtime
            result = app.invoke({"query": query})

            # Display system status parameters
            print(f"\n[System Log] Detected Intent: {result.get('intent', 'UNKNOWN')}")

            if result.get("intent") == "restaurant_search":
                print(f"[System Log] Extracted Filters: {result.get('filters', {})}")

            # Extract and display the finalized natural language text generation blocks
            print("\nAI:")
            print(result.get("final_response", "Sorry, I could not generate a response for this state."))
            print("\n" + "-" * 60 + "\n")

        # Capture individual request level anomalies safely without killing the main chat session
        except Exception as error:
            print("\n❌ Error while processing your request:")
            print(error)
            print("\n" + "-" * 60 + "\n")

if __name__ == "__main__":
    main()
