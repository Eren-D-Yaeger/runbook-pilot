import pytest
from app.engine import triage_signal, simulate_action


def test_stripe_webhook_classified_p0_with_sla_guard():
    res = triage_signal("Stripe webhook 504 timeout on subscription renewals since 02:14 UTC")
    assert res["severity"] == "P0"
    assert res["runbook_id"] == "RB-PAY-001"
    assert res["sla_guard_passed"] is True
    assert len(res["checklist"]) >= 3


def test_safe_dlq_replay_recovers_p99_without_drops():
    safe = simulate_action("safe_dlq_replay", 1840.0)
    risky = simulate_action("risky_db_restart", 1840.0)
    assert safe["final_p99_ms"] < 100.0
    assert safe["dropped_events"] == 0
    assert safe["final_p99_ms"] < risky["final_p99_ms"]


def test_unknown_option_rejected():
    with pytest.raises(ValueError):
        simulate_action("drop_prod_db")


def test_default_yaml_policy_file_contains_whitelist_actions():
    from pathlib import Path
    policy_path = Path(__file__).resolve().parents[2] / "runbooks" / "default_policies.yaml"
    assert policy_path.exists()
    content = policy_path.read_text(encoding="utf-8")
    assert "safe_dlq_replay" in content
    assert "risky_db_restart" in content
    assert "rollback_command" in content


def test_sqlite_audit_store_idempotency_prevents_duplicate_incidents(tmp_path):
    from app.audit_store import IncidentAuditStore
    store = IncidentAuditStore(tmp_path / "audit.db")
    first = store.create_or_get("Stripe 504 timeout", "P0", "safe_dlq_replay", {"rb": "RB-1"}, idempotency_key="alert-001")
    second = store.create_or_get("Stripe 504 timeout", "P0", "safe_dlq_replay", {"rb": "RB-1"}, idempotency_key="alert-001")
    assert first["deduplicated"] is False
    assert second["deduplicated"] is True
    assert first["incident_id"] == second["incident_id"]


def test_sqlite_audit_store_approval_and_rollback_lifecycle(tmp_path):
    from app.audit_store import IncidentAuditStore
    store = IncidentAuditStore(tmp_path / "audit.db")
    inc = store.create_or_get("DB connection pool exhausted", "P0", "risky_db_restart", {})
    assert store.approve(inc["incident_id"], "oncall-alex") is True
    assert store.approve(inc["incident_id"], "oncall-alex") is False  # cannot double-approve
    assert store.rollback(inc["incident_id"], "oncall-alex") is True
    rows = store.list_recent(limit=5)
    assert rows[0]["status"] == "ROLLED_BACK"
    assert rows[0]["rolled_back_by"] == "oncall-alex"

