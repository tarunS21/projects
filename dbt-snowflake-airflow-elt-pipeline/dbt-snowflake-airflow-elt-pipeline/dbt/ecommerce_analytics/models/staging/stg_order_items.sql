-- Staging: order items
-- One row per order line item with derived line_revenue.
{{ config(materialized='view') }}

with raw as (
    select * from {{ raw_source('order_items') }}
),

typed as (
    select
        line_id,
        order_id,
        product_id,
        trim(product_name)          as product_name,
        lower(trim(product_category)) as product_category,
        cast(quantity as integer)   as quantity,
        cast(unit_price as numeric(18, 2)) as unit_price,
        cast(loaded_at as timestamp) as loaded_at
    from raw
),

deduplicated as (
    select * from (
        select
            *,
            row_number() over (
                partition by line_id
                order by loaded_at desc
            ) as rn
        from typed
    ) ranked
    where rn = 1
)

select
    line_id,
    order_id,
    product_id,
    product_name,
    product_category,
    quantity,
    unit_price,
    cast(quantity * unit_price as numeric(18, 2)) as line_revenue
from deduplicated
