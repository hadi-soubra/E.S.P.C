"""Phase-0 editor spike — embed the filled contract in OnlyOffice Community.

Validates, in the free Community edition:
  1. pixel-faithful open of our anchored/filled .docx,
  2. faithful export (save -> callback -> we get a .docx back),
  3. whether the content-control API (enumerate + jump-to-field) is reachable.

Run:
  # 1) start OnlyOffice (host-gateway lets the container fetch from this host):
  docker run -d --name onlyoffice -p 8080:80 \
      --add-host=host.docker.internal:host-gateway \
      -e JWT_ENABLED=false onlyoffice/documentserver:latest
  # 2) start this server, then open http://localhost:8000
  cd backend && ./.venv/bin/python -m spike.editor_server

Env overrides: DS_URL (browser->doc server, default http://localhost:8080),
HOST_FOR_DS (doc server->this host, default http://host.docker.internal:8000).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from espc.assembly.assemble import assemble
from espc.common import paths
from espc.common.docx_markers import scan_markers
from espc.fill import (
    fill_annex, fill_generation, fill_iga, fill_loa, fill_schedule,
    fill_stakeholders, fill_userinput,
)
from espc.matrix.registry import load_registry
from espc.template.anchor import anchor_template

DS_URL = os.environ.get("DS_URL", "http://localhost:8080")
HOST_FOR_DS = os.environ.get("HOST_FOR_DS", "http://host.docker.internal:8000")
OUT = Path(__file__).resolve().parents[1] / "out"

app = FastAPI()
STATE: dict = {}


def _build_document() -> None:
    reg = load_registry(paths.MATRIX_XLSX)
    reg.reconcile(scan_markers(paths.CONTRACT_DOCX))
    anchored = anchor_template(paths.CONTRACT_DOCX, reg)
    values = []
    values += fill_annex(paths.ANNEX_XLSX, reg)
    values += fill_loa(paths.LOA_DOCX, reg)
    values += fill_stakeholders(paths.STAKEHOLDERS_XLSX, reg,
                                employer_director="Hani Al Ghoul", esp_representative="Sharan Shaji")
    values += fill_userinput(reg, provided={5: "PRJ-2026-001"}, uploaded_filename="LoA.docx")
    values += fill_schedule(paths.SCHEDULE_PDF, reg, out_dir=OUT)
    values += fill_iga(paths.IGA_PDF, reg)
    values += fill_generation(reg)
    filled = assemble(anchored.docx_bytes, values).docx_bytes

    # one side-panel entry per field (tag), with its occurrence count
    seen: dict[str, dict] = {}
    for occ in anchored.occurrences:
        e = seen.setdefault(occ.semantic_key, {"tag": occ.semantic_key, "title": occ.title, "count": 0})
        e["count"] += 1

    STATE["docx"] = filled
    STATE["key"] = hashlib.sha1(filled).hexdigest()[:20]
    STATE["fields"] = sorted(seen.values(), key=lambda f: f["title"])


@app.on_event("startup")
def _startup() -> None:
    OUT.mkdir(exist_ok=True)
    _build_document()


@app.get("/document")
def document() -> Response:
    return Response(STATE["docx"],
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@app.get("/fields")
def fields() -> JSONResponse:
    return JSONResponse({"fields": STATE["fields"], "count": len(STATE["fields"])})


@app.post("/callback")
async def callback(request: Request) -> JSONResponse:
    body = await request.json()
    # status 2 (and 6) carry a download URL for the edited document
    if body.get("status") in (2, 3, 6, 7) and body.get("url"):
        url = body["url"].replace("host.docker.internal", "localhost")
        async with httpx.AsyncClient() as client:
            r = await client.get(url)
        (OUT / "contract.edited.docx").write_bytes(r.content)
    return JSONResponse({"error": 0})


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html = _PAGE.replace("__DS_URL__", DS_URL).replace("__HOST__", HOST_FOR_DS).replace("__KEY__", STATE["key"])
    return HTMLResponse(html)


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>ESPC editor spike</title>
<style>
 body{margin:0;font-family:Arial,sans-serif;display:flex;height:100vh}
 #side{width:300px;border-right:1px solid #ccc;overflow:auto;padding:8px}
 #side h3{color:#0D6079;margin:6px 0}
 .f{padding:6px;border-bottom:1px solid #eee;cursor:pointer;font-size:13px}
 .f:hover{background:#f4f8fa}.f .c{color:#E07820;font-size:11px}
 #main{flex:1;display:flex;flex-direction:column}
 #editor{flex:1}#log{height:90px;overflow:auto;background:#111;color:#0f0;font:12px monospace;padding:6px}
 button{background:#0D6079;color:#fff;border:0;padding:6px;margin:4px;cursor:pointer}
</style></head><body>
<div id="side"><h3>Fields</h3>
  <button onclick="probe()">Probe content-control API</button>
  <div id="list">loading...</div>
</div>
<div id="main"><div id="editor"></div><div id="log"></div></div>
<script src="__DS_URL__/web-apps/apps/api/documents/api.js"></script>
<script>
function log(m){var l=document.getElementById('log');l.innerHTML+=m+"<br>";l.scrollTop=l.scrollHeight;}
var docEditor, connector;
var config={
 document:{fileType:"docx",key:"__KEY__",title:"contract.docx",url:"__HOST__/document",
   permissions:{edit:true,download:true}},
 documentType:"word",
 editorConfig:{callbackUrl:"__HOST__/callback",lang:"en",customization:{autosave:false}},
 events:{onDocumentReady:function(){log("document ready (open OK)");
    try{connector=docEditor.createConnector();log("createConnector(): OK");}catch(e){log("createConnector FAILED: "+e);}}}
};
docEditor=new DocsAPI.DocEditor("editor",config);
fetch("/fields").then(r=>r.json()).then(d=>{
 var h="";d.fields.forEach(function(f){h+='<div class="f" onclick="jump(\\''+f.tag+'\\')">'+f.title+
   ' <span class="c">x'+f.count+'</span></div>';});
 document.getElementById("list").innerHTML=h;log(d.count+" fields loaded");
});
function probe(){ if(!connector){log("no connector (Community may gate it)");return;}
 connector.executeMethod("GetAllContentControls",null,function(r){log("GetAllContentControls -> "+(r?r.length:0)+" controls");window.__cc=r;});}
function jump(tag){ if(!connector){log("jump needs connector (not available)");return;}
 connector.executeMethod("GetAllContentControls",null,function(r){
   var hit=(r||[]).filter(function(c){return c.Tag===tag;});
   if(!hit.length){log("no control for "+tag);return;}
   connector.executeMethod("MoveCursorToContentControl",[hit[0].InternalId,false]);
   log("jumped to "+tag+" ("+hit.length+" occ)");});}
</script></body></html>"""
