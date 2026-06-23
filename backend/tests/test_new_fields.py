"""Tests for the new fields/behaviours: dd-mmm-yy dates, Current Date, and classification."""

import re

import pytest

from espc.common import paths
from espc.common.dates import to_ddmmmyy, today_ddmmmyy
from espc.fill.generation import fill_generation
from espc.matrix.registry import Mechanic, load_registry

_DDMMMYY = re.compile(r"^\d{2}-[A-Z][a-z]{2}-\d{2}$")  # e.g. 23-Jun-26


@pytest.fixture(scope="module")
def registry():
    return load_registry(paths.MATRIX_XLSX)


def test_date_formatting():
    assert to_ddmmmyy("06-04-27") == "06-Apr-27"      # schedule dd-mm-yy
    assert to_ddmmmyy("03-June-2026") == "03-Jun-26"  # LoA long month
    assert to_ddmmmyy("28-Sep-23") == "28-Sep-23"     # already dd-mmm-yy
    assert to_ddmmmyy("2026-06-23") == "23-Jun-26"    # ISO
    assert to_ddmmmyy("") == "" and to_ddmmmyy("not a date") == "not a date"
    assert _DDMMMYY.match(today_ddmmmyy())


def test_new_fields_classified(registry):
    assert registry.get(4).source.kind == "filename"
    assert registry.get(80).source.kind == "filename"      # "IGA File Name"
    assert registry.get(83).source.kind == "current_date"  # "Current Date"
    assert registry.get(81).mechanic is Mechanic.H         # Employer NickName
    assert registry.get(82).mechanic is Mechanic.H         # ESP Nick Name
    # nothing left unclassified
    assert [f.marker for f in registry if f.mechanic is Mechanic.UNKNOWN] == []


def test_current_date_filled(registry):
    values = {v.marker: v for v in fill_generation(registry)}
    assert _DDMMMYY.match(values[83].text)        # today's date, dd-mmm-yy
    assert values[83].text == today_ddmmmyy()
    assert values[83].needs_user_input is False
