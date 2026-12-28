---
id: customers
title: Customers
status: draft
owner: null
last_reviewed: null
synthetic: true
questions: ['How many customers do we have?', 'How many customers have no orders?', 'Which customer has the highest
    revenue?', 'How many orders does each customer have?']
synonyms: [customers, top customers]
models: [customer_orders]
grain: one row per customer, including customers with no orders
columns:
  customer_id: Identifies a customer. Names can repeat
  order_count: Orders placed, 0 if none
  successful_revenue: Successful payments across all of the customer's orders
metrics:
- name: customer_count
  label: Number of customers
  sql: count(*)
  unit: count
  synonyms: [customers, customer count, number of customers]
  example: How many customers do we have?
- name: customers_without_orders
  label: Customers with no orders
  sql: count(*)
  unit: count
  filters: [order_count = 0]
  synonyms: [customers have no orders, customers with no orders, customers without orders, customers have not ordered]
  example: How many customers have no orders?
- name: customer_revenue
  label: Successful payment revenue
  sql: coalesce(sum(successful_revenue), 0)
  unit: amount
  requires: customer
  synonyms: [revenue, successful revenue, successful payment revenue, payment revenue]
  example: Which customer has the highest revenue?
- name: customer_order_count
  label: Number of orders
  sql: coalesce(sum(order_count), 0)
  unit: count
  requires: customer
  synonyms: [orders, order count, number of orders]
  example: How many orders does each customer have?
dimensions:
  customer:
    column: first_name || ' ' || last_name
    key: customer_id
    synonyms: [customer, customers]
time_missing: Customer totals cover all time. They are not split by date.
as_of_column: null
max_age_hours: null
not_covered:
- synonyms: [churn, churned, churn rate, retention, retention rate]
  reason_code: undefined_metric
  missing: Churn and retention have no agreed definition, such as how long without an order counts as churned.
- synonyms: [segment, segments, industry, region, regions, country, countries]
  reason_code: missing_data
  missing: Only customer names are loaded. There is no segment, industry or location.
- synonyms: [new customers, signup date, joined]
  reason_code: missing_data
  missing: The date a customer joined is not loaded.
eval_ids: [top_customer, customers_without_orders, customer_churn]
---

# Customers

All rows are made up for this repo. The names are not real people.

## Definition

This file covers how many customers there are, and ranking or listing customers by orders or revenue.
For revenue or orders that are not split by customer, use `orders_revenue.md`.

## Steps

1. Use the table `customer_orders`. It has one row per customer.
2. To count customers, count rows. To count those with no orders, keep only rows where `order_count` is 0.
3. For revenue or orders per customer, group by `customer_id` and show the name. Two customers can share a name, so never group by name alone.
4. For "highest" or "top", rank from largest to smallest and keep ties.
5. If the question gives a period, stop. These totals cover all time.

## Example SQL

```sql
select first_name || ' ' || last_name as customer, sum(successful_revenue) as revenue
from customer_orders
group by customer_id, customer
qualify rank() over (order by revenue desc) <= 1
```

## Pitfalls

- "How many customers" includes customers who never ordered.
- No currency is recorded. Do not add a currency symbol.

## No answer when

- Churn and retention have no agreed definition, such as how long without an order counts as churned.
- Only customer names are loaded. There is no segment, industry or location.
- The date a customer joined is not loaded.
- Customer totals cover all time. They are not split by date.
