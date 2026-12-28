# Intake flow

First version, design only. Nothing here is connected to Jira, and no program calls the prompt yet.

Intake starts when the analytics agent cannot answer a question from the available datasets. It ends with a ticket and PRD that the stakeholder confirmed, or with the question handed back.

| File | What it is |
| --- | --- |
| [`agent/prompts/intake.md`](../agent/prompts/intake.md) | The agent's prompt, with both templates included |
| [`agent/intake/jira_ticket.md`](../agent/intake/jira_ticket.md) | Ticket template and Jira field mapping |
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

This runs after the questions, because the definition is what separates two similar requests. It runs before the draft is shown. Search once per name for the metric:

```
project = "DATA" AND (statusCategory != Done OR resolved >= -90d) AND text ~ "\"sales cycle\"" ORDER BY created DESC
```

It covers tickets people filed by hand, because it does not filter on the intake label. Finished tickets from the last 90 days are included in case the answer was just shipped. The 90 days is a guess.

| Result | What happens |
| --- | --- |
| Same metric, breakdown and period | Offer to add a comment to that ticket instead |
| Related but different | Ask, then create a separate ticket linked to it |
| Nothing found | Continue |
| Search failed | Continue, and say in the ticket that the check was not run |

Use `/rest/api/3/search/jql`. Atlassian's reference marks the older `/rest/api/3/search` as being removed.

## Confirmation

The stakeholder sees the title, summary, date, priority, open questions and related tickets, and replies **create**, a change, or **cancel**. Any change means showing it again.

A prompt cannot guarantee this step, so the program that calls Jira has to enforce it:

- `create_ticket` refuses unless it gets the ID of a stakeholder message that came after the latest draft.
- It stores the Jira key against the intake, and refuses a second create for the same intake. Search may not show a new ticket immediately, so the duplicate check is not enough.
- The agent has no other write access to Jira.

## Guesses to settle

| Guess used here | Needs |
| --- | --- |
| The stakeholder's yes is enough to create the ticket, and it lands in triage | Your decision |
| An analytics lead approves the PRD before anyone builds | Who that is |
| Jira Cloud, project key `DATA`, issue type `Task` | Your project's values |
| Components `Data Engineering` and `Analytics Engineering` exist | Your project's values |
| Priority names High, Medium and Low; due date is on the create screen | Your project's values |
| The PRD is attached to the ticket as Markdown | Your preference, for example Confluence |

This repository is public. Real tickets, PRDs and conversations should stay out of it.

The GitHub form `analytics_intake.yml` is separate. It proposes eval cases for this repository and does not collect stakeholder requests.

## Sources

- [Jira Cloud REST API v3: issues](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/)
- [Jira Cloud REST API v3: issue search](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/)
- [Searching text fields in Jira](https://support.atlassian.com/jira-software-cloud/docs/search-for-work-items-using-the-text-field/)
