"""
OCR Module
──────────
Extracts text from images using EasyOCR (default) or Tesseract.
"""

from __future__ import annotations

import logging
import os
from typing import List

from config import OCR_ENGINE, USE_GPU

logger = logging.getLogger(__name__)


def extract_text(image_path: str) -> str:
    """
    Run OCR on *image_path* and return the concatenated text.
    """
    if not os.path.isfile(image_path):
        logger.warning("OCR: file not found – %s", image_path)
        return ""

    if OCR_ENGINE == "tesseract":
        return _tesseract_ocr(image_path)
    return _easyocr_read(image_path)


def _easyocr_read(image_path: str) -> str:
    try:
        import easyocr  # lazy import – heavy dependency

        reader = easyocr.Reader(["en"], gpu=USE_GPU)
        results: List = reader.readtext(image_path, detail=0)
        return " ".join(results).strip()
    except ImportError:
        logger.error("easyocr is not installed. pip install easyocr")
        return ""
    except Exception as exc:
        logger.error("EasyOCR error: %s", exc)
        return ""


def _tesseract_ocr(image_path: str) -> str:
    try:
        from PIL import Image
        import pytesseract  # type: ignore

        img = Image.open(image_path)
        text: str = pytesseract.image_to_string(img)
        return text.strip()
    except ImportError:
        logger.error(
            "pytesseract / Pillow not installed. "
            "pip install pytesseract Pillow"
        )
        return ""
    except Exception as exc:
        logger.error("Tesseract error: %s", exc)
        return ""
