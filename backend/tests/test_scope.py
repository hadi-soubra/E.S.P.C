"""Tests for scope-of-work regeneration (AI mocked)."""

import io
import zipfile

import docx
from lxml import etree

from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.matrix.registry import load_registry
from espc.render.docmodel import build_doc_model
from espc.scope.apply import set_scope_bodies
from espc.scope.generate import generate_scope
from espc.scope.sections import find_scope_sections, slug, _text
from espc.template.anchor import anchor_template

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _root():
    return etree.fromstring(zipfile.ZipFile(paths.CONTRACT_DOCX).read("word/document.xml"))


def _mock(system, user, *, max_tokens=0):
    title = user.split("SUB-SECTION: ", 1)[1].split("\n", 1)[0]
    return f"AI scope for {title} - item one.\nAI scope for {title} - item two."


def test_sections_detected():
    secs = find_scope_sections(_root())
    assert len(secs) >= 10
    assert any("Procurement" in s.title for s in secs)
    assert all(slug(s.title).startswith("scope:") for s in secs)


def test_generate_and_apply_reopens():
    root = _root()
    scope_text = generate_scope(root, "source", "values", "add UMS", generate=_mock)
    assert len(scope_text) >= 10
    assert set_scope_bodies(root, scope_text) >= 10
    proc = next(s for s in find_scope_sections(root) if s.title.startswith("Procurement"))
    assert any("AI scope for" in _text(p) for p in proc.body)

    buf = io.BytesIO()
    with zipfile.ZipFile(paths.CONTRACT_DOCX) as zin, zipfile.ZipFile(buf, "w") as zout:
        for it in zin.infolist():
            data = (etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                    if it.filename == "word/document.xml" else zin.read(it.filename))
            zout.writestr(it, data)
    docx.Document(io.BytesIO(buf.getvalue()))  # re-opens


def test_docmodel_emits_scope_blocks():
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    blocks = build_doc_model(anchor_template(paths.CONTRACT_DOCX, reg).docx_bytes)
    scopes = [b for b in blocks if b.get("t") == "scope"]
    assert len(scopes) >= 10
    assert all(b["slug"].startswith("scope:") and b["title"] for b in scopes)
