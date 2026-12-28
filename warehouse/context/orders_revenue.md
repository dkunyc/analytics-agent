---
id: orders_revenue
title: Orders and revenue
status: draft
owner: null
last_reviewed: null
synthetic: true
questions: ['What was revenue in January 2026?', 'How many orders were returned?']
synonyms: [revenue, sales, orders]
models: [fct_orders]
grain: one row per order
columns:
  ordered_at: Date the order was placed
  status: completed, returned or placed
  successful_revenue: Payments with status success on the order. Refunded and pending payments count as 0
metrics:
- name: successful_revenue
  label: Successful payment revenue
  sql: coalesce(sum(successful_revenue), 0)
  unit: amount
  synonyms: [revenue, successful revenue, successful payment revenue, payment revenue, sales, sales revenue]
  example: What was revenue in January 2026?
- name: order_count
  label: Number of orders
  sql: count(*)
  unit: count
  synonyms: [orders, order count, number of orders]
  example: How many orders were returned?
dimensions:
  status:
    column: status
    synonyms: [status, order status]
    values:
      completed: [completed]
      returned: [returned]
      placed: [status placed, placed status]
time_dimension: ordered_at
as_of_column: ordered_at
max_age_hours: null
ambiguous:
- synonyms: [placed]
  ask: Do you mean every order that was placed, or only orders whose status is still "placed"?
not_covered:
- synonyms: [region, regions, country, countries, city, territory]
  reason_code: missing_data
  missing: No location is loaded for customers or orders.
- synonyms: [product, products, category, sku]
  reason_code: wrong_grain
  missing: Orders are stored one row per order, with no line items or products.
- synonyms: [average order value, aov]
  reason_code: undefined_metric
  missing: Average order value has no agreed definition (all orders, or only orders with a successful payment).
- synonyms: [refund, refunds, refund rate, refunded]
  reason_code: undefined_metric
  missing: Refunds have no agreed definition. Refunded payments are only excluded from revenue here.
- synonyms: [profit, margin, gross margin, cost, costs]
  reason_code: missing_data
  missing: No cost data is loaded, so margin and profit cannot be calculated.
eval_ids: [total_revenue, revenue_january, revenue_by_month, returned_orders, sales_ambiguous, revenue_by_region,
  revenue_outside_data]
---

# Orders and revenue

All rows are made up for this repo. They are not real sales.

## Definition

This file covers total revenue, revenue over time, or how many orders there were.
If the question is about individual customers, use `customers.md`.
If it is about deals that have not closed, use `sales_pipeline.md`.

## Steps

1. Use the table `fct_orders`. It has one row per order.
2. For revenue, sum `successful_revenue`. Refunded and pending payments are already 0, so do not filter on order status to remove them.
3. For the number of orders, count rows. Filter `status` only when the question names a status.
4. For a period, filter `ordered_at`. Include the first day and exclude the day after the last one.

## Example SQL

```sql
select sum(successful_revenue)
from fct_orders
where ordered_at >= date '2026-01-01' and ordered_at < date '2026-02-01'
```

## Pitfalls

- "Placed" can mean every order, or only the status `placed`. Ask which one is meant.
- "Sales" can mean revenue here or the sales pipeline. Ask which one is meant.
- Revenue is dated by when the order was placed, not when it was paid. Payment dates are not loaded.
- No currency is recorded. Do not add a currency symbol.

## No answer when

- No location is loaded for customers or orders.
- Orders are stored one row per order, with no line items or products.
- Average order value has no agreed definition (all orders, or only orders with a successful payment).
- Refunds have no agreed definition. Refunded payments are only excluded from revenue here.
- No cost data is loaded, so margin and profit cannot be calculated.
