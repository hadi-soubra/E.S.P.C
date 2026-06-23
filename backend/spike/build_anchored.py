"""Build the anchored base document and a human review report.

Usage:  ./.venv/bin/python -m spike.build_anchored
Outputs: out/contract.anchored.docx  and  out/anchor_review.md
"""

from collections import Counter
from pathlib import Path

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template

OUT = Path(__file__).resolve().parents[1] / "out"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    registry = load_registry(paths.MATRIX_XLSX)
    registry.reconcile(scan_markers(paths.CONTRACT_DOCX))
    res = anchor_template(paths.CONTRACT_DOCX, registry)

    (OUT / "contract.anchored.docx").write_bytes(res.docx_bytes)

    conf = Counter(o.confidence for o in res.occurrences)
    lines = ["# Anchor review report", ""]
    lines += [
        f"- Total fill points anchored: **{len(res.occurrences)}** "
        f"(HIGH {conf.get('HIGH', 0)} auto-safe, LOW {conf.get('LOW', 0)} need a look)",
        f"- Markers left un-anchored: {res.leftover_markers or 'none'}",
        "",
        "## Review these (LOW confidence): the value is embedded in a sentence, so the program",
        "kept the existing text and only added the labelled blank next to it. Confirm the value to remove.",
        "",
        "| Marker | Field | Where | Text kept (candidate value) |",
        "|---|---|---|---|",
    ]
    for o in res.review_items:
        kept = o.detected_span.replace("|", "\\|")
        lines.append(f"| [{o.marker}] | {o.title} | {o.container} | {kept} |")

    div = res.divergent_repeats()
    if div:
        lines += [
            "",
            "## Same marker, different sample text (verify the mapping is right)",
            "",
            "These markers appear in several spots with materially different existing text. The matrix",
            "treats each marker as ONE field, so all its spots will get the same filled value. Confirm",
            "that is correct (notably [2] and [29]).",
            "",
        ]
        for marker, spans in sorted(div.items()):
            uniq = sorted({" ".join(s.split()) for s in spans if s})
            lines.append(f"- **[{marker}] {registry.get(marker).title}**")
            for s in uniq:
                lines.append(f"    - {s[:120]}")

    (OUT / "anchor_review.md").write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT/'contract.anchored.docx'}")
    print(f"wrote {OUT/'anchor_review.md'}")
    print(f"HIGH={conf.get('HIGH',0)} LOW={conf.get('LOW',0)} leftover={res.leftover_markers}")


if __name__ == "__main__":
    main()
