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
