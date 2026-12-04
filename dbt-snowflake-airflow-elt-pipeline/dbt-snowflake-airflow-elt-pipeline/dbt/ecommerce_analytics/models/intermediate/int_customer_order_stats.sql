-- Intermediate: per-customer order statistics.
-- Net revenue only counts completed orders; returns/cancellations excluded.
{{ config(materialized='view') }}

with orders as (
    select * from {{ ref('int_orders_enriched') }}
),

stats as (
    select
        customer_id,
        count(*)                                              as total_orders,
        count_if(status = 'completed')                        as completed_orders,
        sum(case when status = 'completed' then order_revenue else 0 end) as net_revenue,
        min(case when status = 'completed' then order_date end)  as first_order_date,
        max(case when status = 'completed' then order_date end)  as last_order_date,
        avg(case when status = 'completed' then order_revenue end) as avg_order_value
    from orders
    group by customer_id
)

select
    customer_id,
    total_orders,
    completed_orders,
    cast(net_revenue as numeric(18, 2))  as net_revenue,
    first_order_date,
    last_order_date,
    cast(avg_order_value as numeric(18, 2)) as avg_order_value
from stats
