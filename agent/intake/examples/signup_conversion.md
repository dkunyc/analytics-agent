# Worked example 2: a term with no agreed definition

**Invented.** The people, conversation, dates and ticket numbers are made up. The tables and columns are the ones in this repository's synthetic warehouse. No ticket was created.

This one shows a stakeholder who cannot answer everything, and a related ticket that is not a duplicate.

## Handoff

```json
{
  "status": "no_answer",
  "question": "What share of our signups turn into customers?",
  "reason_code": "undefined_metric",
  "missing": "There is no agreed definition of a customer for a signup, and the link from signups to other records is marked undecided.",
  "checked": {
    "context_files": [],
    "models": ["crm_raw.signup_event", "pipeline_items", "customer_orders"],
    "sql": []
  },
  "closest_available": null,
  "trace_id": "example-trace-2"
}
```

## Conversation (Tuesday 2027-01-12)

**Agent:** I can't answer this yet, because we have no agreed rule for when a signup counts as a customer. Three questions so I can write up the request:

1. What will you decide or do with this number?
2. What should count as a customer: a won deal, a paid order, or something else?
3. Which breakdown and which dates do you need?

**Growth marketer:** We're deciding whether to keep paying for the signup campaign. I don't know what counts, finance would. Monthly, for signups from October to December 2026.

**Agent:** Thanks. I'll record the definition as a question for finance. Two more:

1. Is there a date you need it by, and what happens then?
2. Is this one-off, or something you will want regularly?

**Growth marketer:** No date. We'd look at it every month. Just file it.

*All four required details have an answer, one of them "I don't know", so the agent stops asking. It searches for "signup conversion", "signup to customer" and "signup" and finds one related ticket.*

**Agent:** There is a related ticket, DATA-41, "Report how many signups match a HubSpot contact". It covers matching signups to contacts, not to customers. Is yours separate?

**Growth marketer:** Yes, separate. I need customers.

**Agent:** Here is what I'd file:

> **Define and report signup to customer conversion**
> Agree what counts as a customer, then report the monthly share of signups that become one, starting with signups from October to December 2026.
> No date given. Priority Low. Related to DATA-41. Open questions: what counts as a customer, and how long a signup has to become one. Finance would settle both.

Nobody can build this until finance settles the first question. Reply **create** to file this, tell me what to change, or reply **cancel**.

**Growth marketer:** create

**Agent:** Created DATA-58 (invented key), linked to DATA-41. It is waiting for the data team to review it in Plane, and they may change its priority.

## Work item fields

Labels are shown by name. The description is the ticket below without its title line, followed by the PRD.

```json
{
  "name": "Define and report signup to customer conversion",
  "priority": "low",
  "labels": ["analytics-intake", "reason-undefined-metric", "owner-analytics-engineering"]
}
```

## Ticket

<!-- ticket:start -->
Title: Define and report signup to customer conversion

### Question asked
"What share of our signups turn into customers?"

### Why it cannot be answered today
undefined_metric: There is no agreed definition of a customer for a signup, and the link from signups to other records is marked undecided.

### Definition and scope
- Metric: Signups that became customers, divided by all signups. What counts as a customer: Not known yet.
- Breakdown: By month of signup
- Period: Signups from 2026-10-01 to 2026-12-31, then each new month
- Repeat: monthly

### Decision it supports
The growth marketer will decide whether to keep paying for the signup campaign. Needed by: No date given.

### What was checked
- Context files: none
- Models: `crm_raw.signup_event`, `pipeline_items`, `customer_orders`
- Closest answer available today: none

### Acceptance checks
- The definition of a customer is written down and finance has agreed to it.
- For each month, customers from signups are never more than signups.
- Signups that cannot be linked to any other record are counted and shown.
- Signups are not matched to people or companies by name or email.

### Open questions
- What counts as a customer: a won deal, a paid order, or something else? (Finance)
- How long after signing up can someone still count as converted? (Finance)

### Duplicate check
Searched "signup conversion", "signup to customer" and "signup". DATA-41 is related: it covers matching signups to contacts. The requester confirmed that this is separate.

### Intake record
Requested by: Growth marketer. Confirmed by requester: 2027-01-12. Trace: example-trace-2.
<!-- ticket:end -->

## PRD

<!-- prd:start -->
PRD: Define and report signup to customer conversion

Status: Draft. Requested by: Growth marketer. Suggested owner: Analytics Engineering. Needed by: No date given.

### Problem
Marketing cannot tell whether signups become customers, because nobody has agreed what a customer is for this purpose.

### Decision and users
The growth marketer will use it every month to decide whether to keep paying for the signup campaign.

### Metric definition
Signup conversion is the number of signups that became customers, divided by all signups, by month of signup. The first period is signups from 2026-10-01 to 2026-12-31. What counts as a customer: Undecided. How long a signup has to convert: Undecided.

### Current state
`crm_raw.signup_event` has a time for each signup and an optional HubSpot contact ID, and its mapping is marked undecided. `pipeline_items` has won deals but no contact on them. `customer_orders` has paying customers from a separate example shop, with no link to signups.

### Requirements
1. Finance agrees the definition of a customer and the time allowed to convert before any model is built.
2. The conversion share is available by month of signup.
3. Signups with no link to another record are shown as their own count.

### Out of scope
- The match rate between signups and HubSpot contacts, which DATA-41 covers
- Conversion by campaign or channel
- Campaign cost

### Acceptance checks
- The definition of a customer is written down and finance has agreed to it.
- For each month, customers from signups are never more than signups.
- Signups that cannot be linked to any other record are counted and shown.
- Signups are not matched to people or companies by name or email.

### Suggested approach
Settle the definition first and record it in a context file. Then find a reliable ID that links a signup to that kind of customer. If there is none, Data Engineering would need to load one, which would be a separate ticket.

### Open questions
- What counts as a customer: a won deal, a paid order, or something else? (Finance)
- How long after signing up can someone still count as converted? (Finance)

### Approval
Requester confirmed the request: 2027-01-12. Analytics lead approved the build: pending.
<!-- prd:end -->
