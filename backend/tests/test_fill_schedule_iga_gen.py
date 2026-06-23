"""Tests for the schedule, IGA, and generation fill layers."""

import os

import pytest

from espc.common import paths
from espc.fill.generation import fill_generation
from espc.fill.iga import fill_iga
from espc.fill.schedule import extract_tasks, fill_schedule
from espc.matrix.registry import load_registry

pytestmark = pytest.mark.skipif(
    not (paths.SCHEDULE_PDF.exists() and paths.IGA_PDF.exists()),
    reason="samples/Schedule.pdf or IGA.pdf not present (uploaded via wizard)",
)


@pytest.fixture(scope="module")
def registry():
    return load_registry(paths.MATRIX_XLSX)


def test_schedule_tasks_extracted():
    tasks = extract_tasks(paths.SCHEDULE_PDF)
    assert len(tasks) > 40
    assert all(t.finish for t in tasks)


def test_schedule_fields(registry, tmp_path):
    values = {v.marker: v for v in fill_schedule(paths.SCHEDULE_PDF, registry, out_dir=tmp_path)}
    # every Mechanic-F field is present and flagged (candidate or awaiting confirmation)
    for marker in (9, 32, 34, 35, 40):
        assert values[marker].conflicts, f"[{marker}] should be flagged for confirmation"
    # [41] schedule image rendered
    assert values[41].kind == "image"
    assert values[41].image_path and os.path.exists(values[41].image_path)


def test_iga_flagged(registry):
    values = fill_iga(paths.IGA_PDF, registry)
    assert values[0].marker == 42
    assert values[0].needs_user_input is True
    assert any("form undecided" in c for c in values[0].conflicts)


def test_generation_without_iga(registry):
    values = {v.marker: v for v in fill_generation(registry)}  # no iga_path -> [22] falls back
    assert values[22].needs_user_input is True
    # [23] scope anchor kept blank (body regenerated separately)
    assert values[23].kind == "empty"
    assert "locked" in values[23].provenance
