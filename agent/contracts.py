"""Types passed between the planners, the analytics subagent and the intake agent."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# Shared with docs/intake.md. A no_answer with one of these codes may become a ticket.
ReasonCode = Literal["no_context", "undefined_metric", "missing_data", "wrong_grain"]


class _Decision(BaseModel):
    """What a planner may return. Unknown fields are rejected, not ignored."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Plan(_Decision):
    """Run one metric from one context file. Use names from that file only, never SQL."""

    context_id: str
    metric: str
    group_by: str | None = Field(None, description="A dimension name")
    by_month: bool = False
    filters: dict[str, list[str]] = Field(
        default_factory=dict, description="Dimension name to a list of its values"
    )
    start: date | None = Field(None, description="First day included")
    end: date | None = Field(None, description="First day not included")
    top: int | None = Field(None, ge=1, description="How many to keep. Needs group_by")


class CannotAnswer(_Decision):
    """The available data cannot answer this."""

    reason_code: ReasonCode
    missing: str = Field(min_length=1, description="One sentence on what is not there")
    context_ids: list[str] = Field(default_factory=list, description="The files you checked")
    closest_available: str | None = Field(None, description="Nearest question you could answer")


class Clarify(_Decision):
    """The stakeholder has to say what they mean. This is not a gap in the data."""

    ask: str = Field(min_length=1, description="One question for the stakeholder")
    context_ids: list[str] = Field(default_factory=list)


Decision = Plan | CannotAnswer | Clarify


class Checked(BaseModel):
    context_files: list[str] = []
    models: list[str] = []
    sql: list[str] = []


class Result(BaseModel):
    question: str
    trace_id: str | None = None


class Answer(Result):
    status: Literal["answer"] = "answer"
    answer: str
    columns: list[str]
    rows: list[list[Any]]
    metric: str
    context_id: str
    context_file: str
    models: list[str]
    sql: list[str]
    data_as_of: str | None
    warnings: list[str] = []


class NoAnswer(Result):
    """The intake agent reads this shape. See docs/analytics-subagent.md."""

    status: Literal["no_answer"] = "no_answer"
    reason_code: ReasonCode
    missing: str
    checked: Checked
    closest_available: str | None = None


class NeedsClarification(Result):
    status: Literal["needs_clarification"] = "needs_clarification"
    ask: str
    context_files: list[str] = []


class Failure(Result):
    """Something broke. Do not file it as a gap in the data."""

    status: Literal["error"] = "error"
    error: str


AnalyticsResult = Answer | NoAnswer | NeedsClarification | Failure
