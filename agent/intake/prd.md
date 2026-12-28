# PRD template

One PRD per ticket. It says what is needed and how to tell it is right. The owner decides how to build it. The same block is copied into `agent/prompts/intake.md`, and `scripts/intake_check.py` fails if the two differ.

<!-- prd:start -->
PRD: <same title as the ticket>

Status: Draft. Requested by: <name or role>. Suggested owner: <team>. Needed by: <date or "No date given">.

### Problem
<what the stakeholder cannot do today, and why>

### Decision and users
<who uses the answer, for what decision, and how often>

### Metric definition
<what counts, what does not, breakdown and period. Mark each undecided part "Undecided">

### Current state
<what exists in the warehouse today and what is missing>

### Requirements
1. <what must be true of the result>

### Out of scope
- <what this request does not cover>

### Acceptance checks
- <the ticket's checks, copied exactly>

### Suggested approach
<a starting point for the owner to confirm or replace, never a commitment>

### Open questions
- <question> (<who can answer>)

### Approval
Requester confirmed the request: <date>. Analytics lead approved the build: <pending, or name and date>.
<!-- prd:end -->

**Guess:** an analytics lead approves the build by accepting the ticket in Plane's Intake. The requester's confirmation only says that the request is described correctly.
