"""Optional OCR module for scanned regulatory document pages.

Gracefully handles fallback from pytesseract to PaddleOCR.
If neither library is installed or configured, marks the page as
'needs_ocr' without raising an exception.
"""

import io
import logging
from typing import Any, Tuple

logger = logging.getLogger(__name__)


def run_ocr_on_page(page: Any) -> Tuple[str, str]:
    """Run OCR on a scanned PDF page with optional library fallbacks.

    Args:
        page: A PyMuPDF fitz.Page object to extract pixmap from.

    Returns:
        A tuple of (extracted_text, page_type).
        If OCR succeeds, returns (text, 'scanned').
        If no OCR engine is available or OCR fails, returns ('', 'needs_ocr').
    """
    # 1. Attempt pytesseract
    try:
        import pytesseract  # type: ignore
        from PIL import Image

        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        ocr_text = pytesseract.image_to_string(img)
        if ocr_text and ocr_text.strip():
            return ocr_text.strip(), "scanned"
    except ImportError:
        logger.debug("pytesseract is not installed; trying PaddleOCR.")
    except Exception as exc:
        logger.warning("pytesseract OCR attempt failed: %s", exc)

    # 2. Attempt PaddleOCR
    try:
        import numpy as np  # type: ignore
        from paddleocr import PaddleOCR  # type: ignore
        from PIL import Image

        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        img_np = np.array(img)

        ocr_engine = PaddleOCR(use_angle_cls=True, lang="en")
        results = ocr_engine.ocr(img_np, cls=True)

        lines = []
        if results and results[0]:
            for line_data in results[0]:
                if len(line_data) >= 2 and len(line_data[1]) >= 1:
                    lines.append(line_data[1][0])

        ocr_text = "\n".join(lines).strip()
        if ocr_text:
            return ocr_text, "scanned"
    except ImportError:
        logger.debug("PaddleOCR is not installed.")
    except Exception as exc:
        logger.warning("PaddleOCR attempt failed: %s", exc)

    # 3. Graceful fallback when no OCR library is available
    logger.info("No OCR library available for scanned page; marking as 'needs_ocr'.")
    return "", "needs_ocr"
