IncidentIQ - Autonomous Incident Investigator Agent
====================================================

QUICK START (Run Backend + Web UI)
----------------------------------
1. Install dependencies:
   pip install -r requirements.txt

2. Start the server:
   python -m uvicorn backend.app:app --reload

3. Open in browser:
   http://localhost:8000

RUN EVALUATION SUITE
--------------------
   python -m backend.evals

NOTES
-----
- Live LLM: Configured in .env (uses Groq free tier by default, or Anthropic).
- Offline Demo Mode: Toggle "Offline Demo Mode" in the UI to run without any API key.
- Tools: log_stats, search_logs, get_context, correlate_deploys, draft_remediation.
