# Intake flow

First version, design only. Nothing here is connected to Plane, and no program calls the prompt yet.

Tickets are work items in [Plane](https://github.com/makeplane/plane), the open source tracker, with the PRD inside the ticket. Intake starts when the analytics agent cannot answer a question from the available datasets. It ends with a ticket and PRD that the stakeholder confirmed, or with the question handed back.

| File | What it is |
| --- | --- |
| [`agent/prompts/intake.md`](../agent/prompts/intake.md) | The agent's prompt, with both templates included |
| [`agent/intake/plane_work_item.md`](../agent/intake/plane_work_item.md) | Ticket template and Plane field mapping |
| [`agent/intake/prd.md`](../agent/intake/prd.md) | PRD template |
| [`agent/intake/examples/`](../agent/intake/examples) | Two invented examples, from first question to finished documents |
| [`scripts/intake_check.py`](../scripts/intake_check.py) | Checks that the prompt and examples follow the templates |

## When a question goes to intake

All three must be true:

1. The analytics agent looked for a context file and checked the models that could apply.
2. It can name what is missing, using one of the reason codes below.
3. A clearer wording of the question would not fix it.

| Reason code | Meaning | Suggested owner |
| --- | --- | --- |
| `no_context` | No context file covers the topic | Analytics Engineering |
| `undefined_metric` | The business term has no agreed definition | Analytics Engineering |
| `missing_data` | A field or source it needs is not loaded | Data Engineering |
| `wrong_grain` | The data exists, but not at the breakdown or history asked for | Analytics Engineering |

These do not go to intake:

| Situation | Where it goes |
| --- | --- |
| A filter matched no rows, or a sum came back null | Analytics agent, to retry with stored values |
| A query failed or timed out | Analytics agent retries; if it keeps failing, analytics engineering |
| Data is late, or a test is failing | Analytics agent answers with a warning, and data engineering gets a reliability handoff |
| The stakeholder may not see the data | Access request |
| The question is vague but the data exists | Analytics agent asks one clarifying question |

The handoff is one JSON object. `trace_id` refers to the analytics agent's trace record, which open pull request 2 adds.

```json
{
  "status": "no_answer",
  "question": "the stakeholder's exact words",
  "reason_code": "missing_data",
  "missing": "one sentence",
  "checked": {"context_files": [], "models": [], "sql": []},
  "closest_available": null,
  "trace_id": null
}
```

## Follow-up questions, and when they stop

Four details are required: the decision, the definition, the scope, and the needed-by date. Two are optional: a figure to check against, and whether it repeats. The prompt has the wording.

The agent sends at most two messages of at most three questions each. It stops earlier when all four required details have an answer, when "I don't know" is the answer, or when the stakeholder says to file it as it is. Unknowns become open questions in the ticket, with someone named to settle them.

If the stakeholder stops replying, nothing is created.

## Duplicate check

This runs after the questions, because the definition is what separates two similar requests. It runs before the draft is shown. One search is not enough, because Plane's search leaves out tickets still waiting in Intake. The program does both:

1. `GET /api/v1/workspaces/{slug}/work-items/search/?search=sales+cycle&project_id=...`, once per name for the metric. In the open source code this looks for the exact text in titles only, so searches have to be short.
2. `GET /api/v1/workspaces/{slug}/projects/{project_id}/intake-issues/`, then compare the titles of the waiting tickets.

To add a comment instead of a new ticket, use `POST .../work-items/{id}/comments/`. Plane allows 60 API requests a minute per key.

| Result | What happens |
| --- | --- |
| Same metric, breakdown and period | Offer to add a comment to that ticket instead |
| Related but different | Ask, then create a separate ticket linked to it |
| Nothing found | Continue |
| Either check failed | Continue, and say in the ticket that the check was not run |

## Confirmation

The stakeholder sees the title, summary, date, priority, open questions and related tickets, and replies **create**, a change, or **cancel**. Any change means showing it again.

Decided 2026-12-28: the stakeholder's yes is enough to put the ticket in Plane's Intake. No one else approves before that. A project admin then accepts or declines it in Plane before anyone builds.

A prompt cannot guarantee this step, so the program that calls Plane has to enforce it:

- `create_ticket` refuses unless it gets the ID of a stakeholder message that came after the latest draft.
- It stores the ticket's ID against the intake, and refuses a second create for the same intake. The duplicate check only compares titles, so it cannot be relied on for this.
- It offers the model only the two tools in the prompt, and makes only the Plane calls listed in the field mapping. It never calls `PATCH .../work-items/{id}/`.
- The agent's Plane account has the Member role, which cannot accept a ticket through the Intake call. That is a second safeguard, not enough alone: in Plane v1.5.3 the ordinary work item update also reaches tickets waiting in Intake and does not check for an admin. The `preview` branch no longer lets it reach them.

## Guesses to settle

| Guess used here | Needs |
| --- | --- |
| An analytics lead is the project admin in Plane, and accepting the ticket approves the build | Who that is |
| Self-hosted Plane Community Edition, which is AGPL-3.0 | Your setup, and its address |
| Project key `DATA`, and the label names | Your project's values |

This repository is public. Real tickets, PRDs and conversations should stay out of it.

The GitHub form `analytics_intake.yml` is separate. It proposes eval cases for this repository and does not collect stakeholder requests.

## Sources

Checked 2026-12-28. The behavior of create, update, search and roles was read from Plane's `preview` branch, not tested on a running copy, so check it against the version you install.

- [Create an intake work item](https://developers.plane.so/api-reference/intake-issue/add-intake-issue) and the [code behind it](https://github.com/makeplane/plane/blob/preview/apps/api/plane/api/views/intake.py)
- [Search work items](https://developers.plane.so/api-reference/issue/search-issues) and the [code behind it](https://github.com/makeplane/plane/blob/preview/apps/api/plane/api/views/issue.py)
- [How Intake works](https://docs.plane.so/core-concepts/intake)
- [API introduction and limits](https://developers.plane.so/api-reference/introduction)
