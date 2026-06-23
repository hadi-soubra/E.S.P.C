"""Matrix layer — parse Matrix.xlsx into the field registry.

The registry is the single, validated, machine-readable description of the 76
contract fields: one FieldSpec per bracket marker, carrying its title, its fill
mechanic (A-J), and a typed SourceSpec describing where its value comes from.

See Documents/Roadmap/matrix_README.md for the contract this implements.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

import openpyxl

from espc.common.errors import MatrixError

# Markers that exist in neither matrix nor template (numbering drift between drafts).
KNOWN_MISSING_MARKERS = frozenset({18, 19, 20})

# Stakeholder name-dropdown trigger markers and the dependent attribute markers they drive.
_STAKEHOLDER_TRIGGERS = {
    46: range(47, 51),  # Employer's Project Director: [47] title .. [50] email
    54: range(55, 59),  # ESP's Representative:        [55] title .. [58] email
}

# Locked decision (this session): the Stakeholders sheet has a single Phone column,
# mapped to Mobile. Office Phone is typed by the user instead of read from the sheet.
_OFFICE_PHONE_OVERRIDE = frozenset({48, 56})

# Data quirk: cell A19 ([22]) holds the long sample plant-description prose instead of
# a title. Give it a clean side-panel title; the prose is preserved in source_raw.
_CANONICAL_TITLE = {22: "Plant/Premise Description"}


class Mechanic(Enum):
    A = "A"  # LoA text lookup
    B = "B"  # LoA tables
    C = "C"  # Annex exact named cell
    D = "D"  # Annex cell range -> editable table
    E = "E"  # Derived / calculated
    F = "F"  # Schedule PDF date lookup
    G = "G"  # Stakeholders name-triggered row lookup
    H = "H"  # User input
    I = "I"  # Image / screenshot
    J = "J"  # Generated / special (AI, IGA, filename, scope)
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SourceSpec:
    kind: str  # see Documents/Roadmap/matrix_README.md section 5
    sheet: str | None = None
    cell: str | None = None
    cell_range: str | None = None
    cleanup: dict | None = None
    formula: str | None = None
    deps: tuple[int, ...] = ()
    attribute: str | None = None
    trigger_marker: int | None = None
    image_kind: str | None = None
    group: str | None = None


@dataclass(frozen=True)
class FieldSpec:
    marker: int
    semantic_key: str
    title: str
    mechanic: Mechanic
    source: SourceSpec
    source_raw: str
    locked: bool = False
    repeats: bool = False
    occurrences: int = 0
    notes: tuple[str, ...] = ()


@dataclass
class ReconcileReport:
    missing_in_template: list[int] = field(default_factory=list)  # matrix markers absent from template
    orphan_in_template: list[int] = field(default_factory=list)   # template markers with no matrix rule
    repeated_markers: dict[int, int] = field(default_factory=dict)  # marker -> occurrence count (>1)

    @property
    def ok(self) -> bool:
        return not self.missing_in_template and not self.orphan_in_template


# --------------------------------------------------------------------------- #
# parsing helpers
# --------------------------------------------------------------------------- #

_MARKER_CELL_RE = re.compile(r"^\[(\d+)\]$")
_DERIVED_RE = re.compile(r"^\[\d+\](\s*[/*+\-]\s*\[\d+\])*$")
_SHEET_RE = re.compile(r'Sheet\s*"([^"]+)"')
_RANGE_RE = re.compile(r"Cells?\s+([A-Z]+\d+)\s*:\s*([A-Z]+\d+)")
_CELL_RE = re.compile(r"Cells?\s+([A-Z]+\d+)\b")
_DROP_COLS_RE = re.compile(r"remove\s+columns?\s+([A-Z](?:\s*&\s*[A-Z])*)", re.IGNORECASE)
_INT_RE = re.compile(r"\d+")


def _norm(text: str | None) -> str:
    """Collapse tabs/newlines/repeated spaces; keep the text otherwise (no typo fixing)."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
    return slug or "field"


