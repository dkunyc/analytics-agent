"""Load and check warehouse/context/<id>.md.

The front matter is what the code enforces. The Markdown below it is the procedure
that a person or a model reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

import yaml

from agent.contracts import ReasonCode
from ingestion.config import ROOT

CONTEXT_DIR = ROOT / "warehouse" / "context"
UNITS = ("amount", "count")


class ContextError(ValueError):
    """A context file is malformed."""


@dataclass(frozen=True)
class Context:
    id: str
    path: str
    meta: dict[str, Any]
    body: str

    @property
    def model(self) -> str:
        return self.meta["models"][0]

    @property
    def metrics(self) -> dict[str, dict[str, Any]]:
        return {metric["name"]: metric for metric in self.meta["metrics"]}

    @property
    def dimensions(self) -> dict[str, dict[str, Any]]:
        return self.meta.get("dimensions") or {}

    @property
    def time_dimension(self) -> str | None:
        return self.meta.get("time_dimension")


def parse(text: str, path: str) -> Context:
    def require(ok: object, problem: str) -> None:
        if not ok:
            raise ContextError(f"{path}: {problem}")

    parts = text.split("---\n", 2)
    require(len(parts) == 3 and not parts[0].strip(), "expected front matter between --- lines")
    try:
        meta = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        raise ContextError(f"{path}: front matter is not valid YAML") from exc
    require(isinstance(meta, dict), "front matter is not a mapping")
    for key in ("id", "title", "models", "grain", "metrics"):
        require(meta.get(key), f"missing {key}")
    require(meta["id"] == Path(path).stem, "id must match the file name")
    require(len(meta["models"]) == 1, "this version reads one model per file")
    require(
        meta.get("time_dimension") or meta.get("time_missing"),
        "needs time_dimension, or time_missing to say why there is none",
    )
    dimensions = meta.get("dimensions") or {}
    for name, dimension in dimensions.items():
        require(
            dimension.get("column") and dimension.get("synonyms"),
            f"dimension {name} needs column and synonyms",
        )
    for metric in meta["metrics"]:
        for key in ("name", "label", "sql", "unit", "synonyms", "example"):
            require(metric.get(key), f"metric {metric.get('name')} is missing {key}")
        require(metric["unit"] in UNITS, f"metric {metric['name']} unit must be one of {UNITS}")
        require(
            metric.get("requires") is None or metric["requires"] in dimensions,
            f"metric {metric['name']} requires an unknown dimension",
        )
    for gap in meta.get("not_covered") or []:
        require(
            gap.get("synonyms") and gap.get("missing") and gap.get("reason_code") in get_args(ReasonCode),
            "each not_covered entry needs synonyms, missing and a valid reason_code",
        )
    return Context(id=meta["id"], path=path, meta=meta, body=parts[2].strip())


def load_contexts() -> list[Context]:
    files = sorted(CONTEXT_DIR.glob("*.md"))
    if not files:
        raise ContextError(f"no context files in {CONTEXT_DIR}")
    return [parse(file.read_text(), str(file.relative_to(ROOT))) for file in files]
