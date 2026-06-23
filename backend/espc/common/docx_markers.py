"""Scan a .docx for bracket fill markers like [12].

Shared by the template layer (which anchors each occurrence) and by the matrix
layer's reconciliation (which only needs the per-marker occurrence counts).

Markers are frequently split across multiple <w:r>/<w:t> runs inside one
paragraph, so we concatenate the text of each paragraph before matching. We scan
the main document plus all headers and footers; markers in the real template all
live in word/document.xml, but headers/footers are cheap to include and future
templates may differ.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_MARKER_RE = re.compile(r"\[(\d+)\]")
_PART_RE = re.compile(r"^word/(document|header\d*|footer\d*)\.xml$")


def _paragraph_text(paragraph: etree._Element) -> str:
    return "".join(node.text or "" for node in paragraph.iter(f"{{{W}}}t"))


def scan_markers(docx_path: str | Path) -> dict[int, int]:
    """Return {marker_number: occurrence_count} across the document body, headers and footers."""
    counts: dict[int, int] = {}
    with zipfile.ZipFile(docx_path) as zf:
        for name in zf.namelist():
            if not _PART_RE.match(name):
                continue
            root = etree.fromstring(zf.read(name))
            for paragraph in root.iter(f"{{{W}}}p"):
                for found in _MARKER_RE.findall(_paragraph_text(paragraph)):
                    n = int(found)
                    counts[n] = counts.get(n, 0) + 1
    return counts
