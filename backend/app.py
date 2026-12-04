"""FastAPI backend for IncidentIQ."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from backend.agent import run_investigation

load_dotenv()

app = FastAPI(title="IncidentIQ", version="2.0.0")
FRONTEND_PATH = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


class InvestigateRequest(BaseModel):
    logs: str
    demo_mode: bool = False
    api_key: str | None = None


class ApproveActionRequest(BaseModel):
    title: str
    severity: str
    action_type: str
    approved_by: str = "oncall-engineer"


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> str:
    if not FRONTEND_PATH.exists():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FRONTEND_PATH.read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "IncidentIQ"}


@app.post("/api/investigate")
def investigate(req: InvestigateRequest) -> dict[str, Any]:
    try:
        return run_investigation(
            logs_text=req.logs,
            api_key=req.api_key,
            demo_mode=req.demo_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Investigation failed: {exc}") from exc


@app.post("/api/upload")
async def upload_logs(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not decode file: {exc}") from exc
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return {"filename": file.filename, "line_count": len(lines), "content": text}


@app.post("/api/approve-action")
def approve_action(req: ApproveActionRequest) -> dict[str, Any]:
    """Human-in-the-loop approval endpoint for remediation/ticket execution."""
    return {
        "status": "executed",
        "ticket_id": "INC-2048",
        "severity": req.severity,
        "title": req.title,
        "action_executed": req.action_type,
        "approved_by": req.approved_by,
        "message": f"Approved by {req.approved_by}: '{req.action_type}' queued and ticket INC-2048 created.",
    }
