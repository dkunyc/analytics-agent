---
id: sales_pipeline
title: Sales pipeline
status: draft
owner: null
last_reviewed: null
synthetic: true
questions: ['What is the open pipeline amount?', 'How many open deals are there?', 'What is the closed won amount?']
synonyms: [pipeline, deals, opportunities]
models: [pipeline_items]
grain: one row per opportunity or deal, as it stands now
columns:
  source_system: salesforce or hubspot, stored in lowercase
  stage: Sales stage, spelled differently in each system
  amount: Deal value
  is_open: True until the deal is won or lost
metrics:
- name: open_pipeline_amount
  label: Open pipeline amount
  sql: coalesce(sum(amount), 0)
  unit: amount
  filters: [is_open]
  synonyms: [pipeline, open pipeline, sales pipeline, open sales pipeline, pipeline amount, open pipeline amount,
    open sales pipeline amount, open amount, open deal amount, open opportunity amount, sales]
  example: What is the open pipeline amount?
- name: open_item_count
  label: Number of open opportunities and deals
  sql: count(*)
  unit: count
  filters: [is_open]
  synonyms: [open deals, open opportunities, open items, number of open deals, number of open opportunities, deals
      open, deals are open, opportunities open, opportunities are open]
  example: How many open deals are there?
- name: closed_won_amount
  label: Closed-won amount
  sql: coalesce(sum(amount), 0)
  unit: amount
  filters: ['stage in (''Closed Won'', ''closedwon'')']
  synonyms: [closed won, closed won amount, won amount, won deals amount]
  example: What is the closed won amount?
row_names: [deal, deals, opportunity, opportunities]
dimensions:
  source_system:
    column: source_system
    synonyms: [source system, source systems, source, system, crm]
    values:
      salesforce: [salesforce]
      hubspot: [hubspot]
time_missing: The pipeline is a snapshot of how it stands now. Past values and close dates are not kept.
as_of_column: extracted_at
max_age_hours: null
ambiguous:
- synonyms: [deals, opportunities]
  ask: Do you mean only open deals, or all deals including closed ones? I can count open deals.
not_covered:
- synonyms: [stage, stages]
  reason_code: undefined_metric
  missing: Salesforce and HubSpot name their stages differently, and no shared set of stages has been agreed.
- synonyms: [win rate, conversion rate]
  reason_code: undefined_metric
  missing: Win rate has no agreed definition (by count or by amount, and over which period).
- synonyms: [signup, signups, sign ups]
  reason_code: undefined_metric
  missing: What counts as a signup is still undecided, and no reporting table has been built for signups.
- synonyms: [rep, reps, owner, owners, salesperson, sales rep, sales reps]
  reason_code: missing_data
  missing: The owner of each deal is not loaded.
- synonyms: [account, accounts, company, companies]
  reason_code: missing_data
  missing: The reporting table has company ids but no names, and companies are not matched between Salesforce and
    HubSpot.
eval_ids: [open_pipeline, pipeline_by_system, closed_won_hubspot, open_hubspot_deals, signups, pipeline_history]
---

# Sales pipeline

All rows are made up for this repo. They are not exports from Salesforce or HubSpot.

## Definition

This file covers open deals, open opportunities, the pipeline, or closed-won deals.
Money customers have already paid is revenue. Use `orders_revenue.md` for that.

## Steps

1. Use the table `pipeline_items`. It has one row per opportunity or deal.
2. "Pipeline" means open pipeline unless the question says otherwise. Keep only rows where `is_open` is true.
3. For an amount, sum `amount`. For a number of deals, count rows.
4. For closed won, match both spellings of `stage`: `Closed Won` (Salesforce) and `closedwon` (HubSpot).
5. Filter or group by `source_system` when the question names Salesforce or HubSpot.
6. If the question gives a period, stop. This table has no history.

## Example SQL

```sql
select source_system, sum(amount)
from pipeline_items
where is_open
group by source_system
```

## Pitfalls

- The same company can be in both systems. It is counted once for each system, because the two are not matched.
- Stage names differ between the two systems, so closed won has to match both spellings.
- No currency is recorded. Do not add a currency symbol.

## No answer when

- Salesforce and HubSpot name their stages differently, and no shared set of stages has been agreed.
- Win rate has no agreed definition (by count or by amount, and over which period).
- What counts as a signup is still undecided, and no reporting table has been built for signups.
- The owner of each deal is not loaded.
- The reporting table has company ids but no names, and companies are not matched between Salesforce and HubSpot.
- The pipeline is a snapshot of how it stands now. Past values and close dates are not kept.
