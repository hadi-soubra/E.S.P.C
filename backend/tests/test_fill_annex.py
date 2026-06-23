"""Tests for the Annex fill layer against the real Annex.xlsx."""

import pytest

from espc.common import paths
from espc.fill.annex import fill_annex
from espc.fill.base import TABLE, TEXT
from espc.matrix.registry import load_registry

pytestmark = pytest.mark.skipif(not paths.ANNEX_XLSX.exists(), reason="samples/Annex.xlsx not present (uploaded via wizard)")


@pytest.fixture(scope="module")
def values():
    reg = load_registry(paths.MATRIX_XLSX)
    return {v.marker: v for v in fill_annex(paths.ANNEX_XLSX, reg)}


def test_text_cells_formatted(values):
    assert values[3].text == "Energy Efficiency Retrofit Project for DCPs 4, 6, 8, 10, 16 and Al Reef"
    assert values[12].text == "10,102,911"      # E21 thousands, no decimals
    assert values[6].text == "6.0"               # E11 one decimal
    assert values[17].text == "100%"             # E18 percent
    assert values[64].text == "10.7%"            # E23 percent one decimal
    assert values[14].text == "3,763,871"        # G23
    assert values[67].text == "4.2"              # J23 payback


def test_derived_fields(values):
    assert values[61].text == values[14].text    # [61] = [14]
    assert values[62].text == values[15].text    # [62] = [15]
    assert values[63].text == "10.7%"            # [63] = [14]/[60]
    assert "derived" in values[63].provenance


def test_no_conflicts_on_sample(values):
    # All Annex cells/ranges are populated in the sample.
    bad = {m: v.conflicts for m, v in values.items() if v.conflicts}
    assert bad == {}, bad


def test_construction_table_cleaned(values):
    t = values[70].table          # B17:E31, remove empty rows
    assert t and t[0][0] == "S.N."
    # the placeholder rows (S.N. 6-11, no data) must be gone
    descriptions = [row[1] for row in t]
    assert "Replacement of Existing Chillers with New Chillers" in descriptions
    assert any("Total" in (row[0] or "") for row in t)
    # no row should be empty across all but the first column
    for row in t:
        assert any(cell.strip() for cell in row[1:]), f"empty row survived: {row}"


def test_material_table_drops_columns(values):
    t = values[74].table          # B93:H114 -> drop columns D & E
    assert t, "material table empty"
    # B,C,F,G,H remain -> 5 columns
    assert all(len(row) == 5 for row in t), {len(r) for r in t}
