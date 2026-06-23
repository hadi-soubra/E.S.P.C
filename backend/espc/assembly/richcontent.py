"""OOXML builders for inserting real Word tables and inline images.

Used by the assembly layer to replace the table/image placeholders with actual
content controls' contents: a bordered w:tbl for cost-breakdown ranges, and an
inline w:drawing for rendered images (e.g. the schedule Gantt page).
"""

from __future__ import annotations

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
PR = "http://schemas.openxmlformats.org/package/2006/relationships"

EMU_PER_INCH = 914400
CONTENT_WIDTH_EMU = int(6.3 * EMU_PER_INCH)  # usable page width


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def _w(tag: str) -> str:
    return _q(W, tag)


def _border(parent: etree._Element, tag: str) -> None:
    b = etree.SubElement(parent, _w(tag))
    b.set(_w("val"), "single")
    b.set(_w("sz"), "4")
    b.set(_w("space"), "0")
    b.set(_w("color"), "auto")


def build_table(rows: list[list[str]]) -> etree._Element:
    """Build a bordered w:tbl from a 2D list of strings. First row is bold (header)."""
    ncols = max((len(r) for r in rows), default=1)
    tbl = etree.Element(_w("tbl"))
    pr = etree.SubElement(tbl, _w("tblPr"))
    tw = etree.SubElement(pr, _w("tblW"))
    tw.set(_w("w"), "0")
    tw.set(_w("type"), "auto")
    borders = etree.SubElement(pr, _w("tblBorders"))
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        _border(borders, side)
    grid = etree.SubElement(tbl, _w("tblGrid"))
    for _ in range(ncols):
        etree.SubElement(grid, _w("gridCol"))

    for ri, row in enumerate(rows):
        tr = etree.SubElement(tbl, _w("tr"))
        cells = list(row) + [""] * (ncols - len(row))
        for cell in cells:
            tc = etree.SubElement(tr, _w("tc"))
            p = etree.SubElement(tc, _w("p"))
            run = etree.SubElement(p, _w("r"))
            if ri == 0:
                rpr = etree.SubElement(run, _w("rPr"))
                etree.SubElement(rpr, _w("b"))
            t = etree.SubElement(run, _w("t"))
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            t.text = str(cell)
    return tbl


def build_image_paragraph(rel_id: str, width_emu: int, height_emu: int, name: str, doc_pr_id: int) -> etree._Element:
    """Build a <w:p> containing an inline image (w:drawing) referencing rel_id."""
    p = etree.Element(_w("p"))
    run = etree.SubElement(p, _w("r"))
    drawing = etree.SubElement(run, _w("drawing"))
    inline = etree.SubElement(drawing, _q(WP, "inline"))
    inline.set("distT", "0"); inline.set("distB", "0"); inline.set("distL", "0"); inline.set("distR", "0")
    ext = etree.SubElement(inline, _q(WP, "extent"))
    ext.set("cx", str(width_emu)); ext.set("cy", str(height_emu))
    etree.SubElement(inline, _q(WP, "effectExtent")).attrib.update({"l": "0", "t": "0", "r": "0", "b": "0"})
    docpr = etree.SubElement(inline, _q(WP, "docPr"))
    docpr.set("id", str(doc_pr_id)); docpr.set("name", name)
    graphic = etree.SubElement(inline, _q(A, "graphic"))
    gdata = etree.SubElement(graphic, _q(A, "graphicData"))
    gdata.set("uri", PIC)
    pic = etree.SubElement(gdata, _q(PIC, "pic"))
    nvpicpr = etree.SubElement(pic, _q(PIC, "nvPicPr"))
    cnvpr = etree.SubElement(nvpicpr, _q(PIC, "cNvPr"))
    cnvpr.set("id", str(doc_pr_id)); cnvpr.set("name", name)
    etree.SubElement(nvpicpr, _q(PIC, "cNvPicPr"))
    blipfill = etree.SubElement(pic, _q(PIC, "blipFill"))
    blip = etree.SubElement(blipfill, _q(A, "blip"))
    blip.set(_q(R, "embed"), rel_id)
    etree.SubElement(blipfill, _q(A, "stretch")).append(etree.SubElement(etree.Element("x"), _q(A, "fillRect")))
    # fix stretch child (build cleanly)
    stretch = blipfill.find(_q(A, "stretch"))
    for ch in list(stretch):
        stretch.remove(ch)
    etree.SubElement(stretch, _q(A, "fillRect"))
    sppr = etree.SubElement(pic, _q(PIC, "spPr"))
    xfrm = etree.SubElement(sppr, _q(A, "xfrm"))
    off = etree.SubElement(xfrm, _q(A, "off")); off.set("x", "0"); off.set("y", "0")
    extx = etree.SubElement(xfrm, _q(A, "ext")); extx.set("cx", str(width_emu)); extx.set("cy", str(height_emu))
    geom = etree.SubElement(sppr, _q(A, "prstGeom")); geom.set("prst", "rect")
    etree.SubElement(geom, _q(A, "avLst"))
    return p


def scaled_emu(px_w: int, px_h: int) -> tuple[int, int]:
    width = CONTENT_WIDTH_EMU
    height = int(width * (px_h / px_w)) if px_w else width
    max_h = int(8.5 * EMU_PER_INCH)
    if height > max_h:
        height = max_h
        width = int(height * (px_w / px_h)) if px_h else width
    return width, height


def ensure_png_default(content_types_xml: bytes) -> bytes:
    root = etree.fromstring(content_types_xml)
    for d in root.findall(_q(CT, "Default")):
        if (d.get("Extension") or "").lower() == "png":
            return content_types_xml
    d = etree.SubElement(root, _q(CT, "Default"))
    d.set("Extension", "png")
    d.set("ContentType", "image/png")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def add_image_relationship(rels_xml: bytes, target: str) -> tuple[bytes, str]:
    """Add an image relationship; return (new_rels_xml, rel_id)."""
    root = etree.fromstring(rels_xml)
    existing = {r.get("Id") for r in root}
    n = 1
    while f"rIdEspcImg{n}" in existing:
        n += 1
    rel_id = f"rIdEspcImg{n}"
    rel = etree.SubElement(root, _q(PR, "Relationship"))
    rel.set("Id", rel_id)
    rel.set("Type", f"{R}/image")
    rel.set("Target", target)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True), rel_id
