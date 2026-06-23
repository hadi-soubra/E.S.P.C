"""Normalize dates to the contract's standard display format: dd-mmm-yy (e.g. 23-Jun-26)."""

from __future__ import annotations

from datetime import date, datetime

DISPLAY = "%d-%b-%y"  # 23-Jun-26

# Input formats we accept from the various sources (schedule dd-mm-yy, LoA "03-June-2026", ISO, ...).
_FORMATS = (
    "%d-%m-%y", "%d-%m-%Y",
    "%d-%b-%y", "%d-%b-%Y",
    "%d-%B-%y", "%d-%B-%Y",
    "%Y-%m-%d",
    "%d/%m/%y", "%d/%m/%Y",
    "%d %b %Y", "%d %B %Y",
    "%b %d %Y", "%B %d %Y", "%b %d, %Y", "%B %d, %Y",
)


def to_ddmmmyy(value) -> str:
    """Parse a date in a known format and return it as dd-mmm-yy; unparseable input is returned as-is."""
    if value is None or value == "":
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime(DISPLAY)
    s = str(value).strip()
    for fmt in _FORMATS:
        try:
            return datetime.strptime(s, fmt).strftime(DISPLAY)
        except ValueError:
            continue
    return s


def today_ddmmmyy() -> str:
    """Today's date as dd-mmm-yy — used for the generated 'Current Date' field."""
    return datetime.now().strftime(DISPLAY)
