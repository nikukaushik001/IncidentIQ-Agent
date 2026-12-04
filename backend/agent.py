"""IncidentIQ Agent: ReAct tool-calling loop for automated incident investigation."""

from __future__ import annotations

import json
import os
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

try:
    import anthropic
except ImportError:  # pragma: no cover
    anthropic = None

try:
    from groq import Groq
except ImportError:  # pragma: no cover
    Groq = None


LOG_PATTERN = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)\s+"
    r"(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\s+"
    r"(?P<svc>[\w.\-/]+)\s+(?P<msg>.+)$",
    re.IGNORECASE,
)

DEPLOY_KEYWORDS = ("deploy", "release", "released", "config", "rollback", "migration", "restart", "helm", "k8s")


@dataclass
class LogEntry:
    line: int
    ts: str
    level: str
    svc: str
    msg: str
    raw: str


@dataclass
class TraceStep:
    step: int
    tool: str
    input: dict[str, Any]
    summary: str
    duration_ms: float


def parse_logs(raw_text: str) -> list[LogEntry]:
    """Parse structured, JSON, or unstructured log lines into LogEntry objects."""
    entries: list[LogEntry] = []
    for idx, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue

        # Try JSON log line first
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                obj = json.loads(stripped)
                ts = str(obj.get("timestamp") or obj.get("ts") or obj.get("time") or "unknown")
                level = str(obj.get("level") or obj.get("severity") or "INFO").upper()
                svc = str(obj.get("service") or obj.get("svc") or obj.get("logger") or "unknown")
                msg = str(obj.get("message") or obj.get("msg") or stripped)
                entries.append(LogEntry(line=idx, ts=ts, level=level, svc=svc, msg=msg, raw=stripped))
                continue
            except json.JSONDecodeError:
                pass

        m = LOG_PATTERN.match(stripped)
        if m:
            level = m.group("level").upper()
            if level == "WARNING":
                level = "WARN"
            entries.append(
                LogEntry(
                    line=idx,
                    ts=m.group("ts"),
                    level=level,
                    svc=m.group("svc"),
                    msg=m.group("msg"),
                    raw=stripped,
                )
            )
        else:
            # Unstructured fallback
            upper = stripped.upper()
            level = "ERROR" if "ERROR" in upper or "EXCEPTION" in upper or "FATAL" in upper else (
                "WARN" if "WARN" in upper else "INFO"
            )
            entries.append(LogEntry(line=idx, ts="unknown", level=level, svc="app", msg=stripped, raw=stripped))

    return entries


class IncidentToolkit:
    """Deterministic tools exposed to the IncidentIQ agent."""

    def __init__(self, entries: list[LogEntry]) -> None:
        self.entries = entries
        self.trace: list[TraceStep] = []
        self._step_counter = 0

    def _record(self, tool: str, inp: dict[str, Any], summary: str, t0: float) -> None:
        self._step_counter += 1
        self.trace.append(
            TraceStep(
                step=self._step_counter,
                tool=tool,
                input=inp,
                summary=summary,
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        )

    def log_stats(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        by_level = dict(Counter(e.level for e in self.entries))
        by_service = dict(Counter(e.svc for e in self.entries))
        errors_per_min: dict[str, int] = {}
        for e in self.entries:
            if e.level in ("ERROR", "CRITICAL", "FATAL") and len(e.ts) >= 16:
                minute = e.ts[:16]
                errors_per_min[minute] = errors_per_min.get(minute, 0) + 1

        res = {
            "total_lines": len(self.entries),
            "from": self.entries[0].ts if self.entries else None,
            "to": self.entries[-1].ts if self.entries else None,
            "by_level": by_level,
            "by_service": by_service,
            "errors_per_minute": errors_per_min,
        }
        self._record("log_stats", {}, f"total={res['total_lines']}, levels={by_level}", t0)
        return res

    def search_logs(
        self,
        keyword: str | None = None,
        level: str | None = None,
        service: str | None = None,
        limit: int = 12,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        filtered = self.entries
        if level:
            lvl = level.upper()
            filtered = [e for e in filtered if e.level == lvl]
        if service:
            filtered = [e for e in filtered if e.svc == service]
        if keyword:
            kw = keyword.lower()
            filtered = [e for e in filtered if kw in e.raw.lower()]

        matches = [{"line": e.line, "ts": e.ts, "level": e.level, "service": e.svc, "text": e.raw} for e in filtered[:limit]]
        res = {"total_matches": len(filtered), "lines": matches}
        self._record(
            "search_logs",
            {"keyword": keyword, "level": level, "service": service, "limit": limit},
            f"{len(filtered)} matches (returned {len(matches)})",
            t0,
        )
        return res

    def get_context(self, line: int, before: int = 5, after: int = 3) -> list[dict[str, Any]]:
        t0 = time.perf_counter()
        res = [
            {"line": e.line, "text": e.raw}
            for e in self.entries
            if line - before <= e.line <= line + after
        ]
        self._record("get_context", {"line": line, "before": before, "after": after}, f"{len(res)} lines", t0)
        return res

    def correlate_deploys(self, before_line: int | None = None) -> dict[str, Any]:
        t0 = time.perf_counter()
        candidates = []
        for e in self.entries:
            if before_line is not None and e.line > before_line:
                continue
            low = e.raw.lower()
            if any(k in low for k in DEPLOY_KEYWORDS):
                candidates.append({"line": e.line, "ts": e.ts, "service": e.svc, "text": e.raw})
        res = {"deploy_or_config_events": candidates[:10]}
        self._record("correlate_deploys", {"before_line": before_line}, f"{len(candidates)} events found", t0)
        return res

    def draft_remediation(self, severity: str, title: str, root_cause: str, action_type: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        plan = {
            "status": "pending_human_approval",
            "severity": severity,
            "title": title,
            "root_cause": root_cause,
            "recommended_action": action_type,
        }
        self._record("draft_remediation", {"severity": severity, "action_type": action_type}, f"Drafted {severity} plan", t0)
        return plan


TOOL_SCHEMAS = [
    {
        "name": "log_stats",
        "description": "Get an overview of log counts by level and service, time range, and errors per minute. Call first.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "search_logs",
        "description": "Search log lines by keyword (case-insensitive) with optional level and service filter. Returns line numbers.",
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "level": {"type": "string"},
                "service": {"type": "string"},
                "limit": {"type": "number"},
            },
        },
    },
    {
        "name": "get_context",
        "description": "Get log lines around a specific line number to see what happened just before or after an error.",
        "input_schema": {
            "type": "object",
            "properties": {
                "line": {"type": "number"},
                "before": {"type": "number"},
                "after": {"type": "number"},
            },
            "required": ["line"],
        },
    },
    {
        "name": "correlate_deploys",
        "description": "Find deployment, release, or configuration change events before a given line number.",
        "input_schema": {
            "type": "object",
            "properties": {"before_line": {"type": "number"}},
        },
    },
    {
        "name": "draft_remediation",
        "description": "Draft a structured remediation and ticket plan for human-in-the-loop approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "severity": {"type": "string"},
                "title": {"type": "string"},
                "root_cause": {"type": "string"},
                "action_type": {"type": "string"},
            },
            "required": ["severity", "title", "root_cause", "action_type"],
        },
    },
]


