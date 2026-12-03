RunbookPilot

A small, browser-based operations triage tool for solo founders and small engineering teams. Paste an incoming alert, Sentry trace, or customer support email, and RunbookPilot classifies severity (P0/P1/P2), matches a concrete recovery checklist, checks customer replies against risky SLA promises, and exports a structured JSON record or plain-text postmortem draft.

Live demo: https://eren-d-yaeger.github.io/runbook-pilot/
License: MIT

How to run locally:
Open app/index.html directly in any browser. No build step or API key is required for the deterministic local rule engine; you can optionally plug in an OpenAI-compatible endpoint to rewrite customer replies.
