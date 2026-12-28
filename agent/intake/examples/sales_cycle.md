# Worked example 1: a field that is not loaded

**Invented.** The people, conversation, dates, figures and ticket numbers are made up. The tables and columns are the ones in this repository's synthetic warehouse. No ticket was created.

## Handoff

```json
{
  "status": "no_answer",
  "question": "How long did our won deals take to close last quarter?",
  "reason_code": "missing_data",
  "missing": "Neither Salesforce opportunities nor HubSpot deals are loaded with a created date or a closed date.",
  "checked": {
    "context_files": [],
    "models": ["pipeline_items", "stg_salesforce_opportunity", "stg_hubspot_deal"],
    "sql": []
  },
  "closest_available": "How many deals are won, and for how much, by source system?",
  "trace_id": "example-trace-1"
}
```

## Conversation (Monday 2027-01-11)

**Agent:** I can't answer this yet, because the deal data we load has no created or closed dates. I can tell you how many deals are won and for how much, by system. Would that do? If not, three questions so I can write up the request:

1. What will you decide or do with this number?
2. When should the clock start: when the deal was created, or when it reached a later stage?
3. Which breakdown and which dates do you need?

**Sales operations manager:** No, I need the time. I'm setting the follow-up schedule for reps and can't finish it without knowing how long deals run. Start from when the deal was created, won deals only. October to December 2026, Salesforce and HubSpot separately.

**Agent:** Thanks. Two more:

1. Is there a date you need it by, and what happens then?
2. Do you have a figure you trust that we could compare against?

**Sales operations manager:** End of January is fine, the 29th. No figure, sorry.

*All four required details are answered, so the agent stops asking. It searches for "sales cycle", "time to close" and "days to close" and finds nothing.*

**Agent:** Here is what I'd file:

> **Add deal dates so time to close can be reported**
> Report the average and median days from creation to close for deals won in October to December 2026, with Salesforce and HubSpot separate. The dates are not loaded today, so Data Engineering would add them first.
> Needed by 2027-01-29. Priority Medium. Open question: is there a trusted figure to compare against?

You didn't say average or median, so I suggested both. Reply **create** to file this, tell me what to change, or reply **cancel**.

**Sales operations manager:** Both is good. But the schedule goes live on the 25th, so make it the 22nd.

**Agent:** Changed: needed by 2027-01-22, because the schedule goes live on 2027-01-25. That is within 10 weekdays and your schedule depends on it, so the priority is now High. Everything else is the same. Reply **create** to file this, tell me what to change, or reply **cancel**.

**Sales operations manager:** create

**Agent:** Created DATA-57 (invented key). It is waiting for the data team to review it in Plane, and they may change its priority.

## Work item fields

Labels are shown by name. The description is the ticket below without its title line, followed by the PRD.

```json
{
  "name": "Add deal dates so time to close can be reported",
  "priority": "high",
  "target_date": "2027-01-22",
  "labels": ["analytics-intake", "reason-missing-data", "owner-data-engineering"]
}
```

## Ticket

<!-- ticket:start -->
Title: Add deal dates so time to close can be reported

### Question asked
"How long did our won deals take to close last quarter?"

### Why it cannot be answered today
missing_data: Neither Salesforce opportunities nor HubSpot deals are loaded with a created date or a closed date.

### Definition and scope
- Metric: Days from deal creation to close, won deals only. Average and median.
- Breakdown: Salesforce and HubSpot separately
- Period: Deals closed 2026-10-01 to 2026-12-31
- Repeat: one-off (assumed)

### Decision it supports
The sales operations manager will set the follow-up schedule for reps. Needed by: 2027-01-22, because the schedule goes live on 2027-01-25.

### What was checked
- Context files: none
- Models: `pipeline_items`, `stg_salesforce_opportunity`, `stg_hubspot_deal`
- Closest answer available today: How many deals are won, and for how much, by source system? (Offered and declined.)

### Acceptance checks
- Every won deal has a created date and a closed date, or is listed as an exception.
- No deal has a closed date earlier than its created date.
- The result shows the average, the median and the number of deals for each source system.
- Open deals and lost deals are not counted.

### Open questions
- Is there a trusted figure to compare against? The requester has none. (Sales leadership)

### Duplicate check
Searched "sales cycle", "time to close" and "days to close". Nothing found.

### Intake record
Requested by: Sales operations manager. Confirmed by requester: 2027-01-11. Trace: example-trace-1.
<!-- ticket:end -->

## PRD

<!-- prd:start -->
PRD: Add deal dates so time to close can be reported

Status: Draft. Requested by: Sales operations manager. Suggested owner: Data Engineering. Needed by: 2027-01-22.

### Problem
Sales operations cannot see how long won deals take to close, because the dates are not loaded from either sales system.

### Decision and users
The sales operations manager will use it once to set the follow-up schedule for reps, which goes live on 2027-01-25.

### Metric definition
Time to close is the number of days from deal creation to deal close. It counts won deals only, closed 2026-10-01 to 2026-12-31. It is reported as an average and a median, with Salesforce and HubSpot separate.

### Current state
`pipeline_items` has stage, amount and an open flag for deals from both systems. It has no created date and no closed date, and neither do the two staging models behind it.

### Requirements
1. The created date and closed date are available for deals from both systems.
2. Time to close can be reported for won deals by source system and close period.
3. Deals missing either date are counted and shown, not dropped silently.

### Out of scope
- Time spent in each stage
- Lost or open deals
- Matching the same company across Salesforce and HubSpot

### Acceptance checks
- Every won deal has a created date and a closed date, or is listed as an exception.
- No deal has a closed date earlier than its created date.
- The result shows the average, the median and the number of deals for each source system.
- Open deals and lost deals are not counted.

### Suggested approach
Load the created and closed dates for both objects, pass them through the two staging models, and add them to `pipeline_items`. Then add the metric to a context file so the analytics agent can answer next time. The owner should check that each system's close date is the actual close and not an estimate.

### Open questions
- Is there a trusted figure to compare against? The requester has none. (Sales leadership)

### Approval
Requester confirmed the request: 2027-01-11. Analytics lead approved the build: pending.
<!-- prd:end -->