SYSTEM_PROMPT = """You are IncidentIQ, an on-call incident investigation agent.
Investigate the loaded logs using tools only — never guess or fabricate line numbers.
Follow this workflow:
1. Call `log_stats` to understand volume, services, and error spikes.
2. Call `search_logs` with `level="ERROR"` (and `"WARN"` if needed) to find the first error.
3. Call `get_context` around the first error and `correlate_deploys` to identify recent deploys or config changes.
4. Call `draft_remediation` to prepare a human-in-the-loop action plan.
5. Respond in this exact Markdown format:
## Severity
(P1/P2/P3 + reason)
## Root Cause
(cite exact evidence lines with line numbers)
## Immediate Fix
(numbered steps, fastest first, include rollback)
## Prevention
(2-3 bullets)
## Ticket Draft
(Title, Impact, Timeline, Suggested owner)
"""


def _execute_tool(toolkit: IncidentToolkit, name: str, args: dict[str, Any]) -> Any:
    if name == "log_stats":
        return toolkit.log_stats()
    if name == "search_logs":
        return toolkit.search_logs(**args)
    if name == "get_context":
        return toolkit.get_context(**args)
    if name == "correlate_deploys":
        return toolkit.correlate_deploys(**args)
    if name == "draft_remediation":
        return toolkit.draft_remediation(**args)
    raise ValueError(f"Unknown tool: {name}")


def _run_offline_demo_agent(toolkit: IncidentToolkit) -> tuple[str, dict[str, Any]]:
    """Deterministic fallback agent that executes real tools on the parsed logs."""
    stats = toolkit.log_stats()
    errors = toolkit.search_logs(level="ERROR", limit=10)
    first_err = errors["lines"][0] if errors["lines"] else None
    deploys = toolkit.correlate_deploys(before_line=first_err["line"] if first_err else None)
    if first_err:
        toolkit.get_context(line=first_err["line"], before=4, after=2)

    deploy_ev = deploys["deploy_or_config_events"][0] if deploys["deploy_or_config_events"] else None
    err_count = stats["by_level"].get("ERROR", 0) + stats["by_level"].get("CRITICAL", 0)
    severity = "P1" if err_count >= 5 else ("P2" if err_count >= 1 else "P3")

    if deploy_ev and first_err:
        title = f"{first_err['service']}: Incident triggered after deploy/config change"
        root_cause = (
            f"Deploy/config change at line {deploy_ev['line']} (`{deploy_ev['text']}`) "
            f"preceded errors starting at line {first_err['line']} (`{first_err['text']}`)."
        )
        action_type = f"Rollback {deploy_ev['service']} / revert config change"
    elif first_err:
        title = f"{first_err['service']}: Elevated error rate ({err_count} errors)"
        root_cause = f"Errors detected starting at line {first_err['line']} (`{first_err['text']}`)."
        action_type = f"Inspect & restart {first_err['service']}"
    else:
        title = "No critical errors detected in logs"
        root_cause = "No ERROR or CRITICAL log entries were found."
        action_type = "No immediate action required"

    remediation = toolkit.draft_remediation(
        severity=severity,
        title=title,
        root_cause=root_cause,
        action_type=action_type,
    )

    report = (
        f"## Severity\n{severity} — {err_count} error(s) across {len(stats['by_service'])} service(s) "
        f"between `{stats['from']}` and `{stats['to']}`.\n\n"
        f"## Root Cause\n- {root_cause}\n\n"
        f"## Immediate Fix\n1. {action_type}.\n2. Verify error rate drops in `log_stats`.\n3. Monitor affected service health.\n\n"
        f"## Prevention\n- Add automated pre-deploy config validation.\n- Configure canary alerts on error-per-minute spikes.\n\n"
        f"## Ticket Draft\n- **Title:** {title}\n- **Impact:** {err_count} errors logged\n"
        f"- **Timeline:** {stats['from']} → {stats['to']}\n"
        f"- **Suggested Owner:** {first_err['service'] if first_err else 'platform-oncall'} team"
    )
    return report, remediation


