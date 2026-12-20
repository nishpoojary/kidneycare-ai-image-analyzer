import cv2
import numpy as np
import pytesseract
import pymupdf

from PIL import Image
from io import BytesIO


pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

OCR_CONFIG = "--oem 3 --psm 6"


def preprocess_image(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    if gray.shape[1] < 1600:
        scale = 1600 / gray.shape[1]
        gray = cv2.resize(
            gray,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC
        )

    processed = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    return processed


def extract_image_text(file_bytes):
    image_array = np.frombuffer(file_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("The uploaded image could not be opened.")

    processed = preprocess_image(image)

    text = pytesseract.image_to_string(
        processed,
        config=OCR_CONFIG
    ).strip()

    return {
        "total_pages": 1,
        "extraction_method": "OCR",
        "pages": [
            {
                "page_number": 1,
                "method": "OCR",
                "text": text
            }
        ],
        "extracted_text": text
    }


def extract_pdf_text(file_bytes):
    document = pymupdf.open(
        stream=file_bytes,
        filetype="pdf"
    )

    pages = []
    all_text = []
    methods = set()

    try:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            method = "PDF_TEXT"

            if len(text) < 30:
                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )

                image = np.frombuffer(
                    pixmap.samples,
                    dtype=np.uint8
                ).reshape(
                    pixmap.height,
                    pixmap.width,
                    pixmap.n
                )

                if pixmap.n == 4:
                    image = cv2.cvtColor(
                        image,
                        cv2.COLOR_RGBA2BGR
                    )
                else:
                    image = cv2.cvtColor(
                        image,
                        cv2.COLOR_RGB2BGR
                    )

                processed = preprocess_image(image)

                text = pytesseract.image_to_string(
                    processed,
                    config=OCR_CONFIG
                ).strip()

                method = "OCR"

            pages.append({
                "page_number": page_number,
                "method": method,
                "text": text
            })

            methods.add(method)

            if text:
                all_text.append(
                    f"Page {page_number}\n{text}"
                )

    finally:
        document.close()

    if len(methods) > 1:
        extraction_method = "MIXED"
    elif methods:
        extraction_method = next(iter(methods))
    else:
        extraction_method = "EMPTY"

    return {
        "total_pages": len(pages),
        "extraction_method": extraction_method,
        "pages": pages,
        "extracted_text": "\n\n".join(all_text)
    }


def extract_document_text(file_bytes, extension):
    if extension == ".pdf":
        return extract_pdf_text(file_bytes)

    if extension in {".jpg", ".jpeg", ".png"}:
        return extract_image_text(file_bytes)

    raise ValueError("Unsupported document format.")
