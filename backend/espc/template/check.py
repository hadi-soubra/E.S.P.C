"""Template checker — validate an edited template against the matrix.

Run after editing samples/contract.docx (and Matrix.xlsx) so you can self-serve
template fixes. Reports:
  - orphan markers   : [n] in the template with no matrix rule
  - missing markers  : matrix fields with no [n] in the template
  - stuck values     : emails/phones sitting in the template with NO nearby marker
                       (they will never be replaced - add a marker or delete them)
  - low-confidence spans : in-sentence fill points to eyeball

Usage:  cd backend && ./.venv/bin/python -m espc.template.check
        ./.venv/bin/python -m espc.template.check /path/to/contract.docx /path/to/Matrix.xlsx
"""

from __future__ import annotations

import re
import sys
import zipfile
from dataclasses import dataclass, field

from lxml import etree

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_EMAIL = re.compile(r"[\w.\-]+@[\w.\-]+\.\w+")
_PHONE = re.compile(r"\+\d[\d \-]{6,}\d")
_MARKER = re.compile(r"\[(\d+)\]")
# value-like token: email, a run of 3+ digits (license/phone/year), or a date (28-Sep-23).
# Deliberately ignores enumerations like "(1)", "2)" so they are not flagged.
_VALUEISH = re.compile(r"@|\d{3}|\d{1,2}-[A-Za-z]{3}")


@dataclass
class CheckReport:
    orphan_markers: list[int] = field(default_factory=list)
    missing_markers: list[int] = field(default_factory=list)
    stuck_values: list[tuple[str, str, str]] = field(default_factory=list)  # (kind, value, context)
    uncleaned: list[tuple[int, str]] = field(default_factory=list)          # (marker, sample value before [n])
    leftover_markers: dict[int, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        # stuck_values are advisory (they may be intentional fixed text, e.g. the author's
        # own contact), so they do not fail the check - only true inconsistencies do.
        return not (self.orphan_markers or self.missing_markers
                    or self.uncleaned or self.leftover_markers)


def check_template(template_path: str, matrix_path: str) -> CheckReport:
    reg = load_registry(matrix_path)
    tpl_markers = scan_markers(template_path)
    res = anchor_template(template_path, reg)  # also validates the package re-opens

    rep = CheckReport(
        orphan_markers=sorted(set(tpl_markers) - reg.markers),
        missing_markers=sorted(reg.markers - set(tpl_markers)),
        leftover_markers=res.leftover_markers,
    )

    root = etree.fromstring(zipfile.ZipFile(template_path).read("word/document.xml"))
    for p in root.iter(W + "p"):
        text = "".join(x.text or "" for x in p.iter(W + "t"))
        markers = list(_MARKER.finditer(text))
        if not markers:
            # emails/phones with no marker on the line -> stuck (never replaced)
            for rx, kind in ((_EMAIL, "email"), (_PHONE, "phone")):
                for hit in rx.findall(text):
                    rep.stuck_values.append((kind, hit, " ".join(text.split())[:70]))
            continue
        # un-cleaned: a value-like token sits immediately before a marker (would duplicate on fill)
        for m in markers:
            toks = text[: m.start()].split()
            last = toks[-1] if toks else ""
            if last and not _MARKER.fullmatch(last) and _VALUEISH.search(last):
                rep.uncleaned.append((int(m.group(1)), last[:40]))
    return rep


def _print(rep: CheckReport) -> None:
    print("Template check\n" + "=" * 40)
    print(f"orphan markers (in template, no matrix rule): {rep.orphan_markers or 'none'}")
    print(f"missing markers (in matrix, not in template): {rep.missing_markers or 'none'}")
    print(f"markers left un-anchored (nested/odd):        {rep.leftover_markers or 'none'}")
    print(f"\nFYI - unmarked emails/phones (fixed text unless you add a marker): {len(rep.stuck_values)}")
    for kind, val, ctx in rep.stuck_values:
        print(f"  - {kind}: {val}   in: {ctx!r}")
    print(f"\nUN-CLEANED (sample value still before [n] -> would duplicate on fill): {len(rep.uncleaned)}")
    for marker, tail in rep.uncleaned:
        print(f"  - [{marker}] remove the value before it: {tail!r}")
    print("\n" + ("OK - no blocking issues" if rep.ok else "Issues above need a template/matrix fix"))


def main() -> None:
    tpl = sys.argv[1] if len(sys.argv) > 1 else str(paths.CONTRACT_DOCX)
    mtx = sys.argv[2] if len(sys.argv) > 2 else str(paths.MATRIX_XLSX)
    _print(check_template(tpl, mtx))


if __name__ == "__main__":
    main()