def _classify(marker: int, title: str, raw: str) -> tuple[Mechanic, SourceSpec, list[str], bool]:
    """Return (mechanic, source, notes, locked) for one matrix row."""
    notes: list[str] = []
    s = _norm(raw)
    sl = s.lower()
    tl = title.lower()

    # E - derived (source is only marker refs + operators)
    if _DERIVED_RE.match(s):
        deps = tuple(int(n) for n in _INT_RE.findall(s))
        return Mechanic.E, SourceSpec(kind="derived", formula=s, deps=deps), notes, False

    # J - generated / special
    if "ai output" in sl:
        return Mechanic.J, SourceSpec(kind="ai"), notes, False
    if sl.startswith("must") and "stay as is" in sl:
        return Mechanic.J, SourceSpec(kind="scope"), notes, True
    if "file name" in sl:  # "File Name" and "IGA File Name" -> user-typed file names
        return Mechanic.J, SourceSpec(kind="filename"), notes, False
    if sl == "current date":  # generated: the date the contract is produced
        return Mechanic.J, SourceSpec(kind="current_date"), notes, False
    if sl == "iga":
        return Mechanic.J, SourceSpec(kind="iga"), notes, False

    # B / A - Letter of Award
    if "table from loa" in sl:
        return Mechanic.B, SourceSpec(kind="loa_table"), notes, False
    if sl == "loa":
        return Mechanic.A, SourceSpec(kind="loa_text"), notes, False

    # C / D - Annex 5
    if sl.startswith("annex"):
        sheet_m = _SHEET_RE.search(s)
        sheet = sheet_m.group(1) if sheet_m else None
        range_m = _RANGE_RE.search(s)
        if range_m:
            cleanup: dict = {}
            if "remove empty row" in sl:
                cleanup["remove_empty_rows"] = True
            cols_m = _DROP_COLS_RE.search(s)
            if cols_m:
                cleanup["drop_columns"] = [c.strip() for c in cols_m.group(1).split("&")]
            return (
                Mechanic.D,
                SourceSpec(
                    kind="annex_range",
                    sheet=sheet,
                    cell_range=f"{range_m.group(1)}:{range_m.group(2)}",
                    cleanup=cleanup or None,
                ),
                notes,
                False,
            )
        cell_m = _CELL_RE.search(s)
        if cell_m:
            return Mechanic.C, SourceSpec(kind="annex_cell", sheet=sheet, cell=cell_m.group(1)), notes, False
        notes.append("Annex source missing a cell/range token")
        return Mechanic.C, SourceSpec(kind="annex_cell", sheet=sheet), notes, False

    # I - image / screenshot
    if "screenshots from" in sl:
        if "communication" in sl:
            return Mechanic.I, SourceSpec(kind="image", image_kind="comm"), notes, False
        if "stakeholders" in sl:
            group = (
                "employer" if "employer" in tl
                else "consultant" if "consultant" in tl
                else "esp" if "esp" in tl
                else None
            )
            return Mechanic.I, SourceSpec(kind="image", image_kind="stakeholders", group=group), notes, False
        return Mechanic.I, SourceSpec(kind="image"), notes, False

    # G - stakeholders name-triggered row lookup
    if "stakeholders excel sheet" in sl:
        attribute = (
            "title" if "title" in tl
            else "office_phone" if "office phone" in tl
            else "mobile_phone" if "mobile phone" in tl
            else "email" if "email" in tl
            else None
        )
        trigger = next((t for t, deps in _STAKEHOLDER_TRIGGERS.items() if marker in deps), None)
        return (
            Mechanic.G,
            SourceSpec(kind="stakeholders_lookup", attribute=attribute, trigger_marker=trigger),
            notes,
            False,
        )

    # F - schedule (dates), unless the title says it is the Gantt-chart image
    if sl == "schedule":
        if "gant" in tl or "chart" in tl:
            return Mechanic.I, SourceSpec(kind="image", image_kind="schedule"), notes, False
        return Mechanic.F, SourceSpec(kind="schedule_date"), notes, False

    # H - user input
    if "input by user" in sl or "inputted by user" in sl:
        return Mechanic.H, SourceSpec(kind="user_input"), notes, False

    notes.append(f"unrecognized source: {s!r}")
    return Mechanic.UNKNOWN, SourceSpec(kind="unknown"), notes, False


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #


