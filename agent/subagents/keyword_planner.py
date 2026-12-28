"""Keyword planner that needs no model and no network.

It only answers when every meaningful word in the question is accounted for by one
context file. Any word it cannot place stops the answer, so it refuses more often
than a language model would, and it does not silently drop part of a question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from agent.context import Context
from agent.contracts import CannotAnswer, Clarify, Decision, Plan

FILLER = set(
    """a an and are as at across be been can could did do does by during for from get
    give had has have how i in is it many me much of on our out please show tell than
    that the their there they this to total us was we were what what's whats which who
    with you your amount number overall currently now made placed all""".split()
)
# Words that change the meaning but that this planner cannot turn into a query.
UNSUPPORTED = set(
    """not no without excluding except exclude average avg mean median percent percentage
    share ratio growth trend change compare compared versus vs over under above below more
    less least between before after since until last previous next yesterday today week
    weekly daily month months quarter quarterly year yearly ago recent recently or if why lowest
    smallest fewest bottom worst""".split()
)
RELATIVE_TIME = set(
    """last previous yesterday today week weekly daily month months quarter quarterly year yearly ago
    recent recently since until before after""".split()
)
MONTHS = {
    name: i
    for i, name in enumerate(
        """january february march april may june july august september october november
        december""".split(),
        1,
    )
}
SUPERLATIVE = {"highest", "most", "largest", "biggest", "best", "top"}
GROUP_WORDS = {"by", "per", "each", "every", "which", "top"}


@dataclass
class Reading:
    """How one context file reads the question."""

    context: Context
    metrics: list[str] = field(default_factory=list)
    filters: dict[str, list[str]] = field(default_factory=dict)
    group_by: str | None = None
    gaps: list[dict] = field(default_factory=list)
    ambiguous: list[dict] = field(default_factory=list)
    leftover: list[str] = field(default_factory=list)


def words(question: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9'_-]*", question.lower().replace("\u2019", "'"))


def _take(tokens: list[str | None], phrases: list[tuple[str, object]]) -> list[tuple[int, object]]:
    """Consume matching phrases, longest first, and return (position, payload)."""
    found = []
    split = [(phrase.lower().split(), payload) for phrase, payload in phrases]
    for phrase, payload in sorted(split, key=lambda item: -len(item[0])):
        for i in range(len(tokens) - len(phrase) + 1):
            if tokens[i : i + len(phrase)] == phrase:
                found.append((i, payload))
                tokens[i : i + len(phrase)] = [None] * len(phrase)
    return found


def take_period(tokens: list[str]) -> tuple[list[str], tuple[date, date] | None, bool, str | None]:
    """Return remaining words, (start, end), by_month, and an ask when the period is unclear."""
    rest: list[str] = []
    periods: list[tuple[date, date]] = []
    by_month = False
    ask = None
    i = 0
    while i < len(tokens):
        token = tokens[i]
        following = tokens[i + 1] if i + 1 < len(tokens) else ""
        if token in ("by", "per", "each", "every", "which") and following == "month":
            by_month = True
            i += 2
        elif token == "monthly":
            by_month = True
            i += 1
        elif token in MONTHS and re.fullmatch(r"20\d\d", following):
            year, month = int(following), MONTHS[token]
            periods.append((date(year, month, 1), date(year + month // 12, month % 12 + 1, 1)))
            i += 2
        elif token in MONTHS:
            ask = f"Which year do you mean for {token.capitalize()}?"
            i += 1
        elif re.fullmatch(r"20\d\d", token):
            periods.append((date(int(token), 1, 1), date(int(token) + 1, 1, 1)))
            i += 1
        else:
            rest.append(token)
            i += 1
    if len(periods) > 1:
        ask = "I can answer one period at a time. Which one do you want first?"
    return rest, periods[0] if periods else None, by_month, ask


def read(context: Context, tokens: list[str]) -> Reading:
    reading = Reading(context)
    left: list[str | None] = list(tokens)

    gaps = [(term, gap) for gap in context.meta.get("not_covered") or [] for term in gap["synonyms"]]
    reading.gaps = [gap for _, gap in _take(left, gaps)]

    # A named value ("returned", "Salesforce") is a row filter.
    values = [
        (term, (name, value))
        for name, dimension in context.dimensions.items()
        for value, terms in (dimension.get("values") or {}).items()
        for term in terms
    ]
    for _, (name, value) in sorted(_take(left, values), key=lambda item: item[0]):
        chosen = reading.filters.setdefault(name, [])
        if value not in chosen:
            chosen.append(value)
    # Close the gaps so "open Salesforce amount" still reads as "open amount".
    left = [token for token in left if token is not None]

    # A dimension is a grouping only after a word such as "by" or "which".
    for name, dimension in context.dimensions.items():
        for term in sorted(dimension["synonyms"], key=len, reverse=True):
            size = len(term.split())
            for i in range(1, len(left) - size + 1):
                before = left[i - 1]
                counted = str(before).isdigit() and i > 1 and left[i - 2] in ("top", "which")
                if left[i : i + size] == term.split() and (before in GROUP_WORDS or counted):
                    reading.group_by = name
                    left[i : i + size] = [None] * size
                    if before in GROUP_WORDS - SUPERLATIVE:
                        left[i - 1] = None

    metrics = [(term, name) for name, m in context.metrics.items() for term in m["synonyms"]]
    reading.metrics = list(dict.fromkeys(name for _, name in _take(left, metrics)))

    if reading.metrics:
        # "pipeline across opportunities and deals": these only name the rows.
        _take(left, [(term, None) for term in context.meta.get("row_names") or []])
    unclear = [
        (term, item) for item in context.meta.get("ambiguous") or [] for term in item["synonyms"]
    ]
    reading.ambiguous = [item for _, item in _take(left, unclear)]

    # "orders with status completed": the column name adds nothing beside its value.
    _take(left, [(t, n) for n in reading.filters for t in context.dimensions[n]["synonyms"]])
    reading.leftover = [token for token in left if token and token not in FILLER]
    return reading


def plan(question: str, contexts: list[Context]) -> Decision:
    tokens, period, by_month, period_ask = take_period(words(question))
    readings = [read(context, tokens) for context in contexts]

    top = None
    for reading in readings:
        rest = reading.leftover
        ranked = [word for word in rest if word in SUPERLATIVE]
        if ranked and reading.group_by:
            counts = [word for word in rest if word.isdigit() and int(word) > 0]
            # "Which customer" wants one name. "Top customers" with no number wants the ranked list.
            names = reading.context.dimensions[reading.group_by]["synonyms"]
            plural = any(word in names and word.endswith("s") for word in tokens)
            top = int(counts[0]) if counts else None if plural else 1
            reading.leftover = [w for w in rest if w not in ranked and w not in counts[:1]]

    def allowed(reading: Reading) -> bool:
        needed = reading.context.metrics[reading.metrics[0]].get("requires")
        return not needed or needed == reading.group_by

    known = [r for r in readings if r.metrics or r.gaps or r.ambiguous]
    if not known:
        return CannotAnswer(
            reason_code="no_context",
            missing="No context file covers this question.",
            context_ids=[context.id for context in contexts],
        )

    clean = [
        r
        for r in known
        if len(r.metrics) == 1 and not r.leftover and not r.gaps and allowed(r)
    ]
    if len(clean) > 1:
        choices = " or ".join(
            r.context.metrics[r.metrics[0]]["label"].lower() for r in clean
        )
        return Clarify(ask=f"Do you mean {choices}?", context_ids=[r.context.id for r in clean])
    if clean:
        best = clean[0]
        context, metric = best.context, best.metrics[0]
        example = context.metrics[metric]["example"]
        if best.ambiguous:
            return Clarify(ask=best.ambiguous[0]["ask"], context_ids=[context.id])
        if (period or by_month or period_ask) and not context.time_dimension:
            return CannotAnswer(
                reason_code="wrong_grain",
                missing=context.meta["time_missing"],
                context_ids=[context.id],
                closest_available=example,
            )
        if period_ask:
            return Clarify(ask=period_ask, context_ids=[context.id])
        if by_month and best.group_by:
            return Clarify(
                ask="I can split by month or by one other field. Which one?",
                context_ids=[context.id],
            )
        return Plan(
            context_id=context.id,
            metric=metric,
            group_by=best.group_by,
            by_month=by_month,
            filters=best.filters,
            start=period[0] if period else None,
            end=period[1] if period else None,
            top=top,
        )

    # Something was recognised, but not the whole question. Explain the closest file.
    best = min(
        known,
        key=lambda r: (not r.metrics, bool(r.metrics) and not allowed(r), len(r.leftover)),
    )
    context = best.context
    metric = context.metrics[best.metrics[0]] if best.metrics else None
    example = metric["example"] if metric else next(iter(context.metrics.values()))["example"]
    if best.gaps:
        return CannotAnswer(
            reason_code=best.gaps[0]["reason_code"],
            missing=best.gaps[0]["missing"],
            context_ids=[context.id],
            closest_available=example,
        )
    if best.ambiguous:
        return Clarify(ask=best.ambiguous[0]["ask"], context_ids=[context.id])
    unknown = [word for word in best.leftover if word not in UNSUPPORTED | SUPERLATIVE]
    if not unknown:
        relative = [word for word in best.leftover if word in RELATIVE_TIME]
        if relative and not context.time_dimension:
            return CannotAnswer(
                reason_code="wrong_grain",
                missing=context.meta["time_missing"],
                context_ids=[context.id],
                closest_available=example,
            )
        if relative:
            return Clarify(
                ask="Which month or year do you mean, for example January 2026?",
                context_ids=[context.id],
            )
        if best.leftover:
            return Clarify(
                ask=f'I could not apply "{" ".join(best.leftover)}". Can you ask it another way, '
                f"for example: {example}",
                context_ids=[context.id],
            )
        if len(best.metrics) > 1:
            labels = " or ".join(context.metrics[m]["label"].lower() for m in best.metrics)
            return Clarify(
                ask=f"I can answer one at a time. Which first: {labels}?",
                context_ids=[context.id],
            )
        return Clarify(
            ask=f"Can you ask that another way, for example: {example}",
            context_ids=[context.id],
        )
    return CannotAnswer(
        reason_code="missing_data",
        missing=f"The {context.meta['title']} context file does not cover: {', '.join(dict.fromkeys(unknown))}.",
        context_ids=[context.id],
        closest_available=example,
    )
