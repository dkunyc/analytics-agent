"""Analytics subagent: a business question in, a structured result out.

    python -m agent.subagents.analytics "What was revenue in January 2026?"

A planner picks one context file and names a metric, grouping, filters and period
from it. This module checks those names, builds the SQL from the file, and runs it
through the read-only SqlTool. With no OPENROUTER_KEY it uses the keyword planner.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import date, timedelta
from typing import Any

# Set before the import: no start-up banner, and no daily call home for a newer version.
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

from pydantic_ai import Agent, ModelRetry, ToolOutput
from pydantic_ai.exceptions import AgentRunError, UnexpectedModelBehavior, UserError
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider as PydanticOpenRouterProvider

from agent.config import Settings, load_settings
from agent.context import Context, ContextError, load_contexts
from agent.contracts import (
    AnalyticsResult,
    Answer,
    CannotAnswer,
    Checked,
    Clarify,
    Decision,
    Failure,
    NeedsClarification,
    NoAnswer,
    Plan,
)
from agent.provider import OfflineProvider, OpenRouterProvider
from agent.sql_tool import SqlFailed, SqlRejected, SqlTool, WarehouseError
from agent.subagents import keyword_planner
from agent.trace import new_record, redact, write_trace
from agent.workflow import build_provider
from ingestion.config import ROOT

PROMPT = ROOT / "agent" / "prompts" / "analytics.md"
KEYWORD_PLANNER = "keyword-planner"


class PlanError(ValueError):
    """The planner returned something the context files do not allow."""


def _planner(contexts: list[Context]) -> Agent[None, Decision]:
    """One model call that ends in one of three typed decisions."""
    by_id = {context.id: context for context in contexts}
    files = "\n\n".join(
        f'<context_file id="{c.id}">\n{(ROOT / c.path).read_text()}</context_file>'
        for c in contexts
    )
    agent = Agent(
        output_type=[
            ToolOutput(Plan, name="submit_plan"),
            ToolOutput(CannotAnswer, name="submit_no_answer"),
            ToolOutput(Clarify, name="submit_clarification"),
        ],
        instructions=f"{PROMPT.read_text()}\n{files}",
        retries=1,
    )

    @agent.output_validator
    def allowed(decision: Decision) -> Decision:
        # A plan the context file does not allow goes back to the model once.
        try:
            _check_decision(decision, by_id)
        except PlanError as exc:
            raise ModelRetry(str(exc)) from exc
        return decision

    return agent


def _check_decision(decision: Decision, by_id: dict[str, Context]) -> None:
    named = [decision.context_id] if isinstance(decision, Plan) else decision.context_ids
    unknown = [name for name in named if name not in by_id]
    if unknown:
        raise PlanError(f"no context file {unknown}. Use one of {list(by_id)}")
    if isinstance(decision, Plan):
        build_sql(decision, by_id[decision.context_id])


def _model_decision(
    provider: OpenRouterProvider, question: str, contexts: list[Context]
) -> tuple[Decision, dict[str, int]]:
    # The key is passed in because the library would otherwise read OPENROUTER_API_KEY.
    model = OpenRouterModel(
        provider.model,
        provider=PydanticOpenRouterProvider(api_key=provider.api_key, base_url=provider.base_url),
    )
    try:
        run = _planner(contexts).run_sync(
            question, model=model, model_settings={"timeout": provider.timeout_s}
        )
    except UnexpectedModelBehavior as exc:
        raise PlanError(f"the model did not return a usable plan: {exc}") from exc
    except (AgentRunError, UserError) as exc:
        raise PlanError(f"the model call failed: {exc}") from exc
    usage = run.usage
    tokens = {
        "prompt": usage.input_tokens,
        "completion": usage.output_tokens,
        "total": usage.input_tokens + usage.output_tokens,
    }
    return run.output, tokens


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def build_sql(plan: Plan, context: Context) -> str:
    """Use only names and expressions that the context file declares."""

    def require(ok: object, problem: str) -> None:
        if not ok:
            raise PlanError(f"{context.path}: {problem}")

    metric = context.metrics.get(plan.metric)
    require(metric, f"no metric {plan.metric!r}")
    needed = metric.get("requires")
    require(not needed or needed == plan.group_by, f"{plan.metric} must be grouped by {needed}")
    require(not plan.group_by or plan.group_by in context.dimensions, f"no {plan.group_by!r}")
    require(not (plan.group_by and plan.by_month), "group by month or by a dimension, not both")
    dated = plan.start or plan.end or plan.by_month
    require(not dated or context.time_dimension, "has no dates to filter or group by")
    require(bool(plan.start) == bool(plan.end), "a period needs a start and an end")
    require(not plan.start or plan.start < plan.end, "a period must end after it starts")
    require(plan.top is None or plan.group_by, "top needs a dimension to rank")

    where = list(metric.get("filters") or [])
    for name, values in plan.filters.items():
        dimension = context.dimensions.get(name) or {}
        known = dimension.get("values") or {}
        require(values and all(value in known for value in values), f"{name} has no value in {values}")
        where.append(f"{dimension['column']} in ({', '.join(_quote(v) for v in values)})")
    if plan.start:
        where.append(f"{context.time_dimension} >= date '{plan.start}'")
        where.append(f"{context.time_dimension} < date '{plan.end}'")

    select, group, order = [], [], ""
    if plan.by_month:
        group = [f"strftime({context.time_dimension}, '%Y-%m')"]
        select = [f"{group[0]} as month"]
        order = "order by month"
    elif plan.group_by:
        dimension = context.dimensions[plan.group_by]
        column = dimension["column"]
        group = [column] + ([dimension["key"]] if dimension.get("key") else [])
        select = [f"{column} as {plan.group_by}"]
        order = f"order by {metric['name']} desc, {plan.group_by}"
    lines = [f"select {', '.join([*select, metric['sql'] + ' as ' + metric['name']])}"]
    lines.append(f"from {context.model}")
    if where:
        lines.append("where " + " and ".join(where))
    if group:
        lines.append("group by " + ", ".join(group))
    if plan.top:
        # rank() keeps ties, so a shared first place is not hidden.
        lines.append(f"qualify rank() over (order by {metric['sql']} desc) <= {plan.top}")
    if order:
        lines.append(order)
    return "\n".join(lines)


def _number(value: Any, unit: str) -> str:
    return f"{value:,.2f}" if unit == "amount" else f"{value:,.0f}"


def _describe(plan: Plan, metric: dict[str, Any]) -> str:
    """Say what was measured, so a wrong reading of the question is visible."""
    text = metric["label"]
    scope = [f"{name.replace('_', ' ')} {' or '.join(v)}" for name, v in plan.filters.items()]
    if plan.start:
        scope.append(f"{plan.start} to {plan.end - timedelta(days=1)}")
    if scope:
        text += f" ({'; '.join(scope)})"
    if plan.by_month:
        text += " by month"
    elif plan.group_by:
        text += f" by {plan.group_by.replace('_', ' ')}"
        if plan.top:
            text += f", top {plan.top}"
    return text


def _run(question: str, plan: Plan, context: Context, tool: SqlTool) -> AnalyticsResult:
    sql = build_sql(plan, context)
    first = last = as_of = None
    span = [context.time_dimension or "null", context.meta.get("as_of_column") or "null"]
    row = tool.query(
        f"select cast(min({span[0]}) as date), cast(max({span[0]}) as date), max({span[1]}) "
        f"from {context.model}"
    )["rows"][0]
    first, last, as_of = row
    if plan.start and first and not (plan.start <= date.fromisoformat(last) and plan.end > date.fromisoformat(first)):
        return NeedsClarification(
            question=question,
            ask=f"The data only covers {first} to {last}. Which period in that range do you want?",
            context_files=[context.path],
        )
    payload = tool.query(sql)
    metric = context.metrics[plan.metric]
    heading = _describe(plan, metric)
    if plan.group_by or plan.by_month:
        lines = [f"- {name}: {_number(value, metric['unit'])}" for name, value in payload["rows"]]
        text = "\n".join([f"{heading}:", *(lines or ["- no matching rows"])])
    else:
        text = f"{heading}: {_number(payload['rows'][0][0], metric['unit'])}"

    warnings = []
    if context.meta.get("synthetic"):
        warnings.append("The data is made up. These are not real business figures.")
    if metric["unit"] == "amount":
        warnings.append("The data does not record a currency.")
    if plan.start and (str(plan.start) < first or str(plan.end - timedelta(days=1)) > last):
        warnings.append(f"The data covers {first} to {last}, which is not the whole period.")
    if payload["truncated"]:
        warnings.append("The list was cut short because it reached the size limit.")
    return Answer(
        question=question,
        answer=text,
        columns=payload["columns"],
        rows=payload["rows"],
        metric=plan.metric,
        context_id=context.id,
        context_file=context.path,
        models=[context.model],
        sql=[sql],
        data_as_of=as_of,
        warnings=warnings,
    )


def _finish(
    question: str, decision: Decision, contexts: list[Context], tool: SqlTool
) -> AnalyticsResult:
    by_id = {context.id: context for context in contexts}
    if isinstance(decision, Clarify):
        return NeedsClarification(
            question=question,
            ask=decision.ask,
            context_files=[by_id[i].path for i in decision.context_ids],
        )
    if isinstance(decision, CannotAnswer):
        checked = [by_id[i] for i in decision.context_ids or by_id]
        return NoAnswer(
            question=question,
            reason_code=decision.reason_code,
            missing=decision.missing,
            checked=Checked(
                context_files=[context.path for context in checked],
                models=[context.model for context in checked],
            ),
            closest_available=decision.closest_available,
        )
    return _run(question, decision, by_id[decision.context_id], tool)


def to_text(result: AnalyticsResult) -> str:
    if isinstance(result, Answer):
        source = f"Source: {result.models[0]}, using {result.context_file}"
        if result.data_as_of:
            source += f", data as of {result.data_as_of[:10]}"
        return "\n".join([result.answer, source, *result.warnings])
    if isinstance(result, NoAnswer):
        text = f"I can't answer that from the data we have. {result.missing}"
        if result.closest_available:
            text += f"\nThe closest question I can answer: {result.closest_available}"
        return text
    if isinstance(result, NeedsClarification):
        return result.ask
    return f"Something went wrong, so I have no answer. {result.error}"


def ask(question: str, *, offline: bool | None = None, settings: Settings | None = None) -> AnalyticsResult:
    settings = settings or load_settings()
    question = question.strip()
    started, clock = time.time(), time.perf_counter()
    model, tokens = KEYWORD_PLANNER, None
    if not question:
        return NeedsClarification(question="", ask="What would you like to know?")
    tool = SqlTool(settings.db_path, settings.row_limit, settings.timeout_ms, settings.max_bytes)
    try:
        contexts = load_contexts()
        provider = build_provider(settings, offline=offline)
        if isinstance(provider, OfflineProvider):
            decision = keyword_planner.plan(question, contexts)
        else:
            model = provider.model
            decision, tokens = _model_decision(provider, question, contexts)
        result = _finish(question, decision, contexts, tool)
    except (
        ContextError, PlanError, SqlFailed, SqlRejected, WarehouseError, RuntimeError, OSError
    ) as exc:
        result = Failure(question=question, error=redact(str(exc)))

    sql = result.sql if isinstance(result, Answer) else []
    rows = len(result.rows) if isinstance(result, Answer) else 0
    record = new_record(
        question=question,
        sql=sql,
        rows_returned=rows,
        answer=to_text(result),
        model=model,
        latency_ms=(time.perf_counter() - clock) * 1000,
        tokens=tokens,
        calls=[{"sql": statement, "rows_returned": rows, "error": None} for statement in sql],
    )
    record["status"] = result.status
    result.trace_id = record["id"]
    write_trace(
        settings.trace_path,
        record,
        started=started,
        ended=time.time(),
        langfuse_timeout_s=settings.langfuse_timeout_s,
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.subagents.analytics")
    parser.add_argument("question", nargs="+")
    parser.add_argument("--offline", action="store_true", help="use the keyword planner")
    parser.add_argument("--json", action="store_true", help="print the structured result")
    args = parser.parse_args(argv)
    result = ask(" ".join(args.question), offline=True if args.offline else None)
    print(result.model_dump_json(indent=2) if args.json else to_text(result))
    return 1 if isinstance(result, Failure) else 0


if __name__ == "__main__":
    sys.exit(main())
