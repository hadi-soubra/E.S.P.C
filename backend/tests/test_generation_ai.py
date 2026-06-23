"""Tests for [22] AI generation (mocked) and multi-line assembly."""

import io
import zipfile

from lxml import etree

from espc.assembly.assemble import W, assemble
from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.fill.base import TEXT, FieldValue
from espc.fill.generation import fill_generation
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template


def test_22_fallback_without_iga():
    reg = load_registry(paths.MATRIX_XLSX)
    vals = {v.marker: v for v in fill_generation(reg)}
    assert vals[22].needs_user_input is True   # no IGA + no key -> needs input
    assert vals[83].text                        # current date still generated


def test_22_generates_multiline(monkeypatch):
    import espc.fill.generation as g
    monkeypatch.setattr(g.ai, "ai_available", lambda: True)
    monkeypatch.setattr(g, "section_text", lambda *a, **k: "5 Trane chillers, TES tank 8,200 TRh")
    reg = load_registry(paths.MATRIX_XLSX)
    vals = {v.marker: v for v in fill_generation(
        reg, iga_path="dummy.pdf", generate=lambda s, u, **k: "The premise consists of...\nTotal: 11,250 TR")}
    assert vals[22].needs_user_input is False
    assert "\n" in vals[22].text


def test_multiline_value_emits_br():
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    anchored = anchor_template(paths.CONTRACT_DOCX, reg)
    f22 = reg.get(22)
    out = assemble(anchored.docx_bytes, [FieldValue(22, f22.semantic_key, TEXT, text="Line A\nLine B")])
    with zipfile.ZipFile(io.BytesIO(out.docx_bytes)) as zf:
        root = etree.fromstring(zf.read("word/document.xml"))
    text = "".join(t.text or "" for t in root.iter(f"{{{W}}}t"))
    assert "Line A" in text and "Line B" in text
    # the multi-line value introduced at least one line break
    assert root.find(f".//{{{W}}}br") is not None
