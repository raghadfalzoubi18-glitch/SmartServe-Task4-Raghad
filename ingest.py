
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer
from pypdf import PdfReader
from docx import Document

BASE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"
DB_DIR = BASE_DIR / "vector_db"

MODEL_NAME = "intfloat/multilingual-e5-small"
CHUNK_SIZE = 600
CHUNK_OVERLAP = 100


def load_documents():
    documents = []

    for file in sorted(KNOWLEDGE_DIR.iterdir()):

        if file.suffix.lower() == ".pdf":
            reader = PdfReader(file)

            for page_number, page in enumerate(reader.pages, 1):
                text = page.extract_text() or ""

                documents.append({
                    "text": text,
                    "source": file.name,
                    "section": f"Page {page_number}"
                })

        elif file.suffix.lower() in [".md", ".txt"]:
            text = file.read_text(encoding="utf-8-sig")
            section = "General"
            lines = []

            for line in text.splitlines():
                if line.startswith("#"):
                    if lines:
                        documents.append({
                            "text": "\n".join(lines),
                            "source": file.name,
                            "section": section
                        })
                    section = line.lstrip("#").strip()
                    lines = [section]
                else:
                    lines.append(line)

            if lines:
                documents.append({
                    "text": "\n".join(lines),
                    "source": file.name,
                    "section": section
                })

        elif file.suffix.lower() == ".docx":
            doc = Document(file)
            text = "\n".join(p.text for p in doc.paragraphs)

            documents.append({
                "text": text,
                "source": file.name,
                "section": "Document"
            })

    return documents


def split_text(text):
    chunks = []
    text = text.strip()
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        start = end - CHUNK_OVERLAP

    return chunks


def ingest():
    print("Loading company documents...")

    documents = load_documents()

    texts = []
    metadata = []
    ids = []

    for doc in documents:
        chunks = split_text(doc["text"])

        for chunk in chunks:
            ids.append(f"chunk_{len(ids)}")
            texts.append(chunk)

            metadata.append({
                "source": doc["source"],
                "section": doc["section"]
            })

    if not texts:
        raise ValueError("No document text found.")

    print(f"Total chunks: {len(texts)}")
    print("Loading embedding model...")

    model = SentenceTransformer(MODEL_NAME)

    embeddings = model.encode(
        ["passage: " + text for text in texts],
        normalize_embeddings=True,
        show_progress_bar=True
    ).tolist()

    client = chromadb.PersistentClient(
        path=str(DB_DIR)
    )

    if "company_knowledge" in [
        c.name if hasattr(c, "name") else c
        for c in client.list_collections()
    ]:
        client.delete_collection("company_knowledge")

    collection = client.create_collection(
        name="company_knowledge",
        metadata={"hnsw:space": "cosine"}
    )

    collection.add(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadata
    )

    print("Knowledge base created successfully!")
    print(f"Stored chunks: {collection.count()}")


if __name__ == "__main__":
    ingest()
