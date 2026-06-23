"""Tests for the assembly layer: filling values into anchored controls with fan-out."""

import io
import zipfile

import pytest
from lxml import etree

from espc.assembly.assemble import W, assemble
from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.fill.base import TEXT, FieldValue
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template


@pytest.fixture(scope="module")
def anchored():
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    return reg, anchor_template(paths.CONTRACT_DOCX, reg)


def _text_of(docx_bytes: bytes) -> str:
    import re
    chunks = []
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        for n in zf.namelist():
            if re.match(r"word/(document|header\d*|footer\d*)\.xml", n):
                root = etree.fromstring(zf.read(n))
                chunks.append("".join(t.text or "" for t in root.iter(f"{{{W}}}t")))
    return "".join(chunks)


def test_edit_once_fan_out(anchored):
    reg, result = anchored
    employer = reg.get(1)  # the Employer name repeats across the contract
    n = reg.get(1).occurrences
    assert n > 1, "expected Employer name to repeat"
    values = [FieldValue(1, employer.semantic_key, TEXT, text="ACME Holdings LLC")]
    out = assemble(result.docx_bytes, values)
    # one value written into every control sharing the tag (body + headers/footers)
    assert out.filled.get("text", 0) == n
    assert _text_of(out.docx_bytes).count("ACME Holdings LLC") == n


def test_assembled_doc_reopens_and_has_no_brackets(anchored):
    _reg, result = anchored
    out = assemble(result.docx_bytes, [])
    text = _text_of(out.docx_bytes)
    assert "[1]" not in text and "[22]" not in text  # no markers reintroduced


def _tbl_count(docx_bytes: bytes) -> int:
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        root = etree.fromstring(zf.read("word/document.xml"))
    return len(list(root.iter(f"{{{W}}}tbl")))


def test_real_table_inserted(anchored):
    reg, result = anchored
    before = _tbl_count(result.docx_bytes)
    values = [FieldValue(70, reg.get(70).semantic_key, "table",
                         table=(("S.N.", "Description", "AED"), ("1", "Chillers", "25,007")))]
    out = assemble(result.docx_bytes, values)
    assert out.filled.get("table") == 1
    assert _tbl_count(out.docx_bytes) == before + 1
    text = _text_of(out.docx_bytes)
    assert "Chillers" in text and "[Table:" not in text


def test_real_image_embedded(anchored, tmp_path):
    from PIL import Image
    reg, result = anchored
    p = tmp_path / "img.png"
    Image.new("RGB", (400, 200), "white").save(p)
    values = [FieldValue(41, reg.get(41).semantic_key, "image", image_path=str(p))]
    out = assemble(result.docx_bytes, values)
    assert out.filled.get("image") == 1
    with zipfile.ZipFile(io.BytesIO(out.docx_bytes)) as zf:
        media = [n for n in zf.namelist() if n.startswith("word/media/espc_img")]
        assert media, "image not added to media"
        ct = zf.read("[Content_Types].xml").decode()
        assert "png" in ct
