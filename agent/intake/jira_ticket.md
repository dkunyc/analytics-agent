# Jira ticket template

The agent fills this in. Text in `<angle brackets>` is a slot. A slot with no answer says "Not known yet" and gets a line under Open questions. The same block is copied into `agent/prompts/intake.md`, and `scripts/intake_check.py` fails if the two differ.

<!-- ticket:start -->
Summary: <verb and metric, under 100 characters>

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

Jira Cloud, REST API v3. "Guess" means the value depends on your Jira project and has not been checked against one.

| Draft value | Jira field | Format | Status |
| --- | --- | --- | --- |
| Fixed per install | `project` | `{"key": "DATA"}` | **Guess:** the key `DATA` |
| Fixed per install | `issuetype` | `{"name": "Task"}` | **Guess:** your project may use Story or a request type |
| Summary line | `summary` | One line of plain text, at most 255 characters | Standard field; the limit was not rechecked in the current docs |
| Everything below the summary | `description` | Atlassian Document Format in v3, so code converts the Markdown | Standard field |
| `analytics-intake`, plus `reason-<code>` | `labels` | List of strings with no spaces | Standard field; the names are our choice |
| Needed by | `duedate` | `YYYY-MM-DD`; leave out if there is no date | **Guess:** the field is on your create screen |
| Priority rule below | `priority` | `{"name": "Medium"}` | **Guess:** your priority names, and that the field is on the screen |
| Suggested owner | `components` | `[{"name": "Data Engineering"}]` | **Guess:** both component names |
| Requested by | Kept in the description | Text | **Guess:** the agent's account is the reporter. Setting the real person needs their Jira account ID and extra permission |
| Related ticket | Issue link, added after creation | Link type "Relates" | **Guess:** the link type name |
| PRD | Attachment, added after creation | Markdown file | **Guess:** you may prefer Confluence |

Before first use, read the project's real fields from `GET /rest/api/3/issue/createmeta/{projectIdOrKey}/issuetypes` and then `.../issuetypes/{issueTypeId}`. The older single `createmeta` endpoint is deprecated. Any required field not in this table has to be added here.

**Suggested priority.** High: needed within 10 weekdays and the decision cannot go ahead without it. Medium: any other request with a date. Low: no date. A person can change it in triage.

**Suggested owner.** `missing_data` goes to Data Engineering. `no_context`, `undefined_metric` and `wrong_grain` go to Analytics Engineering.
