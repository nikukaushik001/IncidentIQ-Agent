# 🚨 IncidentIQ — Autonomous On-Call Incident Investigator Agent

**IncidentIQ** is an Agentic AI system that investigates production logs like an on-call engineer. Instead of guessing from a single prompt, it runs a multi-step **ReAct tool-calling loop** to inspect log statistics, locate the first error, correlate recent deployments/config changes, cite exact evidence lines, and propose a **Human-in-the-Loop** remediation plan.

---

## ✨ Key Features

- **True Tool-Calling Agent Loop:** Uses 5 specialized tools (`log_stats`, `search_logs`, `get_context`, `correlate_deploys`, `draft_remediation`) to gather evidence before drawing conclusions.
- **Live 5-Step Pipeline UI:** Real-time visual progress (`Read Logs` → `Find Errors` → `Check Changes` → `Explain Cause` → `Approve Fix`) with a side-by-side executive dashboard.
- **Human-in-the-Loop (HITL) Safety:** Requires engineer approval before executing any remediation or creating an incident ticket.
- **Flexible LLM Support + Offline Demo Mode:** Runs on **Groq** (free tier) or **Anthropic Claude**, with a deterministic **Offline Demo Mode** fallback that executes the real tools locally.
- **Multi-Format Log Ingestion & Export:** Supports pasted logs, `.log`/`.txt`/`.json` file uploads, and one-click **Copy** or **Download Report (.md)**.
- **Automated Evaluation Suite:** Includes `backend/evals.py` to benchmark agent accuracy and tool usage across incident scenarios.

---

## 🏗️ Architecture

```text
Logs (Paste / Upload)
        │
        ▼
FastAPI Backend (/api/investigate)
        │
        ▼
ReAct Agent Loop (Groq / Claude / Offline Engine)
  ├── log_stats          (volume, error spikes)
  ├── search_logs        (first ERROR / WARN)
  ├── get_context        (surrounding lines)
  ├── correlate_deploys  (recent deploys & config changes)
  └── draft_remediation  (action plan for approval)
        │
        ▼
Human-in-the-Loop Approval (/api/approve-action)
```

---

## 🚀 Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment (optional for Live LLM):**
   ```bash
   cp .env.example .env
   # Add your GROQ_API_KEY or ANTHROPIC_API_KEY in .env
   ```
   *(If no key is set, you can still use **Offline Demo Mode** directly in the UI.)*

3. **Start the server:**
   ```bash
   python -m uvicorn backend.app:app --reload
   ```

4. **Open in browser:**
   ```text
   http://localhost:8000
   ```

---

## 🧪 Run Automated Evaluations

Verify the agent's root-cause accuracy and tool-calling behavior across 3 incident scenarios:
```bash
python -m backend.evals
```
