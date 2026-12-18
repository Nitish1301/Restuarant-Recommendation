from pathlib import Path
from langchain_community.vectorstores import FAISS
from app.rag.documents import create_restaurant_documents
from app.rag.embeddings import get_embeddings

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Local folder where FAISS data will be stored
VECTORSTORE_PATH = BASE_DIR / "vectorstore"

def create_vectorstore() -> FAISS:
    """Create a FAISS vector store from restaurant documents."""
    documents = create_restaurant_documents()
    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(
        documents=documents,
        embedding=embeddings,
    )
    return vectorstore

def save_vectorstore(vectorstore: FAISS) -> None:
    """Save the FAISS vector store locally."""
    VECTORSTORE_PATH.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(VECTORSTORE_PATH))

def load_vectorstore() -> FAISS:
    """Load an existing local FAISS vector store safely."""
    if not (VECTORSTORE_PATH / "index.faiss").exists():
        raise FileNotFoundError(f"FAISS index not found at {VECTORSTORE_PATH}")
        
    embeddings = get_embeddings()
    
    # Safe to use here since the database is generated locally by your script
    vectorstore = FAISS.load_local(
        folder_path=str(VECTORSTORE_PATH),
        embeddings=embeddings,
        allow_dangerous_deserialization=True,
    )
    return vectorstore

# 🛠️ ADDED THIS FUNCTION TO FIX YOUR RETRIEVER IMPORT ERROR
def get_vectorstore() -> FAISS:
    """
    Get the vector store instance. Loads the existing local index 
    if available, otherwise creates and saves a new one.
    """
    if (VECTORSTORE_PATH / "index.faiss").exists():
        return load_vectorstore()
    else:
        print("No local index found. Initializing a new vector store...")
        vectorstore = create_vectorstore()
        save_vectorstore(vectorstore)
        return vectorstore

if __name__ == "__main__":
    try:
        # Reuses our new wrapper logic safely for local CLI runs
        print("Verifying restaurant vector store instance...")
        vectorstore = get_vectorstore()
        print("Vector store is ready for use!")
        print(f"Location: {VECTORSTORE_PATH}")
        
    except Exception as e:
        print(f"Vector store operation failed: {e}")
