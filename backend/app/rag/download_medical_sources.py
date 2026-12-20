import json
from pathlib import Path
from datetime import date

import requests
from bs4 import BeautifulSoup
from ftfy import fix_text


RAG_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = RAG_DIR / "sources"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MANIFEST_PATH = OUTPUT_DIR / "source_manifest.json"

SOURCES = [
    {
        "filename": "nkf_kidney_function.txt",
        "title": "Kidney Function",
        "organization": "National Kidney Foundation",
        "category": "normal",
        "url": "https://www.kidney.org/kidney-topics/kidney-function"
    },
    {
        "filename": "nkf_simple_kidney_cysts.txt",
        "title": "Simple Kidney Cysts",
        "organization": "National Kidney Foundation",
        "category": "cyst",
        "url": "https://www.kidney.org/kidney-topics/simple-kidney-cysts"
    },
    {
        "filename": "nkf_kidney_stones.txt",
        "title": "Kidney Stones",
        "organization": "National Kidney Foundation",
        "category": "stone",
        "url": "https://www.kidney.org/kidney-topics/kidney-stones"
    },
    {
        "filename": "acs_kidney_cancer.txt",
        "title": "Kidney Cancer",
        "organization": "American Cancer Society",
        "category": "tumor",
        "url": "https://www.cancer.org/cancer/types/kidney-cancer.html"
    }
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 KidneyCareAI Educational Research Project"
}


def load_existing_manifest():
    if not MANIFEST_PATH.exists():
        return []

    with MANIFEST_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def download_source(source):
    print(f"\nDownloading: {source['title']}")

    response = requests.get(
        source["url"],
        headers=HEADERS,
        timeout=45
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    main = soup.find("main") or soup.find("article")

    if main is None:
        raise RuntimeError("Main article content not found.")

    for element in main.select(
        "nav, footer, script, style, form, "
        "[role='navigation'], .breadcrumb"
    ):
        element.decompose()

    content = []

    for element in main.find_all(["h1", "h2", "h3", "p", "li"]):
        text = fix_text(element.get_text(" ", strip=True)).strip()

        if text and text not in content:
            content.append(text)

    extracted_text = "\n\n".join(content)

    if len(extracted_text) < 500:
        raise RuntimeError(
            f"Insufficient content extracted: {len(extracted_text)} characters"
        )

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
    existing_manifest = load_existing_manifest()

    manifest_by_filename = {
        item.get("filename") or item.get("file"): item
        for item in existing_manifest
    }

    successful = 0
    failed = 0

    for source in SOURCES:
        try:
            downloaded = download_source(source)

            manifest_by_filename[source["filename"]] = downloaded
            successful += 1

        except Exception as error:
            failed += 1
            print(f"FAILED: {source['title']}")
            print("Reason:", error)

    updated_manifest = list(manifest_by_filename.values())

    MANIFEST_PATH.write_text(
        json.dumps(
            updated_manifest,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\n========== DOWNLOAD SUMMARY ==========")

    for item in updated_manifest:
        print(
            item["category"],
            "|",
            item["title"],
            "|",
            item["organization"]
        )

    print("\nNew sources downloaded:", successful)
    print("Failed downloads:", failed)
    print("Total registered sources:", len(updated_manifest))
    print("Manifest:", MANIFEST_PATH)


if __name__ == "__main__":
    main()