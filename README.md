# 🚨 IncidentIQ — Autonomous Incident Investigator Agent

**IncidentIQ** is an Agentic AI system that automates on-call log triage. It investigates production logs using a multi-step **tool-calling (ReAct) loop**, identifies the root cause with exact line-number evidence, and drafts a remediation plan for **Human-in-the-Loop** approval.

---

## ✨ Key Capabilities

- **Autonomous Root-Cause Analysis:** Runs a structured 5-step investigation (`Read Logs` → `Find Errors` → `Check Changes` → `Explain Cause` → `Approve Fix`).
- **Evidence-Grounded Output:** Cites exact log line numbers and correlates recent deployments or configuration changes before proposing a fix.
- **Human-in-the-Loop (HITL) Safety:** Pauses before executing any remediation or creating an incident ticket, keeping engineers in full control.
- **Flexible Execution:** Supports **Groq** and **Anthropic Claude** via `.env`, plus an **Offline Demo Mode** that executes all tools locally without an API key.
- **Export & Sharing:** Supports `.log`, `.txt`, and `.json` file uploads, with one-click **Copy** and **Download Report (.md)** for team handoffs.
- **Automated Evaluation:** Includes `backend/evals.py` to benchmark agent accuracy and tool usage across incident scenarios.

---

## 🚀 Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment (optional for Live LLM):**
   ```bash
   cp .env.example .env
   # Add GROQ_API_KEY or ANTHROPIC_API_KEY to .env
   ```
   *(If no API key is configured, enable **Offline Demo Mode** in the dashboard.)*

3. **Start the server:**
   ```bash
   python -m uvicorn backend.app:app --reload
   ```

4. **Open the dashboard:**
   ```text
   http://localhost:8000
   ```

---

## 🧪 Evaluation

Run the automated evaluation suite to verify root-cause accuracy across 3 incident scenarios:
```bash
python -m backend.evals
```
