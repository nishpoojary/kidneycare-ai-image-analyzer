
import json
import re
from pathlib import Path

RAG_DIR = Path(__file__).resolve().parent
SOURCES_DIR = RAG_DIR / "sources"

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200

BOILERPLATE_LINES = {
    "home",
    "health information",
    "kidney disease",
    "english",
    "español",
    "clinical trials"
}


def load_source_manifest():
    manifest_path = SOURCES_DIR / "source_manifest.json"

    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Source manifest not found: {manifest_path}"
        )

    with manifest_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def clean_text(text):
    text = text.replace("\ufeff", "")
    text = text.replace("\xa0", " ")
    text = text.replace("Ã±", "ñ")

    lines = []

    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()

        if not line:
            continue

        if line.lower() in BOILERPLATE_LINES:
            continue

        if line.lower().startswith("on this page:"):
            continue

        lines.append(line)

    return "\n".join(lines)


def split_sentences(text):
    paragraphs = re.split(r"\n+", text)
    sentences = []

    for paragraph in paragraphs:
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        parts = re.split(
            r'(?<=[.!?])\s+(?=[A-Z0-9“"])',
            paragraph
        )

        for part in parts:
            part = part.strip()

            if len(part) >= 25:
                sentences.append(part)

    return sentences


def split_text(text):
    sentences = split_sentences(text)

    chunks = []
    current_sentences = []
    current_length = 0

    for sentence in sentences:
        sentence_length = len(sentence)

        if (
            current_sentences
            and current_length + sentence_length > CHUNK_SIZE
        ):
            chunks.append(" ".join(current_sentences))

            overlap_sentences = []
            overlap_length = 0

            for previous in reversed(current_sentences):
                if overlap_length + len(previous) > CHUNK_OVERLAP:
                    break

                overlap_sentences.insert(0, previous)
                overlap_length += len(previous)

            current_sentences = overlap_sentences
            current_length = overlap_length

        current_sentences.append(sentence)
        current_length += sentence_length

    if current_sentences:
        chunks.append(" ".join(current_sentences))

    return chunks


def load_knowledge():
    manifest = load_source_manifest()
    documents = []

    for source in manifest:
        filename = source.get("file") or source.get("filename")
        file_path = SOURCES_DIR / filename

        if not file_path.exists():
            print(f"Skipping missing source: {filename}")
            continue

        raw_text = file_path.read_text(encoding="utf-8")
        text = clean_text(raw_text)

        if not text:
            print(f"Skipping empty source: {filename}")
            continue

        chunks = split_text(text)

        for index, chunk in enumerate(chunks):
            documents.append({
                "text": chunk,
                "category": source["category"],
                "title": source["title"],
                "organization": source["organization"],
                "url": source["url"],
                "source_file": filename,
                "chunk_id": index
            })

        print(
            f"Loaded {source['title']}: "
            f"{len(chunks)} chunks"
        )

    return documents


if __name__ == "__main__":
    knowledge = load_knowledge()

    print("\nKnowledge loader test")
    print("Total chunks:", len(knowledge))

    for document in knowledge[:3]:
        print("\nCategory:", document["category"])
        print("Title:", document["title"])
        print("Text:", document["text"][:400])
