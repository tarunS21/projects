-- Mart: monthly revenue by product category (order-item grain).
{{ config(materialized='table') }}

with items as (
    select * from {{ ref('stg_order_items') }}
),

orders as (
    select * from {{ ref('stg_orders') }}
)

select
    date_trunc('month', o.order_ts)                     as revenue_month,
    i.product_category,
    count(distinct o.order_id)                          as orders,
    sum(i.quantity)                                     as units_sold,
    cast(sum(i.line_revenue) as numeric(18, 2))         as gross_revenue
from items i
inner join orders o
    on i.order_id = o.order_id
where o.status in ('completed', 'returned')
group by 1, 2
