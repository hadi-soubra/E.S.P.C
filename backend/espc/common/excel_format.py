"""Render an Excel cached value to a display string using its number format.

openpyxl exposes the cached value and the format string but does not render it.
We handle the formats that actually appear in the Annex workbook: accounting /
thousands (`#,##0`), fixed decimals (`0.0`), and percent (`0%`, `0.0%`).
"""

from __future__ import annotations

import re

_DECIMALS_RE = re.compile(r"\.([0#]+)")


def _decimals(fmt: str) -> int:
    m = _DECIMALS_RE.search(fmt)
    return len(m.group(1)) if m else 0


def format_excel(value, number_format: str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, (int, float)):
        return str(value)

    fmt = number_format or "General"
    dec = _decimals(fmt)

    if "%" in fmt:
        return f"{value * 100:.{dec}f}%"
    if "," in fmt:  # thousands / accounting
        return f"{value:,.{dec}f}"
    if dec:
        return f"{value:.{dec}f}"
    if float(value).is_integer():
        return str(int(round(value)))
    return f"{value:g}"
