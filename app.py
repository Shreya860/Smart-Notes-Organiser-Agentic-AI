"""FastAPI — Cloud Run entry point. Serves frontend + API."""

import logging, os
from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agent.agent import process_notes
from mcp_server.sheets import SheetsClient

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = FastAPI(title="NoteForge API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_FRONTEND = os.path.join(os.path.dirname(__file__), "Frontend")
if os.path.exists(_FRONTEND):
    app.mount("/static", StaticFiles(directory=_FRONTEND), name="static")

_sheets: SheetsClient | None = None
def sheets():
    global _sheets
    if _sheets is None: _sheets = SheetsClient()
    return _sheets


class OrganizeRequest(BaseModel):
    raw_notes: str

class OrganizeResponse(BaseModel):
    structured_notes: str
    status: str
    message: str

class NotesResponse(BaseModel):
    count: int
    notes: list[dict]


@app.get("/")
async def root():
    idx = os.path.join(_FRONTEND, "index.html")
    if os.path.exists(idx): return FileResponse(idx)
    return {"service": "NoteForge API v2.0", "status": "ok"}

@app.get("/health")
async def health():
    return {"status": "ok", "stack": "Google ADK + Gemini 2.5 Flash + MCP + Sheets"}

@app.post("/organize", response_model=OrganizeResponse)
async def organize(body: OrganizeRequest):
    if not body.raw_notes.strip():
        raise HTTPException(400, "raw_notes cannot be empty")
    log.info("Processing %d chars", len(body.raw_notes))
    try:
        r = process_notes(body.raw_notes)
    except Exception as e:
        log.exception("Agent error")
        raise HTTPException(500, str(e))
    return OrganizeResponse(
        structured_notes=r["structured_notes"],
        status=r.get("status","success"),
        message=r.get("message","Saved to Google Sheets via MCP."),
    )

@app.get("/notes", response_model=NotesResponse)
async def get_notes(topic: Optional[str] = None):
    try:
        notes = sheets().get_all_notes()
    except Exception as e:
        raise HTTPException(500, str(e))
    if topic:
        notes = [n for n in notes if topic.lower() in n.get("topic","").lower()]
    return NotesResponse(count=len(notes), notes=notes)