def run_investigation(
    logs_text: str,
    api_key: str | None = None,
    model: str | None = None,
    demo_mode: bool = False,
) -> dict[str, Any]:
    """Run the IncidentIQ investigation agent and return report, trace, stats, and remediation."""
    t_start = time.perf_counter()
    entries = parse_logs(logs_text)
    if not entries:
        raise ValueError("No valid log lines found.")

    toolkit = IncidentToolkit(entries)
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    groq_model = os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
    resolved_key = (api_key or os.getenv("ANTHROPIC_API_KEY") or "").strip()
    resolved_model = model or os.getenv("ANTHROPIC_MODEL") or "claude-sonnet-4-20250514"

    remediation_plan: dict[str, Any] | None = None
    mode_used = "offline_demo"
    model_used = "IncidentIQ-Offline-Engine"
    final_text = ""

    if groq_key and not demo_mode and Groq is not None:
        mode_used = "groq_live"
        model_used = groq_model
        client = Groq(api_key=groq_key)
        groq_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["input_schema"],
                },
            }
            for t in TOOL_SCHEMAS
        ]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Investigate the loaded logs using your tools and produce the incident report."},
        ]
        for _ in range(12):
            resp = None
            for attempt in range(3):
                try:
                    resp = client.chat.completions.create(
                        model=groq_model,
                        messages=messages,
                        tools=groq_tools,
                        tool_choice="auto",
                        max_tokens=1024,
                    )
                    break
                except Exception as exc:
                    if ("429" in str(exc) or "rate_limit" in str(exc).lower()) and attempt < 2:
                        time.sleep(2.5)
                        continue
                    raise
            msg = resp.choices[0].message
            if msg.content:
                final_text = msg.content
            if not msg.tool_calls:
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    out = _execute_tool(toolkit, tc.function.name, args)
                    if tc.function.name == "draft_remediation":
                        remediation_plan = out
                    content_str = json.dumps(out)
                except Exception as exc:  # pragma: no cover
                    content_str = f"Error: {exc}"
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": content_str})
    elif resolved_key and not demo_mode and anthropic is not None:
        mode_used = "anthropic_live"
        model_used = resolved_model
        client = anthropic.Anthropic(api_key=resolved_key)
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": "Investigate the loaded logs using your tools and produce the incident report."}
        ]
        for _ in range(12):
            resp = client.messages.create(
                model=resolved_model,
                max_tokens=2000,
                system=SYSTEM_PROMPT,
                tools=TOOL_SCHEMAS,
                messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            tool_uses = [b for b in resp.content if b.type == "tool_use"]
            text_blocks = [b.text for b in resp.content if b.type == "text"]
            if text_blocks:
                final_text = "\n".join(text_blocks)
            if not tool_uses:
                break

            tool_results = []
            for tu in tool_uses:
                try:
                    out = _execute_tool(toolkit, tu.name, tu.input or {})
                    if tu.name == "draft_remediation":
                        remediation_plan = out
                    content_str = json.dumps(out)
                except Exception as exc:  # pragma: no cover
                    content_str = f"Error: {exc}"
                tool_results.append({"type": "tool_result", "tool_use_id": tu.id, "content": content_str})
            messages.append({"role": "user", "content": tool_results})
    else:
        final_text, remediation_plan = _run_offline_demo_agent(toolkit)

    elapsed_s = round(time.perf_counter() - t_start, 2)
    return {
        "mode": mode_used,
        "model": model_used,
        "elapsed_seconds": elapsed_s,
        "report_markdown": final_text,
        "remediation": remediation_plan,
        "trace": [
            {
                "step": s.step,
                "tool": s.tool,
                "input": s.input,
                "summary": s.summary,
                "duration_ms": s.duration_ms,
            }
            for s in toolkit.trace
        ],
    }
