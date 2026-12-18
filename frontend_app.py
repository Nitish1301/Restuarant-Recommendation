import streamlit as st
from app.graph.workflow import create_workflow

# --------------------------------------------------
# Page Configuration
# --------------------------------------------------
st.set_page_config(
    page_title="Restaurant Recommendation AI",
    page_icon="🍽️",
    layout="centered",
)

# --------------------------------------------------
# Application Title
# --------------------------------------------------
st.title("🍽️ Restaurant Recommendation AI")
st.write(
    "Find restaurants using natural-language queries "
    "powered by RAG, LangGraph, and a local Ollama model."
)

# --------------------------------------------------
# Create LangGraph Workflow
# --------------------------------------------------
@st.cache_resource
def load_workflow():
    """
    Create the LangGraph workflow once
    and reuse it across Streamlit interactions.
    """
    return create_workflow()

workflow = load_workflow()

# --------------------------------------------------
# User Input
# --------------------------------------------------
query = st.text_input(
    "Ask for a restaurant recommendation",
    placeholder="Example: Best biryani restaurants under ₹500",
)

# --------------------------------------------------
# Search Button
# --------------------------------------------------
if st.button(
    "🔍 Find Restaurants",
    type="primary",
):
    if not query.strip():
        st.warning("Please enter a restaurant query.")
    else:
        with st.spinner("Finding the best restaurants..."):
            try:
                # Fire input payload down to your unified state graph orchestrator
                result = workflow.invoke({"query": query})

                # Extract intent class
                intent = result.get("intent", "unknown")

                # ----------------------------------
                # Route: Restaurant Search Logic
                # ----------------------------------
                if intent == "restaurant_search":
                    st.subheader("🔎 Search Information")
                    filters = result.get("filters", {})
                    st.json(filters)

                    ranked_restaurants = result.get("ranked_restaurants", [])

                    if ranked_restaurants:
                        st.subheader("🍽️ Recommended Restaurants")

                        # Slice to show only the top 3 ranked records
                        for index, restaurant in enumerate(ranked_restaurants[:3], start=1):
                            
                            # Handle both Pydantic/LangChain Documents and dict types defensively
                            if hasattr(restaurant, "metadata"):
                                meta = restaurant.metadata
                            elif isinstance(restaurant, dict):
                                meta = restaurant
                            else:
                                meta = {}

                            st.markdown(f"### {index}. {meta.get('restaurant_name', 'Unknown')}")

                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.write(f"💰 Price: ₹{meta.get('price', 'N/A')}")
                            with col2:
                                st.write(f"⭐ Rating: {meta.get('rating', 'N/A')}")
                            with col3:
                                st.write(f"📍 Distance: {meta.get('distance', 'N/A')} km")

                            st.write(f"🍛 **Dish:** {meta.get('dish', 'N/A')}")
                            st.write(f"🍽️ **Cuisine:** {meta.get('cuisine', 'N/A')}")
                            st.write(f"📌 **Availability:** {meta.get('availability', 'N/A')}")
                            
                            desc = meta.get("description") or meta.get("page_content", "")
                            if desc:
                                st.caption(f"📝 {desc}")
                                
                            st.divider()
                    else:
                        st.info("No matching restaurants were found matching your constraints.")

                # ----------------------------------
                # Route: General QA Fallback Block
                # ----------------------------------
                else:
                    st.subheader("🤖 AI Response")
                    st.write(result.get("final_response", "No response generated."))

                # ----------------------------------
                # Final System AI Synthesis Paragraph
                # ----------------------------------
                if intent == "restaurant_search" and ranked_restaurants:
                    st.subheader("🤖 AI Recommendation Synthesis")
                    st.write(result.get("final_response", "No response summary generated."))

            except Exception as error:
                st.error("Something went wrong while processing your request.")
                st.exception(error)
