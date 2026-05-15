"""
automation/api_server.py
─────────────────────────
FastAPI server that exposes the pipeline as HTTP endpoints.
This allows Make.com, n8n, or any external scheduler to trigger
the pipeline via a simple POST request.

Run: uvicorn automation.api_server:app --host 0.0.0.0 --port 8000 --reload
"""
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import Optional
import uuid

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from config import SEARCH_QUERY, SEARCH_LOCATION, MAX_RESULTS
from logger import get_logger

log = get_logger("api_server")
app = FastAPI(
    title="Lead Pipeline API",
    description="High-Intent Lead Pipeline — REST API interface",
    version="1.0.0",
)

# ── In-memory job store (swap for Redis in production) ─────────────────────
jobs: dict[str, dict] = {}


class PipelineRequest(BaseModel):
    query:    str = SEARCH_QUERY
    location: str = SEARCH_LOCATION
    max:      int = MAX_RESULTS
    push_to_wp: bool = False
    push_to_make: bool = False


class PipelineStatus(BaseModel):
    job_id: str
    status: str                 # queued | running | done | failed
    lead_count: Optional[int]   = None
    csv_path: Optional[str]     = None
    sheet_url: Optional[str]    = None
    error: Optional[str]        = None


# ── Background job runner ─────────────────────────────────────────────────
def _run_job(job_id: str, req: PipelineRequest):
    jobs[job_id]["status"] = "running"
    try:
        from main import run_pipeline
        leads = run_pipeline(req.query, req.location, req.max)

        from exporter.sheet_exporter import export_csv, export_to_google_sheets
        csv_path  = export_csv(leads)
        sheet_url = export_to_google_sheets(leads)

        if req.push_to_wp:
            from automation.wordpress_push import WordPressPusher
            WordPressPusher().push_all(leads)

        if req.push_to_make:
            from automation.wordpress_push import push_to_make_webhook
            push_to_make_webhook(leads)

        jobs[job_id].update({
            "status":     "done",
            "lead_count": len(leads),
            "csv_path":   str(csv_path),
            "sheet_url":  sheet_url or "",
        })
    except Exception as e:
        log.error(f"Job {job_id} failed: {e}")
        jobs[job_id].update({"status": "failed", "error": str(e)})


# ── Endpoints ─────────────────────────────────────────────────────────────
@app.post("/pipeline/run", response_model=PipelineStatus, status_code=202)
async def trigger_pipeline(req: PipelineRequest, background_tasks: BackgroundTasks):
    """Trigger a pipeline run asynchronously."""
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {"status": "queued", "job_id": job_id}
    background_tasks.add_task(_run_job, job_id, req)
    log.info(f"Pipeline job queued: {job_id}")
    return PipelineStatus(job_id=job_id, status="queued")


@app.get("/pipeline/status/{job_id}", response_model=PipelineStatus)
async def get_status(job_id: str):
    """Poll job status."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return PipelineStatus(**jobs[job_id])


@app.get("/health")
async def health():
    return {"status": "ok", "jobs": len(jobs)}
