"""Common value model produced by every fill layer.

Each fill layer reads its source document(s) and returns a list of FieldValue,
keyed by marker / semantic_key, that the assembly layer writes into the anchored
content controls (fanning out across all occurrences sharing a tag).
"""

from __future__ import annotations

from dataclasses import dataclass

# kind values
TEXT = "text"
TABLE = "table"
IMAGE = "image"
EMPTY = "empty"
USER_INPUT = "user_input"


@dataclass(frozen=True)
class FieldValue:
    marker: int
    semantic_key: str
    kind: str                                   # one of the constants above
    text: str | None = None                     # TEXT
    table: tuple[tuple[str, ...], ...] | None = None   # TABLE (rows of formatted cells)
    image_path: str | None = None               # IMAGE (rendered later)
    provenance: str = ""                         # where the value came from (audit)
    conflicts: tuple[str, ...] = ()              # surfaced conflicts (matrix vs document)
    needs_user_input: bool = False               # H fields the wizard must collect
