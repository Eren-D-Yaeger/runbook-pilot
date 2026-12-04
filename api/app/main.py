import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .audit_store import IncidentAuditStore
from .engine import simulate_action, triage_signal

app = FastAPI(title="RunbookPilot API", version="1.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

audit_store = IncidentAuditStore(os.environ.get("RUNBOOK_AUDIT_DB", "runbook_audit.db"))
POLICY_PATH = Path(__file__).resolve().parents[2] / "runbooks" / "default_policies.yaml"


class TriageRequest(BaseModel):
    signal: str = Field(..., min_length=5, max_length=8000)
    idempotency_key: Optional[str] = None
    record_incident: bool = False


class SimulateRequest(BaseModel):
    option: str = Field(..., pattern="^(safe_dlq_replay|risky_db_restart)$")
    baseline_p99_ms: float = Field(1840.0, gt=0.0, le=60000.0)


class OperatorActionRequest(BaseModel):
    operator: str = Field(..., min_length=2, max_length=64)


@app.get("/healthz")
def healthz():
    return {
        "status": "ok",
        "service": "runbook-pilot-api",
        "version": "1.2.0",
        "policies_loaded": POLICY_PATH.exists(),
    }


@app.get("/api/v1/policies")
def get_policies():
    if not POLICY_PATH.exists():
        raise HTTPException(status_code=404, detail="Policy YAML not found")
    return {"path": str(POLICY_PATH.name), "raw_yaml": POLICY_PATH.read_text(encoding="utf-8")}


@app.post("/api/v1/triage")
def triage(req: TriageRequest):
    result = triage_signal(req.signal)
    if req.record_incident:
        inc = audit_store.create_or_get(
            signal=req.signal,
            severity=str(result.get("severity", "SEV2")),
            recommended_action=str(result.get("recommended_action", "safe_dlq_replay")),
            metadata=result,
            idempotency_key=req.idempotency_key,
        )
        result["incident_id"] = inc["incident_id"]
        result["deduplicated"] = inc["deduplicated"]
    return result


@app.post("/api/v1/simulate")
def simulate(req: SimulateRequest):
    try:
        return simulate_action(req.option, req.baseline_p99_ms)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/v1/incidents")
def list_incidents(limit: int = 20):
    return {"incidents": audit_store.list_recent(limit=limit)}


@app.post("/api/v1/incidents/{incident_id}/approve")
def approve_incident(incident_id: str, body: OperatorActionRequest):
    if not audit_store.approve(incident_id, body.operator):
        raise HTTPException(status_code=409, detail="Incident not found or not in OPEN state")
    return {"incident_id": incident_id, "status": "APPROVED", "approved_by": body.operator}


@app.post("/api/v1/incidents/{incident_id}/rollback")
def rollback_incident(incident_id: str, body: OperatorActionRequest):
    if not audit_store.rollback(incident_id, body.operator):
        raise HTTPException(status_code=409, detail="Incident not found or already rolled back")
    return {"incident_id": incident_id, "status": "ROLLED_BACK", "rolled_back_by": body.operator}
