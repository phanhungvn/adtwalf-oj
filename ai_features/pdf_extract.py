"""Extract plain text from a problem PDF (digital text first, OCR fallback)."""

import logging
import os
import re

logger = logging.getLogger(__name__)

_MIN_TEXT_LEN = 50


def extract_pdf_text(pdf_path: str) -> str:
    """
    Extract text from a PDF file with pdfplumber; fall back to OCR
    (PyMuPDF renders the pages + tesseract "vie") when the PDF is scanned.

    Returns '' when nothing usable could be extracted.
    """
    if not pdf_path or not os.path.exists(pdf_path):
        return ""

    # 1) Digital text via pdfplumber
    try:
        import pdfplumber

        parts = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text(layout=False) or ""
                if t.strip():
                    parts.append(t.strip())
        text = "\n\n".join(parts)
        text = re.sub(r"\bCopy\b", "", text)
        if len(text.strip()) >= _MIN_TEXT_LEN:
            return text.strip()
    except Exception as e:
        logger.warning("pdf_extract: pdfplumber failed for %s: %s", pdf_path, e)

    # 2) OCR fallback for scanned PDFs (PyMuPDF + tesseract)
    try:
        import io

        import fitz  # PyMuPDF
        import pytesseract
        from PIL import Image

        ocr_parts = []
        with fitz.open(pdf_path) as doc:
            for i, page in enumerate(doc):
                pix = page.get_pixmap(dpi=180)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                t = pytesseract.image_to_string(img, lang="vie")
                if t and t.strip():
                    ocr_parts.append(f"--- Trang {i + 1} ---\n" + t.strip())
        return "\n\n".join(ocr_parts).strip()
    except Exception as e:
        logger.warning("pdf_extract: OCR failed for %s: %s", pdf_path, e)
        return ""
