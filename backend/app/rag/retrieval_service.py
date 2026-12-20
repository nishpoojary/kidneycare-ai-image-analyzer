import json
import re
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


RAG_DIR = Path(__file__).resolve().parent
EMBEDDINGS_DIR = RAG_DIR / "embeddings"

INDEX_PATH = EMBEDDINGS_DIR / "kidney_knowledge.index"
METADATA_PATH = EMBEDDINGS_DIR / "kidney_knowledge_metadata.json"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MIN_SIMILARITY = 0.30


class KidneyKnowledgeRetriever:

    def __init__(self):

        if not INDEX_PATH.exists():
            raise FileNotFoundError(
                f"FAISS index not found: {INDEX_PATH}"
            )

        if not METADATA_PATH.exists():
            raise FileNotFoundError(
                f"Metadata file not found: {METADATA_PATH}"
            )

        print("Loading FAISS index...")
        self.index = faiss.read_index(str(INDEX_PATH))

        print("Loading metadata...")
        with open(METADATA_PATH, "r", encoding="utf-8") as file:
            self.metadata = json.load(file)

        print("Loading embedding model...")
        self.model = SentenceTransformer(EMBEDDING_MODEL)

        self.category_indices = {}

        for position, item in enumerate(self.metadata):

            category = str(item.get("category", "")).lower()

            if category:
                self.category_indices.setdefault(
                    category, []
                ).append(position)

        print("Kidney knowledge retriever loaded successfully.")

    @staticmethod
    def clean_passage(text):

        text = str(text or "")
        text = re.sub(r"\s+", " ", text).strip()

        unwanted_phrases = [
            "watch a video",
            "on this page:",
            "sign up for email updates",
            "subscribe to our newsletter"
        ]

        for phrase in unwanted_phrases:
            position = text.lower().find(phrase)

            if position >= 0:
                text = text[:position].strip()

        return text

    def search(self, query, category, top_k=3):

        category = str(category).strip().lower()
        top_k = max(1, int(top_k))

        positions = self.category_indices.get(category, [])

        if not positions:
            return []

        query_vector = self.model.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True
        ).astype("float32")

        category_vectors = np.vstack([
            self.index.reconstruct(position)
            for position in positions
        ]).astype("float32")

        category_index = faiss.IndexFlatIP(
            category_vectors.shape[1]
        )

        category_index.add(category_vectors)

        search_count = min(
            max(top_k * 10, 20),
            len(positions)
        )

        scores, indices = category_index.search(
            query_vector,
            search_count
        )

        candidates = []
        seen_text = set()

        for score, local_position in zip(
            scores[0], indices[0]
        ):

            if local_position < 0:
                continue

            similarity = float(score)

            if similarity < MIN_SIMILARITY:
                continue

            metadata_position = positions[int(local_position)]
            item = self.metadata[metadata_position]

            cleaned_text = self.clean_passage(
                item.get("text", "")
            )

            if not cleaned_text:
                continue

            text_key = cleaned_text.lower()

            if text_key in seen_text:
                continue

            seen_text.add(text_key)

            source_file = item.get("source_file") or item.get("url") or item.get("title", "unknown")

            candidates.append({
                "text": cleaned_text,
                "title": item.get("title", "Unknown source"),
                "organization": item.get(
                    "organization", "Unknown organization"
                ),
                "url": item.get("url", ""),
                "source_file": source_file,
                "category": category,
                "similarity_score": similarity
            })

        results = []
        selected_sources = set()

        # First pass: select the best passage from each source.
        for candidate in candidates:

            source_key = candidate["source_file"]

            if source_key in selected_sources:
                continue

            results.append(candidate)
            selected_sources.add(source_key)

            if len(results) >= top_k:
                return results

        # Second pass: fill remaining slots with other relevant passages.
        selected_texts = {
            item["text"].lower()
            for item in results
        }

        for candidate in candidates:

            if len(results) >= top_k:
                break

            if candidate["text"].lower() in selected_texts:
                continue

            results.append(candidate)
            selected_texts.add(candidate["text"].lower())

        return results


if __name__ == "__main__":

    retriever = KidneyKnowledgeRetriever()

    test_queries = {
        "normal": "kidney structure and kidney function",
        "cyst": "simple kidney cysts and their symptoms",
        "stone": "kidney stones causes and symptoms",
        "tumor": "kidney cancer and renal cell carcinoma"
    }

    for category, query in test_queries.items():

        print(f"\n{'=' * 55}")
        print(f"CATEGORY: {category.upper()}")
        print("=" * 55)

        results = retriever.search(
            query=query,
            category=category,
            top_k=3
        )

        for index, result in enumerate(results, start=1):

            print(f"\nPassage {index}")
            print(f"Source: {result['title']}")
            print(f"Organization: {result['organization']}")
            print(f"Similarity: {result['similarity_score']:.4f}")
            print(f"Source file: {result['source_file']}")
            print(f"Text: {result['text'][:250]}")

        print(f"\nTotal passages: {len(results)}")
        print(
            "Unique sources:",
            len(set(item["source_file"] for item in results))
        )