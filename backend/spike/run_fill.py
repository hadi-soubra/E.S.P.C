"""Run every fill sub-layer over the sample sources and report field coverage.

Usage: ./.venv/bin/python -m spike.run_fill
"""

from collections import Counter

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.fill import (
    fill_annex,
    fill_generation,
    fill_iga,
    fill_loa,
    fill_schedule,
    fill_stakeholders,
    fill_userinput,
)
from espc.matrix.registry import load_registry


def main() -> None:
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))

    values = []
    values += fill_annex(paths.ANNEX_XLSX, reg)
    values += fill_loa(paths.LOA_DOCX, reg)
    values += fill_stakeholders(paths.STAKEHOLDERS_XLSX, reg, employer_director="Hani Al Ghoul")
    values += fill_userinput(reg, uploaded_filename="LoA.docx")
    values += fill_schedule(paths.SCHEDULE_PDF, reg)
    values += fill_iga(paths.IGA_PDF, reg)
    values += fill_generation(reg)

    by_marker = {v.marker: v for v in values}
    covered = sorted(by_marker)
    expected = reg.markers

    resolved = [m for m, v in by_marker.items()
                if not v.needs_user_input and not v.conflicts and (v.text or v.table or v.image_path)]
    needs_user = [m for m, v in by_marker.items() if v.needs_user_input]
    flagged = [m for m, v in by_marker.items() if v.conflicts and not v.needs_user_input]

    print(f"fields produced: {len(by_marker)} / {len(expected)} markers in registry")
    print(f"  resolved cleanly:        {len(resolved)}")
    print(f"  needs user input:        {len(needs_user)}  {needs_user}")
    print(f"  candidate (flagged):     {len(flagged)}  {flagged}")
    missing = sorted(expected - set(covered))
    print(f"  not produced by any layer: {missing or 'none'}")
    print(f"  by kind: {dict(Counter(v.kind for v in by_marker.values()))}")


if __name__ == "__main__":
    main()
