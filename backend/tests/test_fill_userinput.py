"""Tests for the user-input fill layer."""

import pytest

from espc.common import paths
from espc.fill.userinput import fill_userinput
from espc.matrix.registry import load_registry


@pytest.fixture(scope="module")
def registry():
    return load_registry(paths.MATRIX_XLSX)


def test_user_fields_await_input(registry):
    values = {v.marker: v for v in fill_userinput(registry)}
    # [13] advance, [46] director dropdown, [48] office phone (overridden), [75] notes
    for marker in (13, 43, 46, 48, 54, 56, 75):
        assert values[marker].needs_user_input is True


def test_provided_values_used(registry):
    values = {v.marker: v for v in fill_userinput(registry, provided={13: "AED 588,780"})}
    assert values[13].text == "AED 588,780"
    assert values[13].needs_user_input is False


def test_filename_is_exactly_user_input(registry):
    # File Name fields ([4], [80]) are exactly what the user types - no auto-derivation.
    values = {v.marker: v for v in fill_userinput(registry, provided={4: "DCP-1 ESPC Agreement"})}
    assert values[4].text == "DCP-1 ESPC Agreement"
    assert values[4].needs_user_input is False
    # not provided -> blank + needs input (no fallback to an uploaded filename)
    blank = {v.marker: v for v in fill_userinput(registry)}
    assert blank[4].text == "" and blank[4].needs_user_input is True
