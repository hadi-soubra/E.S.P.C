"""Detect the Scope-of-Works sub-sections in the template.

The "Schedule 2 - Scope of Works" section is a list of sub-sections (Project Objectives,
Project Management, Energy Audit, Procurement, T&C, ...). Each sub-section heading carries a
`w:outlineLvl` (the TOC and body text do not), which is the reliable boundary signal. A
sub-section's body is every paragraph/table between its heading and the next heading.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _qn(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _text(p: etree._Element) -> str:
    return "".join(t.text or "" for t in p.iter(_qn("t"))).strip()


def slug(title: str) -> str:
    return "scope:" + (re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "section")


def _outline_level(p: etree._Element) -> int | None:
    ppr = p.find(_qn("pPr"))
    if ppr is None:
        return None
    lvl = ppr.find(_qn("outlineLvl"))
    if lvl is None:
        return None
    val = lvl.get(_qn("val"))
    return int(val) if val and val.isdigit() else None


@dataclass
class ScopeSection:
    title: str
    level: int
    heading: etree._Element
    body: list[etree._Element] = field(default_factory=list)


def find_scope_sections(root: etree._Element) -> list[ScopeSection]:
    """Return the scope sub-sections (heading + body elements) inside Schedule 2."""
    body = root.find(_qn("body"))
    children = [c for c in body if c.tag in (_qn("p"), _qn("tbl"))]

    # locate the scope region: from the [23] marker (or "Schedule 2") to the next "Schedule N" heading
    start = None
    for i, c in enumerate(children):
        if c.tag == _qn("p") and ("[23]" in _text(c) or _text(c).lower().startswith("schedule 2")):
            start = i
            break
    if start is None:
        return []
    end = len(children)
    for j in range(start + 1, len(children)):
        c = children[j]
        if c.tag != _qn("p"):
            continue
        t = _text(c).lower()
        m = re.match(r"schedule\s+(\d+)\b", t)
        if m and int(m.group(1)) > 2 and len(t) < 80:  # the next Schedule heading ends Schedule 2
            end = j
            break

    sections: list[ScopeSection] = []
    current: ScopeSection | None = None
    for c in children[start:end]:
        if c.tag == _qn("p") and _outline_level(c) is not None and _text(c):
            current = ScopeSection(title=_text(c), level=_outline_level(c), heading=c)
            sections.append(current)
        elif current is not None:
            current.body.append(c)
    return sections
