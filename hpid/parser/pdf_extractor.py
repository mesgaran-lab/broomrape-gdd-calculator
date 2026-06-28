"""
PDF text extractor.

Strategy (in order):
1. Docling  – best structured extraction, handles tables
2. pdfplumber – fast, accurate for text-layer PDFs
3. PyPDF2 – fallback for simple text extraction
4. OCR (pytesseract via pdf2image) – scanned/image PDFs
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_MIN_TEXT_CHARS = 200  # below this threshold → fall back to OCR


def extract_text(pdf_path: Path) -> str:
    """Return all text content from a PDF file."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    text = _try_docling(path)
    if text and len(text.strip()) >= _MIN_TEXT_CHARS:
        return text

    text = _try_pdfplumber(path)
    if text and len(text.strip()) >= _MIN_TEXT_CHARS:
        return text

    text = _try_pypdf2(path)
    if text and len(text.strip()) >= _MIN_TEXT_CHARS:
        return text

    logger.info("Falling back to OCR for %s", path.name)
    return _try_ocr(path)


def extract_pages(pdf_path: Path) -> list[str]:
    """Return a list of strings, one per page."""
    path = Path(pdf_path)
    pages: list[str] = []

    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                pages.append(text)
        if any(len(p.strip()) > 50 for p in pages):
            return pages
    except Exception as exc:
        logger.debug("pdfplumber per-page failed: %s", exc)

    # OCR each page
    try:
        from pdf2image import convert_from_path
        import pytesseract
        images = convert_from_path(path, dpi=200)
        for img in images:
            pages.append(pytesseract.image_to_string(img))
        return pages
    except Exception as exc:
        logger.warning("OCR per-page failed: %s", exc)
        return [extract_text(path)]


# ── Extractor implementations ──────────────────────────────────────────────

def _try_docling(path: Path) -> Optional[str]:
    try:
        from docling.document_converter import DocumentConverter
        converter = DocumentConverter()
        result = converter.convert(str(path))
        return result.document.export_to_markdown()
    except ImportError:
        logger.debug("docling not available")
        return None
    except Exception as exc:
        logger.debug("docling failed on %s: %s", path.name, exc)
        return None


def _try_pdfplumber(path: Path) -> Optional[str]:
    try:
        import pdfplumber
        parts = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    parts.append(text)
                # Also extract tables as TSV
                for table in page.extract_tables():
                    for row in table:
                        parts.append("\t".join(str(c or "") for c in row))
        return "\n".join(parts)
    except Exception as exc:
        logger.debug("pdfplumber failed: %s", exc)
        return None


def _try_pypdf2(path: Path) -> Optional[str]:
    try:
        import PyPDF2
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            return "\n".join(
                (page.extract_text() or "") for page in reader.pages
            )
    except Exception as exc:
        logger.debug("PyPDF2 failed: %s", exc)
        return None


def _try_ocr(path: Path) -> str:
    try:
        from pdf2image import convert_from_path
        import pytesseract
        from PIL import Image

        images = convert_from_path(path, dpi=200)
        parts = []
        for img in images:
            text = pytesseract.image_to_string(img, config="--oem 3 --psm 6")
            parts.append(text)
        return "\n".join(parts)
    except Exception as exc:
        logger.error("OCR failed for %s: %s", path.name, exc)
        return ""
