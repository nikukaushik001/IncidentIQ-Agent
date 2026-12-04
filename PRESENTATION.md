# IncidentIQ — Project Presentation & Pitch Deck

## Slide 1: The Problem (Why This Matters)
- When production breaks, engineers spend **30–60 minutes** manually grepping logs across services to answer one question: *"What changed, and what is the root cause?"*
- Every minute of downtime costs revenue, customer trust, and engineering focus.

## Slide 2: The Solution — IncidentIQ
- **IncidentIQ** is an **autonomous on-call incident investigation agent**.
- Instead of guessing from a single prompt, it uses a **ReAct tool-calling loop** to inspect logs, correlate recent deployments/config changes, cite exact evidence lines, and draft a remediation plan for **human-in-the-loop approval**.

## Slide 3: How It Works (Architecture)
1. **Ingest:** Accepts structured, JSON, or unstructured logs (paste or `.log`/`.json` upload).
2. **Investigate (5 Agent Tools):**
   - `log_stats` — summarizes error spikes and affected services.
   - `search_logs` — locates the first `ERROR`/`CRITICAL` event.
   - `get_context` — inspects surrounding lines before/after the failure.
   - `correlate_deploys` — links failures to recent deploys or config changes.
   - `draft_remediation` — prepares a rollback/fix + ticket draft.
3. **Human-in-the-Loop (Safety):** An engineer reviews the cited evidence and clicks **Approve & Execute Remediation** before any action or ticket is triggered.

## Slide 4: Live Demo Flow (2 Minutes)
1. Open `http://localhost:8000`
2. Click **Sample 1: DB Pool Exhausted** -> **Investigate Incident**.
3. Point out the **Agent Tool Trace** (5 steps, < 1s in Demo Mode or ~1–3s with Live Groq).
4. Show the **Root Cause** citing `line 1` (config change `db.pool.max=5`) and `line 4` (HikariPool timeout).
5. Click **Approve & Execute Remediation + Create Ticket** to demonstrate safe human-in-the-loop execution.

## Slide 5: Business Impact & Next Steps
- **MTTR Reduction:** Cuts initial log triage from ~30–60 min to **seconds**.
- **Auditability:** Every conclusion is backed by exact log line numbers and a full tool-call trace.
- **Production Roadmap:** Connect directly to Datadog/CloudWatch, Slack alerts, and Jira/PagerDuty webhooks.
