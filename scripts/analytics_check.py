"""Check the analytics subagent against the local warehouse. No network, no real model.

Run scripts/smoke.py first. The model path is tested against a local server that
returns fixed replies, so it checks our handling of a reply, not a model's judgement.
"""

from __future__ import annotations

import dataclasses
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import preflight

preflight.require_import("duckdb")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in list(os.environ):
    if name.startswith(("OPENROUTER_", "LANGFUSE_")) or name == "AGENT_PROVIDER":
        del os.environ[name]

from agent.config import load_settings  # noqa: E402
from agent.context import ContextError, load_contexts, parse  # noqa: E402
from agent.subagents.analytics import ask, to_text  # noqa: E402

FIXTURE = ROOT / "agent" / "evals" / "analytics.json"
NO_ANSWER_KEYS = {
    "status", "question", "reason_code", "missing", "checked", "closest_available", "trace_id",
}
problems: list[str] = []


def expect(ok: bool, label: str, detail: object = "") -> None:
    print(f"{'pass' if ok else 'FAIL'} {label}{'' if ok else f': {detail}'}")
    if not ok:
        problems.append(label)


def check_contexts(cases: list[dict]) -> None:
    contexts = load_contexts()
    ids = {case["id"] for case in cases}
    for context in contexts:
        missing = set(context.meta.get("eval_ids") or []) - ids
        expect(not missing, f"context {context.id} eval_ids exist", missing)
    try:
        parse("---\nid: x\n---\n", "x.md")
        expect(False, "incomplete context file is rejected")
    except ContextError:
        expect(True, "incomplete context file is rejected")


def check_questions(cases: list[dict], settings) -> None:
    for case in cases:
        result = ask(case["question"], offline=True, settings=settings).model_dump()
        files = result.get("context_files") or [result.get("context_file")]
        if result["status"] == "no_answer":
            files = result["checked"]["context_files"]
        ok = (
            result["status"] == case["status"]
            and result.get("rows") == case.get("rows")
            and result.get("reason_code") == case.get("reason_code")
            and (not case["context"] or f"warehouse/context/{case['context']}.md" in files)
        )
        expect(ok, case["id"], result)
        if result["status"] == "no_answer":
            expect(
                set(result) == NO_ANSWER_KEYS
                and set(result["checked"]) == {"context_files", "models", "sql"}
                and bool(result["trace_id"]),
                f"{case['id']} matches the intake shape",
                sorted(result),
            )


def check_model_path(settings) -> None:
    seen: list[dict] = []
    reply: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(reply["http"])
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            message = {"role": "assistant", "content": "Revenue was 999."}
            if reply["calls"]:
                # The last reply repeats, so a retry gets the same bad plan again.
                calls = reply["calls"]
                tool, arguments = calls.pop(0) if len(calls) > 1 else calls[0]
                function = {"name": tool, "arguments": json.dumps(arguments)}
                message["tool_calls"] = [{"id": "1", "type": "function", "function": function}]
            finish = "tool_calls" if reply["calls"] else "stop"
            choice = {"index": 0, "finish_reason": finish, "message": message}
            body = {"id": "1", "object": "chat.completion", "created": 0, "model": "stub", "provider": "stub"}
            self.wfile.write(json.dumps({**body, "choices": [choice]}).encode())

        def log_message(self, *args) -> None:
            del args

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["OPENROUTER_KEY"] = "local-test-key"
    settings = dataclasses.replace(settings, base_url=f"http://127.0.0.1:{server.server_port}")

    def model(*calls: tuple[str, dict], http: int = 200) -> dict:
        reply.update(calls=list(calls), http=http)
        return ask("a question", settings=settings).model_dump()

    plan = {"context_id": "sales_pipeline", "metric": "open_pipeline_amount"}
    good = ("submit_plan", {**plan, "filters": {"source_system": ["salesforce"]}})
    wrong_case = ("submit_plan", {**plan, "filters": {"source_system": ["Salesforce"]}})
    try:
        result = model(good)
        expect(result.get("rows") == [[62000]], "model plan is run", result)
        sent = json.dumps(seen[-1])
        expect("Closed Won" in sent and "submit_plan" in sent, "model is sent the context files")
        expect("Avery" not in sent and "62000" not in sent, "model is not sent any rows")
        result = model(wrong_case, good)
        expect(result.get("rows") == [[62000]], "model may correct a rejected plan once", result)
        gap = {"reason_code": "missing_data", "missing": "No headcount."}
        result = model(("submit_no_answer", gap))
        expect(
            result["status"] == "no_answer" and len(result["checked"]["context_files"]) == 3,
            "model no_answer is passed on",
            result,
        )
        result = model(("submit_clarification", {"ask": "Which year?"}))
        expect(result["status"] == "needs_clarification", "model question is passed on", result)
        bad = {
            "wrong-case value": wrong_case[1],
            "SQL in a value": {**plan, "filters": {"source_system": ["x') or true --"]}},
            "unknown filter": {**plan, "filters": {"region": ["emea"]}},
            "unknown metric": {**plan, "metric": "sum(amount)"},
            "unknown file": {**plan, "context_id": "hr"},
            "missing grouping": {**plan, "context_id": "customers", "metric": "customer_revenue"},
            "period on a snapshot": {**plan, "start": "2026-01-01", "end": "2026-02-01"},
            "bad date": {**plan, "start": "January", "end": "2026-02-01"},
            "extra field": {**plan, "sql": "select 1"},
        }
        for label, arguments in bad.items():
            seen.clear()
            result = model(("submit_plan", arguments))
            expect(
                result["status"] == "error" and len(seen) == 2,
                f"rejected after one retry: {label}",
                result,
            )
        result = model(("submit_no_answer", {**gap, "reason_code": "other"}))
        expect(result["status"] == "error", "rejected: unknown reason", result)
        result = model()
        expect(result["status"] == "error", "rejected: answer without a plan", result)
        result = model(good, http=400)
        expect(result["status"] == "error", "failed model call is an error", result)
        expect("local-test-key" not in json.dumps(result), "error does not show the key")
    finally:
        del os.environ["OPENROUTER_KEY"]
        server.shutdown()


def main() -> None:
    settings = load_settings()
    if not settings.db_path.exists():
        sys.exit(f"missing {settings.db_path}. Run: python scripts/smoke.py")
    cases = json.loads(FIXTURE.read_text())["cases"]
    with tempfile.TemporaryDirectory() as folder:
        settings = dataclasses.replace(settings, trace_path=Path(folder) / "ask.jsonl")
        check_contexts(cases)
        check_questions(cases, settings)
        check_model_path(settings)
        absent = dataclasses.replace(settings, db_path=Path(folder) / "absent.duckdb")
        result = ask("What is total revenue?", offline=True, settings=absent)
        expect(result.status == "error", "missing warehouse is an error", to_text(result))
    if problems:
        sys.exit(f"analytics check failed: {len(problems)}")
    print(f"analytics ok {len(cases)} questions")


if __name__ == "__main__":
    main()
