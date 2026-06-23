"""Tests for the Stakeholders fill layer against the real workbook."""

import pytest

from espc.common import paths
from espc.fill.stakeholders import classify_groups, fill_stakeholders, load_people
from espc.matrix.registry import load_registry

pytestmark = pytest.mark.skipif(not paths.STAKEHOLDERS_XLSX.exists(), reason="samples/stakeholder_and_commplan.xlsx not present (uploaded via wizard)")


@pytest.fixture(scope="module")
def registry():
    return load_registry(paths.MATRIX_XLSX)


def test_people_parsed():
    people = load_people(paths.STAKEHOLDERS_XLSX)
    assert len(people) == 27
    assert any(p.name == "Hani Al Ghoul" for p in people)


def test_org_grouping():
    people = load_people(paths.STAKEHOLDERS_XLSX)
    groups = classify_groups(people, employer_name="Emicool Plus Cooling Co. LLC", esp_name="SIEMENS INDUSTRIAL LLC")
    assert len(groups["client"]) == 9       # EMICOOL
    assert len(groups["consultant"]) == 6    # Ark Energy
    assert len(groups["esp"]) == 12          # Siemens (incl. the 'Siemens ' trailing-space row)


def test_name_triggered_dependent_fill(registry):
    values = {v.marker: v for v in fill_stakeholders(
        paths.STAKEHOLDERS_XLSX, registry, employer_director="Hani Al Ghoul")}
    assert "Chief Technical Officer" in values[47].text   # title (role)
    assert values[49].text == "+971 56-689 5777"          # mobile (single Phone column)
    assert values[50].text == "hani@emicool.com"          # email (whitespace trimmed)


def test_awaiting_selection_flagged(registry):
    values = {v.marker: v for v in fill_stakeholders(paths.STAKEHOLDERS_XLSX, registry)}
    # ESP representative not selected -> its dependent fields await selection
    assert values[55].needs_user_input is True
    assert any("awaiting name selection" in c for c in values[55].conflicts)


def test_office_phone_not_sourced_here(registry):
    # [48]/[56] are Mechanic H (user input), so the G layer must not emit them.
    markers = {v.marker for v in fill_stakeholders(paths.STAKEHOLDERS_XLSX, registry)}
    assert 48 not in markers and 56 not in markers
