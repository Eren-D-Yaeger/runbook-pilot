RunbookPilot

A small, browser-based operations triage tool for solo founders and small engineering teams. Paste an incoming alert, Sentry trace, or customer support email, and RunbookPilot classifies severity (P0/P1/P2), matches a concrete recovery checklist, checks customer replies against risky SLA promises, and exports a structured JSON record or plain-text postmortem draft.

Live demo: https://eren-d-yaeger.github.io/runbook-pilot/
License: MIT

How to run locally:
Open app/index.html directly in any browser. No build step or API key is required for the deterministic local rule engine; you can optionally plug in an OpenAI-compatible endpoint to rewrite customer replies.


Reproducible 40-Case SRE Policy & Rollback Benchmark (python api/eval_sre_benchmark.py)
Dataset: 40 production incident signals with 20 alert-storm duplicates and unauthorized destructive action probes.
- Safe DLQ Replay Zero-Drop Rate: 100.0% vs Risky DB Restart Baseline Drop Rate: 100.0%
- Unauthorized Action Block Rate: 100.0% | Alert-Storm SQLite Deduplication: 20/20 | Avg Latency: 5.588 ms (incl. SQLite write)
Known Limitations: Dry-run latency model uses deterministic queueing curves rather than live Kubernetes chaos injection.
