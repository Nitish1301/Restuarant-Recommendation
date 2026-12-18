from typing import Any, TypedDict

class RestaurantAgentState(
    TypedDict,
    total=False,
):
    """
    Shared state for the Restaurant RAG
    LangGraph workflow.
    """
    query: str

    intent: str

    filters: dict[str, Any]

    documents: list[Any]

    retrieved_documents: list[Any]

    restaurants: list[dict[str, Any]]

    filtered_restaurants: list[dict[str, Any]]

    ranked_restaurants: list[dict[str, Any]]

    final_response: str
