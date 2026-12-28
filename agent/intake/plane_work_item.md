# Ticket template (Plane work item)

The agent fills this in. Text in `<angle brackets>` is a slot. A slot with no answer says "Not known yet" and gets a line under Open questions. The same block is copied into `agent/prompts/intake.md`, and `scripts/intake_check.py` fails if the two differ.

<!-- ticket:start -->
Title: <verb and metric, under 100 characters>

### Question asked
<the stakeholder's words, quoted exactly>

### Why it cannot be answered today
<reason_code>: <what is missing, in one or two sentences>

### Definition and scope
- Metric: <what counts and what does not>
- Breakdown: <level of detail and segments>
- Period: <dates>
- Repeat: <one-off, or how often>

### Decision it supports
<who will do what with the answer> Needed by: <date and why, or "No date given">

### What was checked
- Context files: <paths, or "none">
- Models: <names>
- Closest answer available today: <question that can be answered, or "none">

### Acceptance checks
- <a statement someone can test>

### Open questions
- <question> (<who can answer>)

### Duplicate check
<searched terms, result, and any related ticket keys>

### Intake record
Requested by: <name or role>. Confirmed by requester: <date>. Trace: <trace_id or "none">.
<!-- ticket:end -->

## Field mapping

Each ticket is a [Plane](https://github.com/makeplane/plane) work item that starts in the project's Intake, where a project admin accepts or declines it. The PRD goes in the same work item, below the ticket.

| Draft value | Plane field | Format | Set by |
| --- | --- | --- | --- |
| Title line | `name` | Plain text, at most 255 characters; the template asks for under 100 | Create |
| Everything below the title, then a "PRD" heading and the PRD | `description_html` | HTML, so code converts the Markdown | Create |
| Priority rule below | `priority` | `high`, `medium` or `low` | Create |
| Needed by | `target_date` | `YYYY-MM-DD`; leave out if there is no date | Update |
| `analytics-intake`, `reason-<code>`, `owner-<team>` | `labels` | List of label IDs, so code looks up each name | Update |
| `trace_id`, and the fixed text `analytics-agent` | `external_id`, `external_source` | Text, so a ticket can be traced back to the question | Update |
| Requested by | In the description | Text. The agent's account is the creator, and a stakeholder may not have a Plane account | Create |
| Related ticket | In the description | Its key, such as `DATA-41` | Create |

It takes two calls, because Plane's create call keeps only the name, description and priority:

1. `POST /api/v1/workspaces/{slug}/projects/{project_id}/intake-issues/` with `{"issue": {"name", "description_html", "priority"}}`
2. `PATCH .../intake-issues/{issue_id}/` with `{"issue": {"labels", "target_date", "external_id", "external_source"}}`, where `issue_id` is the `issue` value in the first response

For a duplicate, the only other write is `POST .../work-items/{id}/comments/`.

If the second call fails, the ticket exists. Repeat only the second call.

The ordinary `POST .../work-items/` call takes every field at once and rejects a repeated `external_id`, but it skips Intake, so nobody would review the ticket first. That is why this design does not use it, and why the program has to prevent a second create itself.

**Guesses:** the project key `DATA`, and the label names. Labels must exist in the project before first use.

**Set up in Plane.** Turn on Intake in the project's settings, because it is off by default. Give the agent its own account with the Member role. A Member can create the ticket and set its fields, but cannot accept it through the Intake call. The role alone is not enough protection; see Confirmation in `docs/intake.md`. A Guest cannot set labels or dates.

**Suggested priority.** High: needed within 10 weekdays and the decision cannot go ahead without it. Medium: any other request with a date. Low: no date. A person can change it in triage.

**Suggested owner.** `missing_data` goes to Data Engineering. `no_context`, `undefined_metric` and `wrong_grain` go to Analytics Engineering.
