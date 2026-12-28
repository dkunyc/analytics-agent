-- One row per order that has at least one payment.
-- This is the only place that decides which payments count as revenue.
select
    order_id,
    count(payment_id) as payment_count,
    sum(case when status = 'success' then amount else 0 end) as successful_revenue
from {{ ref('stg_payments') }}
group by order_id
