"""Tests for the template anchoring layer against the real contract.docx."""

import io
import zipfile

import pytest
from lxml import etree

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.template.anchor import W, anchor_template
from espc.matrix.registry import load_registry


@pytest.fixture(scope="module")
def registry():
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    return reg


@pytest.fixture(scope="module")
def result(registry):
    return anchor_template(paths.CONTRACT_DOCX, registry)


def test_no_markers_remain(result):
    assert result.leftover_markers == {}, f"un-anchored markers: {result.leftover_markers}"


def test_one_occurrence_per_marker_occurrence(result):
    expected = sum(scan_markers(paths.CONTRACT_DOCX).values())  # 103
    assert len(result.occurrences) == expected


def test_tags_match_registry(result, registry):
    for occ in result.occurrences:
        assert occ.semantic_key == registry.get(occ.marker).semantic_key


def test_repeated_markers_share_tag(result):
    by_marker: dict[int, set[str]] = {}
    for occ in result.occurrences:
        by_marker.setdefault(occ.marker, set()).add(occ.semantic_key)
    for marker, keys in by_marker.items():
        assert len(keys) == 1, f"marker [{marker}] got multiple tags: {keys}"


def test_unified_replace_marker(result):
    # Simple unified rule: every occurrence just replaces its [n] token in place.
    assert {o.confidence for o in result.occurrences} == {"HIGH"}
    assert all(o.action == "replace_marker" for o in result.occurrences)
    assert all(o.detected_span == "" for o in result.occurrences)  # nothing else removed


def test_sdt_count_in_output(result):
    import re
    keys = {o.semantic_key for o in result.occurrences}  # tags we created
    ours = 0
    with zipfile.ZipFile(io.BytesIO(result.docx_bytes)) as zf:
        for n in zf.namelist():
            if not re.match(r"word/(document|header\d*|footer\d*)\.xml", n):
                continue
            root = etree.fromstring(zf.read(n))
            for sdt in root.iter(f"{{{W}}}sdt"):
                pr = sdt.find(f"{{{W}}}sdtPr")
                tg = pr.find(f"{{{W}}}tag") if pr is not None else None
                if tg is not None and tg.get(f"{{{W}}}val") in keys:  # an SDT we created
                    ours += 1
    assert ours == len(result.occurrences)


def test_marker_anchored_in_place(result):
    # Each marker (e.g. [21]) is anchored in place; the [n] token itself is gone.
    assert any(o.marker == 21 for o in result.occurrences)
    text = "".join(
        t.text or "" for t in etree.fromstring(
            __import__("zipfile").ZipFile(io.BytesIO(result.docx_bytes)).read("word/document.xml")
        ).iter(f"{{{W}}}t")
    )
    assert "[21]" not in text
