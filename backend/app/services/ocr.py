"""Page text extraction: PDF text layer first, vision-model transcription for scans/handwriting."""
from dataclasses import dataclass, field

import pymupdf as fitz  # PyMuPDF

from ..config import get_settings
from .llm import LLM

OCR_SYSTEM = (
    "You transcribe scanned exam answer sheets exactly as written. Never correct, complete or "
    "improve the student's work. Write equations in LaTeX. Replace unreadable words with "
    "[illegible]. Describe any drawing as [DIAGRAM: short description]. If the page is a blank "
    "sheet or an exam booklet cover/OMR/instructions page with no handwritten student answers, "
    'return {"text": "", "confidence": 1.0, "illegible_count": 0, "page_type": "cover_or_blank"}. '
    "Respond with JSON only."
)
OCR_USER = (
    'Transcribe this page. Return {"text": "<verbatim transcription>", '
    '"confidence": <0..1 your honest legibility estimate>, "illegible_count": <int>}.'
)

COVER_MARKERS = (
    "visvesvaraya technological university",
    "signature of invigilator",
    "instructions to candidates",
    "for office use only",
    "university seat number",
    "usn",
    "total marks",
    "booklet",
)


@dataclass
class PageText:
    page: int
    text: str
    confidence: float
    method: str
    flags: list[str] = field(default_factory=list)


def is_blank_page(page) -> bool:
    """Return True if a scanned page has virtually no ink pixels."""
    try:
        pix = page.get_pixmap(dpi=72, colorspace=fitz.csGRAY)
        samples = pix.samples
        if not samples:
            return True
        dark = sum(1 for b in samples if b < 180)
        return (dark / len(samples)) < 0.0015
    except Exception:
        return False


def is_cover_text(text: str) -> bool:
    """Return True if extracted PDF text looks like a booklet cover/OMR sheet without answers."""
    low = text.lower()
    hits = sum(1 for m in COVER_MARKERS if m in low)
    return hits >= 2 and len(text) < 1500


def extract_pages(path: str, llm: LLM) -> list[PageText]:
    doc = fitz.open(path)
    dpi = get_settings().ocr_dpi
    pages: list[PageText] = []
    for i, page in enumerate(doc):
        text = page.get_text("text").strip()
        if len(text) >= 40:
            if is_cover_text(text):
                pages.append(PageText(i + 1, "", 1.0, "cover_page", ["cover_page"]))
            else:
                pages.append(PageText(i + 1, text, 0.98, "text_layer"))
            continue
        if not text and is_blank_page(page):
            pages.append(PageText(i + 1, "", 1.0, "blank_page", ["blank_page"]))
            continue
        if llm.available:
            try:
                png = page.get_pixmap(dpi=dpi).tobytes("png")
                res = llm.complete_json(OCR_SYSTEM, OCR_USER, [png], max_tokens=3500)
                if res.get("page_type") == "cover_or_blank" and not str(res.get("text", "")).strip():
                    pages.append(PageText(i + 1, "", 1.0, "cover_page", ["cover_page"]))
                    continue
                conf = float(res.get("confidence", 0.5))
                ill = int(res.get("illegible_count", 0))
                conf = max(0.0, min(0.9, conf, 1 - 0.08 * ill))  # self-reported conf is optimistic
                flags = ["handwriting_ocr"] + (["illegible_regions"] if ill else [])
                pages.append(PageText(i + 1, str(res.get("text", "")), conf, "vision", flags))
            except Exception:
                pages.append(PageText(i + 1, text, 0.0, "failed", ["ocr_failed"]))
        else:
            pages.append(PageText(i + 1, text, 0.6 if text else 0.0, "none", ["no_ocr_available"]))
    return pages
