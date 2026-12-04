-- Intermediate: order-level facts enriched with customer region and item rollups.
-- Grain: one row per order.
{{ config(materialized='view') }}

with orders as (
    select * from {{ ref('stg_orders') }}
),

items as (
    select
        order_id,
        sum(line_revenue)               as order_revenue,
        sum(quantity)                   as item_count,
        count(distinct product_category) as distinct_categories
    from {{ ref('stg_order_items') }}
    group by order_id
),

customers as (
    select
        customer_id,
        region
    from {{ ref('stg_customers') }}
)

select
    o.order_id,
    o.customer_id,
    c.region,
    cast(o.order_ts as date)               as order_date,
    o.order_ts,
    o.status,
    o.ship_ts,
    coalesce(i.order_revenue, 0)           as order_revenue,
    coalesce(i.item_count, 0)              as item_count,
    i.distinct_categories,
    {{ days_between(
        "cast(o.order_ts as date)",
        "cast(coalesce(o.ship_ts, o.order_ts) as date)"
    ) }} as days_to_fulfill
from orders o
left join customers c
    on o.customer_id = c.customer_id
left join items i
    on o.order_id = i.order_id
