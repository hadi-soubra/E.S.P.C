"""Extract plain text from a PDF (for feeding scope/IGA context to the AI)."""

from __future__ import annotations

from pathlib import Path

import pdfplumber


def extract_text(path: str | Path, max_pages: int | None = None) -> str:
    """Return the PDF's text. `max_pages` caps how many pages are read (large docs)."""
    out: list[str] = []
    with pdfplumber.open(path) as pdf:
        pages = pdf.pages if max_pages is None else pdf.pages[:max_pages]
        for page in pages:
            txt = page.extract_text() or ""
            if txt.strip():
                out.append(txt)
    return "\n\n".join(out)


def section_text(path: str | Path, start_keywords: list[str], max_chars: int = 6000, max_pages: int = 40) -> str:
    """Best-effort: return text starting at the first page that mentions any start keyword,
    capped at max_chars. Used to pull the facility/overview portion of a large doc (e.g. the IGA)."""
    full = extract_text(path, max_pages=max_pages)
    low = full.lower()
    idx = min((low.find(k.lower()) for k in start_keywords if k.lower() in low), default=-1)
    if idx < 0:
        return full[:max_chars]
    return full[idx: idx + max_chars]
