"""Schedule fill layer — Mechanic F (milestone dates) + [41] schedule image.

The schedule PDF is an MS-Project export (ID / Task Name / Start / Finish). Milestone
fields are matched to tasks by keyword and resolved to the latest Finish date, then
flagged as candidates: the exact task->field mapping is an open decision, so nothing is
trusted silently. [41] is rendered to an image with poppler's pdftoppm.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pdfplumber

from espc.common.dates import to_ddmmmyy
from espc.fill.base import IMAGE, TEXT, FieldValue
from espc.matrix.registry import Mechanic, Registry

# Keyword(s) used to match tasks to each Mechanic-F field. Candidate only.
_FIELD_KEYWORDS = {
    9: ["installation"], 38: ["installation"],
    10: ["commissioning"], 37: ["commissioning"],
    11: ["operation", "reporting"],
    32: ["material submittal"], 33: ["pre-qualif", "prequalif"],
    34: ["technical submittal"], 35: ["method statement"],
    36: ["delivery", "procurement"],
    39: ["stabili"], 40: ["measurement", "m&v"],
}
_DATE_RE = re.compile(r"^\d{2}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class Task:
    id: str
    name: str
    start: str
    finish: str


def extract_tasks(pdf_path: str | Path) -> list[Task]:
    tasks: list[Task] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    if len(row) < 5:
                        continue
                    tid, name, _dur, start, finish = (str(c or "").strip() for c in row[:5])
                    if tid.isdigit() and _DATE_RE.match(finish):
                        tasks.append(Task(tid, name, start, finish))
    return tasks


def _latest(tasks: list[Task]) -> Task | None:
    def key(t: Task):
        return datetime.strptime(t.finish, "%d-%m-%y")
    return max(tasks, key=key) if tasks else None


def render_schedule_image(pdf_path: str | Path, out_dir: str | Path) -> str | None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / "schedule"
    try:
        subprocess.run(
            ["pdftoppm", "-png", "-r", "120", str(pdf_path), str(stem)],
            check=True, capture_output=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    pages = sorted(out_dir.glob("schedule-*.png"))
    return str(pages[0]) if pages else None


def fill_schedule(schedule_path: str | Path, registry: Registry, out_dir: str | Path = "out") -> list[FieldValue]:
    tasks = extract_tasks(schedule_path)
    out: list[FieldValue] = []

    for f in registry.of_mechanic(Mechanic.F):
        keywords = _FIELD_KEYWORDS.get(f.marker, [])
        matched = [t for t in tasks if any(k in t.name.lower() for k in keywords)]
        best = _latest(matched)
        if best is None:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text="", needs_user_input=True,
                                  provenance="Schedule.pdf",
                                  conflicts=("no task matched; confirm which schedule task maps here",)))
        else:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text=to_ddmmmyy(best.finish),
                                  provenance=f"Schedule task {best.id} {best.name!r} (latest finish)",
                                  conflicts=("candidate; confirm task->field mapping and date rule",)))

    # [41] Project Plan Gantt Charts -> rendered image
    for f in registry.of_mechanic(Mechanic.I):
        if f.source.image_kind == "schedule":
            img = render_schedule_image(schedule_path, out_dir)
            out.append(FieldValue(f.marker, f.semantic_key, IMAGE, image_path=img,
                                  provenance="Schedule.pdf page render",
                                  conflicts=() if img else ("pdftoppm render failed",)))
    return out
