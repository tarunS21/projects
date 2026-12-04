-- Mart: daily revenue by region (completed orders only).
-- `as_of_date` carries the Airflow load-date parameter through to the mart so
-- downstream consumers can see which pipeline run produced the table.
{{ config(materialized='table') }}

select
    cast('{{ var("load_date") }}' as date) as as_of_date,
    order_date,
    region,
    count(distinct order_id)                            as orders,
    cast(sum(order_revenue) as numeric(18, 2))          as net_revenue
from {{ ref('int_orders_enriched') }}
where status = 'completed'
group by order_date, region
