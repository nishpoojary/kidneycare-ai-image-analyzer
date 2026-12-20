import json
import numpy as np
import faiss

from pathlib import Path
from sentence_transformers import SentenceTransformer

from app.rag.knowledge_loader import load_knowledge


RAG_DIR = Path(__file__).resolve().parent
EMBEDDINGS_DIR = RAG_DIR / "embeddings"

EMBEDDINGS_DIR.mkdir(parents=True, exist_ok=True)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def main():
    print("Loading medical knowledge...")

    documents = load_knowledge()

    if not documents:
        raise RuntimeError("No medical documents were loaded.")

    texts = [document["text"] for document in documents]

    print("\nLoading embedding model...")

    model = SentenceTransformer(MODEL_NAME)

    print("Generating embeddings...")

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    embeddings = np.asarray(embeddings, dtype="float32")

    print("Embedding shape:", embeddings.shape)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    index_path = EMBEDDINGS_DIR / "kidney_knowledge.index"
    metadata_path = EMBEDDINGS_DIR / "kidney_knowledge_metadata.json"

    faiss.write_index(index, str(index_path))

    with metadata_path.open("w", encoding="utf-8") as file:
        json.dump(documents, file, indent=4, ensure_ascii=False)

    print("\nFAISS knowledge index created successfully.")
    print("Total indexed chunks:", index.ntotal)
    print("Index:", index_path)
    print("Metadata:", metadata_path)


if __name__ == "__main__":
    main()
