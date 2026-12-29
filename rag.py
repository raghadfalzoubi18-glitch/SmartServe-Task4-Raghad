
import chromadb
from functools import lru_cache
from sentence_transformers import SentenceTransformer
from ingest import DB_DIR, MODEL_NAME


@lru_cache(maxsize=1)
def get_model():
    return SentenceTransformer(MODEL_NAME)


def search_knowledge_base(query: str, top_k: int = 4):
    """Search company documents and return relevant sources."""


    client = chromadb.PersistentClient(
        path=str(DB_DIR)
    )

    collection = client.get_collection(
        name="company_knowledge"
    )

    if collection.count() == 0:
        return []

    model = get_model()

    query_embedding = model.encode(
        ["query: " + query],
        normalize_embeddings=True
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(max(1, top_k), collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    retrieved = []

    for text, meta, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):

        similarity = 1 - distance


        if similarity >= 0.75:
            retrieved.append({
                "text": text,
                "source": meta["source"],
                "section": meta["section"],
                "similarity": round(similarity, 4)
            })


    return retrieved


if __name__ == "__main__":
    search_knowledge_base("شو سياسة الإلغاء عندكم؟")
