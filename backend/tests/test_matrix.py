"""Tests for the matrix layer against the real sample files."""

import pytest

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.matrix.registry import Mechanic, load_registry

@pytest.fixture(scope="module")
def registry():
    return load_registry(paths.MATRIX_XLSX)


def test_field_registry_consistency(registry):
    markers = registry.markers
    assert len(registry) == len(markers)        # no duplicate markers
    assert {18, 19, 20}.isdisjoint(markers)     # the known numbering gap
    assert len(registry) >= 76                  # at least the original field set
    assert 1 in markers                          # core fields present


def test_annex_single_cell(registry):
    f = registry.get(3)  # Project Name
    assert f.mechanic is Mechanic.C
    assert f.source.kind == "annex_cell"
    assert f.source.sheet == "1. ESPC Models"
    assert f.source.cell == "C3"


def test_annex_range_with_cleanup(registry):
    f = registry.get(70)  # Construction Cost Breakdown
    assert f.mechanic is Mechanic.D
    assert f.source.sheet == "4. Cost-Breakdown Input"
    assert f.source.cell_range == "B17:E31"
    assert f.source.cleanup == {"remove_empty_rows": True}


def test_annex_range_drops_columns(registry):
    f = registry.get(74)  # Material Cost for UMS - unique "remove columns D&E"
    assert f.mechanic is Mechanic.D
    assert f.source.cell_range == "B93:H114"
    assert f.source.cleanup["remove_empty_rows"] is True
    assert f.source.cleanup["drop_columns"] == ["D", "E"]


def test_derived_dependencies(registry):
    assert registry.get(61).source.deps == (14,)
    assert registry.get(62).source.deps == (15,)
    f63 = registry.get(63)
    assert f63.mechanic is Mechanic.E
    assert f63.source.deps == (14, 60)


def test_stakeholder_lookup_and_trigger(registry):
    f49 = registry.get(49)  # Employer's Project Director Mobile Phone
    assert f49.mechanic is Mechanic.G
    assert f49.source.attribute == "mobile_phone"
    assert f49.source.trigger_marker == 46
    f57 = registry.get(57)  # ESP's Representative Mobile Phone
    assert f57.source.trigger_marker == 54


def test_office_phone_override(registry):
    for marker in (48, 56):
        f = registry.get(marker)
        assert f.mechanic is Mechanic.H
        assert f.source.kind == "user_input"
        assert any("office phone overridden" in n for n in f.notes)


def test_image_classification(registry):
    f41 = registry.get(41)  # Project Plan Gant Charts -> image, not date
    assert f41.mechanic is Mechanic.I
    assert f41.source.image_kind == "schedule"
    assert registry.get(76).source.image_kind == "comm"
    assert registry.get(77).source.group == "employer"
    assert registry.get(78).source.group == "consultant"
    assert registry.get(79).source.group == "esp"


def test_special_fields(registry):
    assert registry.get(22).mechanic is Mechanic.J
    assert registry.get(22).source.kind == "ai"
    assert registry.get(22).title == "Plant/Premise Description"
    assert registry.get(4).source.kind == "filename"
    assert registry.get(42).source.kind == "iga"
    f23 = registry.get(23)
    assert f23.locked is True
    assert f23.source.kind == "scope"


def test_no_unknown_mechanics(registry):
    unknown = [f.marker for f in registry if f.mechanic is Mechanic.UNKNOWN]
    assert unknown == [], f"unclassified fields: {unknown}"


def test_unique_semantic_keys(registry):
    keys = [f.semantic_key for f in registry]
    assert len(keys) == len(set(keys))
    # [9] and [38] share the title "Completion of Installation" -> disambiguated
    assert registry.get(9).semantic_key != registry.get(38).semantic_key


def test_reconcile_against_real_template(registry):
    template_markers = scan_markers(paths.CONTRACT_DOCX)
    report = registry.reconcile(template_markers)
    assert report.ok, f"missing={report.missing_in_template} orphan={report.orphan_in_template}"
    # Edit-once-update-everywhere applies to genuinely repeated markers.
    assert registry.get(1).repeats is True
    assert registry.get(1).occurrences >= 5
    assert report.repeated_markers.get(1, 0) >= 5
