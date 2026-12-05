-- Staging: customers
-- Deduplicates stale raw copies (newest loaded_at wins) and standardises
-- email casing / region codes.
{{ config(materialized='view') }}

with raw as (
    select * from {{ raw_source('customers') }}
),

deduplicated as (
    select
        customer_id,
        trim(first_name)  as first_name,
        trim(last_name)   as last_name,
        lower(trim(email)) as email,
        upper(trim(region)) as region,
        cast(signup_date as date) as signup_date
    from (
        select
            *,
            row_number() over (
                partition by customer_id
                order by cast(loaded_at as timestamp) desc
            ) as rn
        from raw
    ) ranked
    where rn = 1
)

select * from deduplicated
