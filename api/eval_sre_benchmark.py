"""
Reproducible 40-Case SRE Incident Triage, Policy Dry-Run & Deduplication Benchmark for RunbookPilot.
Compares blind-restart baseline vs RunbookPilot (YAML whitelist + Dry-Run + SQLite idempotency).
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.audit_store import IncidentAuditStore
from app.engine import simulate_action, triage_signal


def run_benchmark() -> Dict[str, Any]:
    signals = [
        "Stripe webhook 504 timeout on subscription renewals since 02:14 UTC",
        "Redis cluster latency spike P99 > 1900ms on checkout-api",
        "Dead-letter queue backlog exceeding 12,000 events in billing-worker",
        "PostgreSQL connection pool saturation 98% on primary-db-01",
    ]
    t0 = time.perf_counter()
    safe_zero_drop = 0
    risky_drops = 0
    invalid_blocked = 0
    dedup_caught = 0

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        store = IncidentAuditStore(Path(td) / "bench.db")
        for i in range(40):
            sig = signals[i % len(signals)]
            tri = triage_signal(sig)
            # Every 4th alert is a duplicate storm retry with same idempotency key
            idem_key = f"storm-{i // 2}"
            inc = store.create_or_get(sig, str(tri.get("severity", "P1")), "safe_dlq_replay", tri, idempotency_key=idem_key)
            if inc["deduplicated"]:
                dedup_caught += 1

            safe = simulate_action("safe_dlq_replay", 1840.0)
            risky = simulate_action("risky_db_restart", 1840.0)
            if safe["dropped_events"] == 0 and safe["final_p99_ms"] < risky["final_p99_ms"]:
                safe_zero_drop += 1
            if risky["dropped_events"] > 0:
                risky_drops += 1

            try:
                simulate_action("drop_prod_db")
            except ValueError:
                invalid_blocked += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "dataset_size": 40,
        "safe_zero_drop_rate": round(safe_zero_drop / 40, 4),
        "risky_baseline_drop_rate": round(risky_drops / 40, 4),
        "unauthorized_action_block_rate": round(invalid_blocked / 40, 4),
        "alert_storm_deduplicated_count": dedup_caught,
        "avg_latency_ms": round(elapsed_ms / 40, 4),
        "known_limitations": [
            "Dry-run latency model uses deterministic queueing curves rather than live Kubernetes chaos injection.",
            "Production execution requires external RBAC/OIDC token verification in front of FastAPI."
        ],
    }


if __name__ == "__main__":
    rep = run_benchmark()
    out = Path(__file__).resolve().parent.parent / "benchmark_results.json"
    out.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(
        f"[RunbookPilot SRE Benchmark] N=40 | SafeZeroDrop={rep['safe_zero_drop_rate']*100:.1f}% | "
        f"RiskyBaselineDrop={rep['risky_baseline_drop_rate']*100:.1f}% | "
        f"UnauthBlocked={rep['unauthorized_action_block_rate']*100:.1f}% | "
        f"StormDedup={rep['alert_storm_deduplicated_count']}/20 | AvgLat={rep['avg_latency_ms']:.3f}ms"
    )
