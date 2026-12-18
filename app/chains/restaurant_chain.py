# app/chains/restaurant_chain.py

import json

from langchain_core.prompts import ChatPromptTemplate

from app.chains.llm import get_json_llm
from app.prompts.restaurant_prompts import QUERY_UNDERSTANDING_PROMPT

def understand_query(query: str) -> dict:
    """
    Understand the user's restaurant query and return
    structured information.
    """
    llm = get_json_llm()

    prompt = ChatPromptTemplate.from_template(
        QUERY_UNDERSTANDING_PROMPT
    )

    chain = prompt | llm

    response = chain.invoke(
        {
            "query": query
        }
    )

    content = response.content

    if isinstance(content, list):
        content = "".join(
            str(item) for item in content
        )

    result = json.loads(content)

    return result
