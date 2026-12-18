import torch
from langchain_huggingface import HuggingFaceEmbeddings
from app.config.settings import EMBEDDING_MODEL, settings


def get_embeddings() -> HuggingFaceEmbeddings:
    """Create and return the embedding model optimized for available hardware."""
    
    # Automatically select the fastest available hardware accelerator
    if torch.cuda.is_available():
        device = "cuda"
    elif torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"
        
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": device}
    )
    
    return embeddings

if __name__ == "__main__":
    try:
        embeddings = get_embeddings()
        print("Embedding model loaded successfully!")
        print(f"Model: {EMBEDDING_MODEL}")
        
        test_text = "Best chicken biryani restaurant under 500 rupees"
        vector = embeddings.embed_query(test_text)
        
        print(f"\nTest text: {test_text}")
        print(f"Vector dimensions: {len(vector)}")
        print(f"First 10 values: {vector[:10]}")
    except Exception as e:
        print(f"Failed to generate embeddings: {e}")
