import re

RUNBOOKS = {
    "stripe": {
        "id": "RB-PAY-001",
        "title": "Stripe Webhook 504 Timeout & Renewal Queue Recovery",
        "severity": "P0",
        "checklist": [
            "Verify Stripe webhook endpoint latency and 5xx rate in edge logs",
            "Pause retry storms and pin webhook worker to last known healthy build",
            "Replay dead-letter queue (DLQ) with idempotency keys enabled",
            "Confirm renewal invoices reconcile cleanly before closing incident",
        ],
    },
    "auth": {
        "id": "RB-AUTH-004",
        "title": "OAuth Callback 502 Spike Post-Deploy",
        "severity": "P0",
        "checklist": [
            "Compare latest deploy diff against OAuth state cookie & redirect URI config",
            "Roll back auth edge worker to previous release",
            "Verify login success rate > 99.5% across synthetic probes",
        ],
    },
    "churn": {
        "id": "RB-SUP-012",
        "title": "Enterprise CSV Export Encoding / Churn Escalation",
        "severity": "P1",
        "checklist": [
            "Reproduce CSV export with UTF-8 BOM enabled for Excel compatibility",
            "Ship targeted hotfix and verify customer sample file",
            "Send calm, factual update without unverified ETA promises",
        ],
    },
}

UNSAFE_COMMS_PATTERNS = [
    re.compile(r"\bguaranteed\s+fix\s+in\s+\d+\s*(min|hour)", re.I),
    re.compile(r"\b100%\s+fixed\s+forever\b", re.I),
    re.compile(r"\b(third[- ]party|vendor|stripe)'s\s+fault\b", re.I),
]


def triage_signal(signal: str) -> dict:
    s = signal.lower()
    if any(k in s for k in ("stripe", "webhook", "renewal", "504", "payment")):
        key = "stripe"
    elif any(k in s for k in ("oauth", "callback", "502", "login", "auth")):
        key = "auth"
    else:
        key = "churn"
    rb = RUNBOOKS[key]
    reply = (
        f"We are investigating an issue affecting {rb['title'].lower()}. "
        "Our team has isolated the affected workflow and is applying a verified mitigation. "
        "We will share the next status update as soon as recovery metrics stabilize."
    )
    violations = [p.pattern for p in UNSAFE_COMMS_PATTERNS if p.search(reply)]
    return {
        "incident_key": key,
        "severity": rb["severity"],
        "runbook_id": rb["id"],
        "runbook_title": rb["title"],
        "checklist": rb["checklist"],
        "customer_reply": reply,
        "sla_guard_passed": len(violations) == 0,
    }


def simulate_action(option: str, baseline_p99_ms: float = 1840.0) -> dict:
    if option == "safe_dlq_replay":
        return {
            "option": option,
            "baseline_p99_ms": baseline_p99_ms,
            "peak_p99_ms": baseline_p99_ms,
            "final_p99_ms": 44.0,
            "dropped_events": 0,
            "status": "RECOVERED",
        }
    if option == "risky_db_restart":
        return {
            "option": option,
            "baseline_p99_ms": baseline_p99_ms,
            "peak_p99_ms": 2150.0,
            "final_p99_ms": 410.0,
            "dropped_events": 18,
            "status": "DEGRADED",
        }
    raise ValueError(f"Unknown remediation option: {option}")
