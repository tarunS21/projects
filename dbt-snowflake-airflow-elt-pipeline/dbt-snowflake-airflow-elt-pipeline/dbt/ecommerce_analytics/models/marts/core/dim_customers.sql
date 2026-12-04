-- Mart: customer dimension with recency-based lifecycle segment.
{{ config(materialized='table') }}

with customers as (
    select * from {{ ref('stg_customers') }}
),

stats as (
    select * from {{ ref('int_customer_order_stats') }}
),

segmented as (
    select
        c.customer_id,
        c.first_name,
        c.last_name,
        c.email,
        c.region,
        c.signup_date,
        coalesce(s.total_orders, 0)     as total_orders,
        coalesce(s.completed_orders, 0) as completed_orders,
        coalesce(s.net_revenue, 0)      as net_revenue,
        s.first_order_date,
        s.last_order_date,
        coalesce(s.avg_order_value, 0)  as avg_order_value,
        case
            when s.last_order_date is null then 'no_orders'
            when {{ days_between("s.last_order_date", "current_date") }} <= 30 then 'active'
            when {{ days_between("s.last_order_date", "current_date") }} <= 90 then 'at_risk'
            else 'churned'
        end as lifecycle_stage
    from customers c
    left join stats s
        on c.customer_id = s.customer_id
)

select * from segmented
