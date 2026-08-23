from __future__ import annotations

from io import BytesIO

import fitz
import pytesseract
from PIL import Image, ImageOps


class ExtractionError(Exception):
    pass


SUPPORTED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
SUPPORTED_PDF_TYPES = {"application/pdf"}


def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        document = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:  # pragma: no cover - library specific errors
        raise ExtractionError("The PDF could not be opened.") from exc

    pages: list[str] = []
    for page_number, page in enumerate(document, start=1):
        text = page.get_text("text").strip()
        if text:
            pages.append(f"--- Page {page_number} ---\n{text}")

    document.close()

    if not pages:
        raise ExtractionError("The PDF did not contain readable text.")

    return "\n\n".join(pages)


def extract_image_text(file_bytes: bytes) -> str:
    try:
        image = Image.open(BytesIO(file_bytes))
        prepared = ImageOps.grayscale(image)
    except Exception as exc:  # pragma: no cover - pillow specific errors
        raise ExtractionError("The image file could not be processed.") from exc

    text = pytesseract.image_to_string(prepared).strip()
    if not text:
        raise ExtractionError("No readable text was found in the image.")

    return text


def extract_text(file_bytes: bytes, content_type: str) -> str:
    if content_type in SUPPORTED_PDF_TYPES:
        return extract_pdf_text(file_bytes)

    if content_type in SUPPORTED_IMAGE_TYPES:
        return extract_image_text(file_bytes)

    raise ExtractionError("Unsupported file type. Please upload a PDF, PNG, JPG, or WEBP file.")
