(function () {
  const PRESETS = {
    stripe: {
      raw: "[ALERT] 14:22 UTC - stripe.invoice.payment_succeeded webhook returned HTTP 504 on /api/billing/webhook (19 failures in 10m). Two Pro subscribers report accounts still locked after card charge.",
      category: "Billing & Payments",
      severity: "P0",
      sla: "15 min first response",
      runbook: "RB-BILLING-04: Webhook Timeout & Entitlement Desync",
      steps: [
        "Verify Stripe dashboard event delivery logs and capture failing event IDs.",
        "Check database connection pool saturation on billing worker.",
        "Run idempotent replay script for failed invoice.payment_succeeded events.",
        "Confirm affected accounts restored before sending final resolution note."
      ],
      reply: "Hi there — we saw a delay syncing recent subscription renewals on our side and are actively replaying the affected billing events now. Your payment went through safely and we will confirm as soon as full access is restored.",
      ticket: "Title: [P0] Stripe webhook 504 causing Pro entitlement desync\nOwner: Billing / Backend\nNext step: Inspect worker DB pool + replay 19 failed Stripe events."
    },
    auth: {
      raw: "[Sentry] Spike of 502 Bad Gateway on /auth/callback after release v2.14.3. Affected users see blank redirect loop when signing in with Google OAuth.",
      category: "Authentication & Deploy",
      severity: "P0",
      sla: "15 min first response",
      runbook: "RB-AUTH-02: Post-Deploy OAuth Callback Regression",
      steps: [
        "Compare OAUTH_REDIRECT_URI and session cookie SameSite flags between v2.14.2 and v2.14.3.",
        "Roll back edge deployment to v2.14.2 if 502 rate exceeds 5% for 3 minutes.",
        "Verify login flow in clean incognito window and close incident."
      ],
      reply: "We are investigating an issue affecting Google sign-in right now and rolling back our latest update to restore normal login. Email login remains unaffected while we complete the rollback.",
      ticket: "Title: [P0] 502 spike on /auth/callback after v2.14.3\nOwner: Platform\nNext step: Roll back to v2.14.2 and diff OAuth callback middleware."
    },
    churn: {
      raw: "Support email from Acme Corp ($1,200/mo): 'Exporting Q4 invoices to CSV drops UTF-8 characters and breaks our accounting import. If this is not fixed by Friday we are moving back to our old tool.'",
      category: "Customer Retention / Data Export",
      severity: "P1",
      sla: "2 hour founder follow-up",
      runbook: "RB-CS-09: High-Value Churn Risk & Hotfix Escalation",
      steps: [
        "Reproduce UTF-8 CSV export in Excel (check missing UTF-8 BOM 0xEF 0xBB 0xBF).",
        "Generate a clean corrected CSV for Acme Corp Q4 immediately as unblock.",
        "Ship BOM header fix in export endpoint with unit test on non-ASCII names."
      ],
      reply: "Thanks for flagging this directly. I reproduced the CSV encoding issue (missing UTF-8 BOM for Excel import) and am preparing a clean Q4 export for your team right now while pushing the permanent fix today.",
      ticket: "Title: [P1] CSV export missing UTF-8 BOM (Acme Corp churn risk)\nOwner: Founder / Core App\nNext step: Prepend UTF-8 BOM in invoice exporter + deliver clean Q4 file."
    }
  };

  const $ = (id) => document.getElementById(id);
  let lastResult = null;

  function classifyCustom(text) {
    const t = text.toLowerCase();
    if (/stripe|billing|invoice|payment|charge|webhook/.test(t)) return PRESETS.stripe;
    if (/oauth|login|502|500|deploy|auth|crash/.test(t)) return PRESETS.auth;
    if (/churn|cancel|csv|export|customer|refund/.test(t)) return PRESETS.churn;
    return {
      raw: text,
      category: "General Operations",
      severity: "P2",
      sla: "Same business day",
      runbook: "RB-GEN-01: Standard Founder Triage & Reproduction",
      steps: [
        "Capture exact reproduction steps, user ID, and timestamp.",
        "Check recent commits and error logs within the last 24 hours.",
        "Reply with clear next update window without promising an unverified ETA."
      ],
      reply: "Thanks for reaching out. We received your report, logged the details for investigation, and will follow up with a concrete update shortly.",
      ticket: "Title: [P2] Incoming ops triage item\nOwner: On-call Founder\nSummary: " + text.slice(0, 140)
    };
  }

  function setStep(i, status, msg) {
    const el = $("st" + i);
    el.dataset.s = status;
    el.querySelector("span").textContent = msg;
  }

  async function runTriage() {
    const text = $("signalInput").value.trim();
    if (!text) return;
    const base = classifyCustom(text);
    setStep(0, "ok", `${base.category} · Severity ${base.severity}`);
    setStep(1, "ok", base.runbook);

    let reply = base.reply;
    const url = ($("apiUrl").value || "").trim().replace(/\/$/, "");
    const key = ($("apiKey").value || "").trim();
    if (url && key) {
      $("modePill").textContent = "Live OpenAI-Compatible API";
      try {
        const r = await fetch(`${url}/chat/completions`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` },
          body: JSON.stringify({
            model: "gpt-4o-mini",
            max_tokens: 140,
            messages: [
              { role: "system", content: "Draft a calm, concise 2-sentence founder reply to this incident. Do not promise an exact ETA." },
              { role: "user", content: text }
            ]
          })
        });
        if (r.ok) {
          const j = await r.json();
          if (j?.choices?.[0]?.message?.content) reply = j.choices[0].message.content.trim();
        }
      } catch (_) {
        $("modePill").textContent = "Local Rule Engine (API fallback)";
      }
    } else {
      $("modePill").textContent = "Local Rule Engine (No API Key Needed)";
    }

    const riskyEta = /\b(guaranteed|100%|definitely in \d+ min)/i.test(reply);
    setStep(2, riskyEta ? "warn" : "ok", riskyEta ? "Warning: remove hard ETA promise" : `SLA: ${base.sla} · Safe to send`);

    const sev = $("sevBadge");
    sev.textContent = base.severity;
    sev.className = "sev " + (base.severity === "P0" ? "sev-p0" : base.severity === "P1" ? "sev-p1" : "sev-p2");
    $("runbookMeta").textContent = `${base.runbook} | Target SLA: ${base.sla}`;
    $("checklistBox").innerHTML = base.steps.map((s) => `<label class="check-item"><input type="checkbox" /> <span>${s}</span></label>`).join("");
    $("replyBox").textContent = reply;
    $("ticketBox").textContent = base.ticket;
    lastResult = { timestamp: new Date().toISOString(), input: text, ...base, reply };
  }

  function dl(name, body, mime) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body], { type: mime }));
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  window.addEventListener("DOMContentLoaded", () => {
    $("presetSelect").addEventListener("change", (e) => {
      $("signalInput").value = PRESETS[e.target.value].raw;
      runTriage();
    });
    $("btnRun").addEventListener("click", runTriage);
    $("btnExportJson").addEventListener("click", () => {
      if (lastResult) dl("runbookpilot-incident.json", JSON.stringify(lastResult, null, 2), "application/json");
    });
    $("btnExportTxt").addEventListener("click", () => {
      if (!lastResult) return;
      const txt = [
        `Incident Postmortem Draft (${lastResult.severity})`,
        `Time: ${lastResult.timestamp}`,
        `Category: ${lastResult.category}`,
        `Runbook: ${lastResult.runbook}`,
        "",
        "Raw Signal:",
        lastResult.input,
        "",
        "Action Checklist:",
        ...lastResult.steps.map((s, i) => `${i + 1}. ${s}`),
        "",
        "Customer Communication:",
        lastResult.reply
      ].join("\n");
      dl("runbookpilot-postmortem.txt", txt, "text/plain;charset=utf-8");
    });
    $("signalInput").value = PRESETS.stripe.raw;
    runTriage();
  });
})();
