"""Local Ollama model factory used by the optional LangGraph RAG workflow."""

from langchain_ollama import ChatOllama
from app.config.settings import settings


def get_llm():
    """Return a local Ollama chat model; no cloud API key is needed."""
    return ChatOllama(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_MODEL,
        temperature=0,
    )


def get_json_llm():
    """Return a local Ollama model configured to produce JSON output."""
    return ChatOllama(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_MODEL,
        temperature=0,
        format="json",
    )
