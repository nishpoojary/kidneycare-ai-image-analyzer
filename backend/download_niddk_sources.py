
import requests
import json
from pathlib import Path
from bs4 import BeautifulSoup
from datetime import date
from ftfy import fix_text

OUTPUT_DIR = Path("app/rag/sources")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SOURCES = [
    {
        "filename": "niddk_kidney_anatomy.txt",
        "title": "Your Kidneys and How They Work",
        "organization": "National Institute of Diabetes and Digestive and Kidney Diseases",
        "category": "normal",
        "url": "https://www.niddk.nih.gov/health-information/kidney-disease/kidneys-how-they-work"
    },
    {
        "filename": "niddk_simple_kidney_cysts.txt",
        "title": "Simple Kidney Cysts",
        "organization": "National Institute of Diabetes and Digestive and Kidney Diseases",
        "category": "cyst",
        "url": "https://www.niddk.nih.gov/health-information/kidney-disease/simple-kidney-cysts"
    }
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 KidneyCareAI Research Project"
}

EXCLUDED_LINES = {
    "Home",
    "Health Information",
    "Kidney Disease",
    "English",
    "Español",
    "On this page:",
    "Clinical Trials"
}


def download_source(source):
    print(f"\nProcessing: {source['title']}")

    response = requests.get(
        source["url"],
        headers=HEADERS,
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(
        response.content,
        "html.parser"
    )

    main = soup.find("main") or soup.find("article")

    if main is None:
        raise RuntimeError("Article content not found.")

    for element in main.select(
        "nav, footer, script, style, form, "
        "[role='navigation'], .breadcrumb"
    ):
        element.decompose()

    content = []

    for element in main.find_all(["h1", "h2", "h3", "p", "li"]):
        text = element.get_text(" ", strip=True)
        text = fix_text(text).strip()

        if not text:
            continue

        if text in EXCLUDED_LINES:
            continue

        if text not in content:
            content.append(text)

    extracted_text = "\n\n".join(content)

    if len(extracted_text) < 1000:
        raise RuntimeError("Insufficient article content.")

    file_path = OUTPUT_DIR / source["filename"]

    file_path.write_text(
        extracted_text,
        encoding="utf-8"
    )

    print("Saved:", file_path)
    print("Characters:", len(extracted_text))

    return {
        **source,
        "file": source["filename"],
        "extracted_characters": len(extracted_text),
        "retrieved_date": date.today().isoformat(),
        "encoding": "UTF-8"
    }


def main():
    manifest = []

    for source in SOURCES:
        manifest.append(download_source(source))

    manifest_path = OUTPUT_DIR / "source_manifest.json"

    manifest_path.write_text(
        json.dumps(manifest, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nAll sources downloaded and text encoding repaired.")
    print("Manifest:", manifest_path)


if __name__ == "__main__":
    main()

