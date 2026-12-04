export interface TriageResponse {
  incident_key: string;
  severity: "P0" | "P1" | "P2";
  runbook_id: string;
  runbook_title: string;
  checklist: string[];
  customer_reply: string;
  sla_guard_passed: boolean;
}

export interface SimulateResponse {
  option: "safe_dlq_replay" | "risky_db_restart";
  baseline_p99_ms: number;
  peak_p99_ms: number;
  final_p99_ms: number;
  dropped_events: number;
  status: "RECOVERED" | "DEGRADED";
}

export class RunbookPilotClient {
  constructor(private readonly baseUrl = "http://127.0.0.1:8001") {}

  async triage(signal: string): Promise<TriageResponse> {
    const r = await fetch(`${this.baseUrl}/api/v1/triage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ signal }),
    });
    if (!r.ok) throw new Error(`Triage API failed: ${r.status}`);
    return r.json();
  }

  async simulate(option: "safe_dlq_replay" | "risky_db_restart", baseline_p99_ms = 1840): Promise<SimulateResponse> {
    const r = await fetch(`${this.baseUrl}/api/v1/simulate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ option, baseline_p99_ms }),
    });
    if (!r.ok) throw new Error(`Simulate API failed: ${r.status}`);
    return r.json();
  }
}
