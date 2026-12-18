import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings:
    """Local-only settings. No API keys or environment file are required."""
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    EMBEDDING_MODEL: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )


settings = Settings()
OLLAMA_BASE_URL = settings.OLLAMA_BASE_URL
OLLAMA_MODEL = settings.OLLAMA_MODEL
EMBEDDING_MODEL = settings.EMBEDDING_MODEL


if __name__ == "__main__":
    print("Settings loaded successfully")
    print(f"Project directory: {BASE_DIR}")
    print(f"Local LLM endpoint: {settings.OLLAMA_BASE_URL}")
    print(f"Local LLM model: {settings.OLLAMA_MODEL}")
    print(f"Embedding model: {settings.EMBEDDING_MODEL}")
