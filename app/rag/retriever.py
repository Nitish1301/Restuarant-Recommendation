from app.rag.vectorstore import get_vectorstore

def retrieve_restaurants(
    query: str,
    k: int = 10,
):
    """
    Retrieve relevant restaurant documents
    from the vector store.
    """
    if not query or not query.strip():
        return []

    vectorstore = get_vectorstore()

    documents = vectorstore.similarity_search(
        query,
        k=k,
    )

    print(
        f"[Retriever] Query: {query}"
    )

    print(
        f"[Retriever] Documents retrieved: "
        f"{len(documents)}"
    )

    return documents


if __name__ == "__main__":
    query = input(
        "Enter restaurant query: "
    ).strip()

    documents = retrieve_restaurants(
        query
    )

    print(
        f"\nTotal documents: {len(documents)}"
    )

    for index, document in enumerate(
        documents,
        start=1,
    ):
        print(
            f"\n--- Restaurant {index} ---"
        )

        print(
            "Metadata:",
            document.metadata,
        )

        print(
            "Content:",
            document.page_content[:300],
        )
