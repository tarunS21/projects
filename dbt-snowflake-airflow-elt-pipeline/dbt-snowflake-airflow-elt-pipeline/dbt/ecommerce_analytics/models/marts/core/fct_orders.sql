-- Mart: order fact table. Grain: one row per order.
{{ config(materialized='table') }}

select
    order_id,
    customer_id,
    region,
    order_date,
    order_ts,
    status,
    ship_ts,
    days_to_fulfill,
    order_revenue,
    item_count,
    distinct_categories
from {{ ref('int_orders_enriched') }}
