"""Tests for the LoA fill layer against the real LoA.docx."""

import pytest

from espc.common import paths
from espc.fill.loa import fill_loa
from espc.matrix.registry import load_registry

pytestmark = pytest.mark.skipif(not paths.LOA_DOCX.exists(), reason="samples/LoA.docx not present (uploaded via wizard)")


@pytest.fixture(scope="module")
def values():
    reg = load_registry(paths.MATRIX_XLSX)
    return {v.marker: v for v in fill_loa(paths.LOA_DOCX, reg)}


def test_party_names_extracted(values):
    assert values[1].text == "Emicool Plus Cooling Co. LLC"
    assert values[2].text == "SIEMENS INDUSTRIAL LLC"
    assert values[1].conflicts == ()
    assert values[2].conflicts == ()


def test_plant_name(values):
    assert "DCP" in values[21].text


def test_static_records_surfaced_not_guessed(values):
    for marker in (24, 25, 26, 27, 28, 29):
        v = values[marker]
        assert v.needs_user_input is True
        assert v.text == ""
        assert any("static company record" in c for c in v.conflicts)


def test_candidate_fields_flagged(values):
    # efficiency + dates are candidates with a conflict note (not silently trusted)
    for marker in (30, 31, 65, 66):
        assert values[marker].conflicts, f"[{marker}] should carry a candidate-only conflict"


def test_payment_tables(values):
    # Mechanic B: at least one payment-terms table should be pulled from the LoA.
    assert values[68].kind == "table"
    assert values[69].kind == "table"
    assert values[68].table or values[68].conflicts
