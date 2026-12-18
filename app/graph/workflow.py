from langgraph.graph import StateGraph, START, END

from app.graph.state import RestaurantAgentState

from app.graph.nodes import (
    understand_query_node,
    retrieve_restaurants_node,
    convert_documents_to_restaurants_node,
    filter_restaurants_node,
    rank_restaurants_node,
    generate_response_node,
)


def create_workflow():

    workflow = StateGraph(RestaurantAgentState)

    # ========================================================
    # ADD NODES
    # ========================================================

    workflow.add_node(
        "understand_query",
        understand_query_node
    )

    workflow.add_node(
        "retrieve_restaurants",
        retrieve_restaurants_node
    )

    workflow.add_node(
        "convert_documents_to_restaurants",
        convert_documents_to_restaurants_node
    )

    workflow.add_node(
        "filter_restaurants",
        filter_restaurants_node
    )

    workflow.add_node(
        "rank_restaurants",
        rank_restaurants_node
    )

    workflow.add_node(
        "generate_response",
        generate_response_node
    )

    # ========================================================
    # EDGES
    # ========================================================

    workflow.add_edge(
        START,
        "understand_query"
    )

    workflow.add_edge(
        "understand_query",
        "retrieve_restaurants"
    )

    # IMPORTANT:
    # Retrieved LangChain Documents must first be converted
    # into restaurant dictionaries.
    workflow.add_edge(
        "retrieve_restaurants",
        "convert_documents_to_restaurants"
    )

    workflow.add_edge(
        "convert_documents_to_restaurants",
        "filter_restaurants"
    )

    workflow.add_edge(
        "filter_restaurants",
        "rank_restaurants"
    )

    workflow.add_edge(
        "rank_restaurants",
        "generate_response"
    )

    workflow.add_edge(
        "generate_response",
        END
    )

    # ========================================================
    # COMPILE
    # ========================================================

    return workflow.compile()