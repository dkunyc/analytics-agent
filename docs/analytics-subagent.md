# Analytics subagent

First version. It takes a business question, picks one context file, runs one query and returns the answer with its source. When the data cannot answer the question, it says why instead of guessing. All data is made up.

```bash
python scripts/smoke.py        # builds the warehouse
python -m agent.subagents.analytics "What was revenue in January 2026?"
python -m agent.subagents.analytics --json "What is revenue by region?"
python scripts/analytics_check.py
```

## How a question is answered

1. **Pick.** A planner reads `warehouse/context/*.md` and chooses one file, one metric, and any grouping, row filter or period. It returns names from the file, never SQL.
2. **Check.** Code rejects any name or value the file does not declare. A model gets one chance to correct a rejected plan, then the result is an `error`.
3. **Run.** Code builds the SQL from the file and runs it through the read-only `agent/sql_tool.py`.
4. **Return.** The answer states what was measured, the table, the context file, and any warnings.

There are two planners:

| Planner | When | Behaviour |
| --- | --- | --- |
| Keyword | No `OPENROUTER_KEY`, or `--offline` | Matches words against each file's synonyms. Every meaningful word must be accounted for, so it turns away many wordings that a model should understand. |
| Model | `OPENROUTER_KEY` is set | Sends the question and the context files to the model in `OPENROUTER_MODEL` or `agent/config.yml`. No rows are sent. |

The model planner has only been tested against a local server with fixed replies, which checks the Pydantic AI wiring but not a model's judgement. No real model has been called, so its accuracy is unknown.

## Results

The types are Pydantic models in `agent/contracts.py`.

| `status` | Meaning |
| --- | --- |
| `answer` | The query ran. Includes `answer`, `rows`, `sql`, `models`, `context_file`, `data_as_of` and `warnings`. |
| `needs_clarification` | The question has more than one meaning, uses wording the planner cannot apply, or asks for a period outside the data. `ask` holds the question to send back. |
| `no_answer` | The data cannot answer this. Intake may turn it into a ticket. |
| `error` | Something failed. This is not a gap in the data, so do not file a ticket for it. |

Intake reads this shape:

```json
{
  "status": "no_answer",
  "question": "What is revenue by region?",
  "reason_code": "missing_data",
  "missing": "No location is loaded for customers or orders.",
  "checked": {
    "context_files": ["warehouse/context/orders_revenue.md"],
    "models": ["fct_orders"],
    "sql": []
  },
  "closest_available": "What was revenue in January 2026?",
  "trace_id": "0f3c..."
}
```

`checked.sql` is empty because the decision comes from the context file, before any query runs.

## Context files

One file per topic in `warehouse/context/`. That folder is outside dbt's model paths, so dbt does not parse it. The front matter is what the code enforces. The Markdown below it is the procedure for people and models. Keep the two in step when you edit one.

| Key | Use |
| --- | --- |
| `id`, `title`, `status`, `owner`, `last_reviewed` | `id` matches the file name. All three files are `draft` with no owner, because nobody has reviewed them. |
| `models`, `grain`, `columns` | The dbt model to query (one per file for now) and what a row means |
| `metrics` | `name`, `label`, `sql`, `unit` (`amount` or `count`), `synonyms`, `example`, optional `filters` that always apply, and optional `requires`: a dimension this metric must be grouped by |
| `dimensions` | `column`, `synonyms`, optional `key` to group by when labels can repeat, and optional `values` that may be filtered on, each with its synonyms |
| `time_dimension` or `time_missing` | The date column, or the reason there is none |
| `row_names` | Words that only name a row, such as "deals" |
| `ambiguous` | Words to ask about, and the question to ask |
| `not_covered` | Known gaps, each with `synonyms`, `reason_code` and `missing` |
| `as_of_column` | Gives `data_as_of` |
| `eval_ids` | Cases in `agent/evals/analytics.json` |

`max_age_hours`, `questions` and the top-level `synonyms` are recorded but not used yet. There is no stale-data warning, because the made-up data never refreshes.

The first version supports DuckDB only, and the model step uses Pydantic AI. Another warehouse would need a new `sql_tool` connection and a check of the `strftime` and `qualify` syntax.

## Assumptions to confirm

- **Model provider:** OpenRouter, because the repo already uses it.
- **Definitions:** "pipeline" means open pipeline, revenue is dated by order date, and revenue counts only successful payments.

## Not built

- Moving `python -m agent.ask` from pull request 2 to Pydantic AI. It still uses its own model loop.
- More than one metric or grouping in a question, comparisons, averages, "lowest", and relative periods such as "last month"
- Looking up one customer by name
- Joins across context files
- Follow-up turns: a reply to a clarifying question has to be asked again in full
