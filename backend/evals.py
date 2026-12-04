"""Automated evaluation suite for IncidentIQ agent accuracy and tool usage."""

from __future__ import annotations

from backend.agent import run_investigation

SCENARIOS = [
    {
        "name": "DB Pool Exhaustion",
        "logs": (
            "2026-12-04 10:30:00 INFO deploy-bot Released checkout-service v2.14.0 (config: db.pool.max=5, was 50)\n"
            "2026-12-04 10:41:05 ERROR checkout-service HikariPool-1 - Connection is not available\n"
            "2026-12-04 10:41:14 ERROR checkout-service HikariPool-1 - Connection is not available\n"
        ),
        "expected_keywords": ["line 1", "line 2", "checkout-service"],
        "expected_tools": {"log_stats", "search_logs", "correlate_deploys", "draft_remediation"},
    },
    {
        "name": "Memory Leak / OOM",
        "logs": (
            "2026-12-04 14:10:00 INFO deploy-bot Deployed image-processor v1.9.2 (cache.ttl=0)\n"
            "2026-12-04 14:25:03 ERROR image-processor java.lang.OutOfMemoryError: Java heap space\n"
            "2026-12-04 14:25:04 CRITICAL image-processor Pod killed by OOMKiller\n"
        ),
        "expected_keywords": ["line 1", "line 2", "image-processor"],
        "expected_tools": {"log_stats", "search_logs", "correlate_deploys", "draft_remediation"},
    },
    {
        "name": "Auth Token Outage",
        "logs": (
            "2026-12-04 09:00:00 INFO config-sync Updated auth-service JWT_PUBLIC_KEY_ID=key-2026-12\n"
            "2026-12-04 09:01:12 ERROR auth-service Token signature verification failed\n"
        ),
        "expected_keywords": ["line 1", "line 2", "auth-service"],
        "expected_tools": {"log_stats", "search_logs", "correlate_deploys", "draft_remediation"},
    },
]


def run_evals() -> None:
    passed = 0
    for sc in SCENARIOS:
        res = run_investigation(sc["logs"], demo_mode=True)
        report_low = res["report_markdown"].lower()
        used_tools = {t["tool"] for t in res["trace"]}

        kw_ok = all(k.lower() in report_low for k in sc["expected_keywords"])
        tools_ok = sc["expected_tools"].issubset(used_tools)
        ok = kw_ok and tools_ok
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {sc['name']} | tools={len(res['trace'])} | elapsed={res['elapsed_seconds']}s")
        if ok:
            passed += 1
    print(f"\nEvaluation Summary: {passed}/{len(SCENARIOS)} scenarios passed.")
    if passed != len(SCENARIOS):
        raise SystemExit(1)


if __name__ == "__main__":
    run_evals()