class Registry:
    """The field registry: lookup by marker number or by semantic key."""

    def __init__(self, fields: list[FieldSpec]):
        self._by_marker: dict[int, FieldSpec] = {}
        self._by_key: dict[str, FieldSpec] = {}
        for f in fields:
            if f.marker in self._by_marker:
                raise MatrixError(f"duplicate marker [{f.marker}] in matrix")
            self._by_marker[f.marker] = f
            self._by_key[f.semantic_key] = f

    def __len__(self) -> int:
        return len(self._by_marker)

    def __iter__(self):
        return iter(self._by_marker.values())

    @property
    def markers(self) -> set[int]:
        return set(self._by_marker)

    def get(self, marker: int) -> FieldSpec:
        return self._by_marker[marker]

    def by_key(self, semantic_key: str) -> FieldSpec:
        return self._by_key[semantic_key]

    def of_mechanic(self, mechanic: Mechanic) -> list[FieldSpec]:
        return [f for f in self if f.mechanic is mechanic]

    def reconcile(self, template_markers: dict[int, int]) -> ReconcileReport:
        """Compare the registry against the template's {marker: count} map.

        Fills repeats/occurrences on each FieldSpec (in place via replacement) and
        returns a report of any set-level disagreement. Per-occurrence content
        conflicts (e.g. [2] reused as an address) are detected in the template layer.
        """
        reg = self.markers
        tpl = set(template_markers)
        report = ReconcileReport(
            missing_in_template=sorted(reg - tpl),
            orphan_in_template=sorted(tpl - reg),
            repeated_markers={m: c for m, c in sorted(template_markers.items()) if c > 1},
        )
        for marker, count in template_markers.items():
            if marker in self._by_marker:
                updated = replace(self._by_marker[marker], occurrences=count, repeats=count > 1)
                self._by_marker[marker] = updated
                self._by_key[updated.semantic_key] = updated
        return report


def load_registry(matrix_path: str | Path) -> Registry:
    """Parse Matrix.xlsx Sheet1 into a Registry of FieldSpecs."""
    wb = openpyxl.load_workbook(matrix_path, read_only=True, data_only=True)
    if "Sheet1" not in wb.sheetnames:
        raise MatrixError("Matrix.xlsx has no 'Sheet1'")
    ws = wb["Sheet1"]

    fields: list[FieldSpec] = []
    used_keys: set[str] = set()
    for row in ws.iter_rows(values_only=True):
        title_raw = row[0] if len(row) > 0 else None
        marker_raw = row[1] if len(row) > 1 else None
        source_raw = row[2] if len(row) > 2 else None

        marker_text = _norm(marker_raw)
        if not marker_text:
            continue  # spacer row
        m = _MARKER_CELL_RE.match(marker_text)
        if not m:
            raise MatrixError(f"unparseable marker cell {marker_text!r}")
        marker = int(m.group(1))

        title = _CANONICAL_TITLE.get(marker, _norm(title_raw))
        mechanic, source, notes, locked = _classify(marker, title, _norm(source_raw))

        # Locked override: office phone is user input, not a sheet read.
        if marker in _OFFICE_PHONE_OVERRIDE:
            mechanic = Mechanic.H
            source = SourceSpec(kind="user_input")
            notes = [*notes, "office phone overridden to user input (sheet has a single Phone column)"]

        key = _slugify(title)
        if key in used_keys:
            key = f"{key}_{marker}"
        used_keys.add(key)

        fields.append(
            FieldSpec(
                marker=marker,
                semantic_key=key,
                title=title,
                mechanic=mechanic,
                source=source,
                source_raw=_norm(source_raw),
                locked=locked,
                notes=tuple(notes),
            )
        )

    wb.close()
    if not fields:
        raise MatrixError("matrix produced zero fields")
    return Registry(fields)
