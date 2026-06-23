"""Tests for the document model renderer."""

import pytest

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.render.docmodel import build_doc_model, count_fields
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template


@pytest.fixture(scope="module")
def blocks():
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    anchored = anchor_template(paths.CONTRACT_DOCX, reg)
    return build_doc_model(anchored.docx_bytes)


def test_blocks_produced(blocks):
    assert len(blocks) > 100
    assert any(b["t"] == "table" for b in blocks)
    assert any(b["t"] == "p" for b in blocks)


def test_every_field_rendered(blocks):
    # every body fill point becomes a field span (count grows with the template; many fields)
    assert count_fields(blocks) > 100


def test_fields_carry_tag_and_title(blocks):
    seen = set()
    for b in blocks:
        if b["t"] == "p":
            for c in b["children"]:
                if c["t"] == "field":
                    assert c["tag"] and c["title"]
                    seen.add(c["tag"])
    assert "employer_name" in seen


def test_text_present(blocks):
    text = " ".join(
        c["text"] for b in blocks if b["t"] == "p" for c in b["children"] if c["t"] == "text"
    )
    assert "Whereas" in text or "Agreement" in text
