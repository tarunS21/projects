-- Staging: orders
-- One row per order. Late-arriving corrections (same order_id re-loaded with
-- a newer loaded_at and a corrected status) win the ROW_NUMBER() race.
{{ config(materialized='view') }}

with raw as (
    select * from {{ raw_source('orders') }}
),

typed as (
    select
        order_id,
        customer_id,
        cast(order_ts as timestamp) as order_ts,
        lower(trim(status))         as status,
        cast(nullif(cast(ship_ts as varchar), '') as timestamp) as ship_ts,
        upper(trim(currency))       as currency,
        cast(loaded_at as timestamp) as loaded_at
    from raw
),

deduplicated as (
    select * from (
        select
            *,
            row_number() over (
                partition by order_id
                order by loaded_at desc
            ) as rn
        from typed
    ) ranked
    where rn = 1
)

select
    order_id,
    customer_id,
    order_ts,
    status,
    ship_ts,
    currency
from deduplicated
