from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .engine import triage_signal, simulate_action

app = FastAPI(title="RunbookPilot API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class TriageRequest(BaseModel):
    signal: str = Field(..., min_length=5, max_length=8000)


class SimulateRequest(BaseModel):
    option: str = Field(..., pattern="^(safe_dlq_replay|risky_db_restart)$")
    baseline_p99_ms: float = Field(1840.0, gt=0.0, le=60000.0)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "runbook-pilot-api"}


@app.post("/api/v1/triage")
def triage(req: TriageRequest):
    return triage_signal(req.signal)


@app.post("/api/v1/simulate")
def simulate(req: SimulateRequest):
    try:
        return simulate_action(req.option, req.baseline_p99_ms)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
