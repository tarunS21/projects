-- Singular test: record-count reconciliation between the staging and mart
-- layers. Every staging order must survive into the fact table exactly once.
with staging_counts as (
    select count(*) as stg_orders from {{ ref('stg_orders') }}
),

mart_counts as (
    select count(*) as fct_orders from {{ ref('fct_orders') }}
)

select
    s.stg_orders,
    m.fct_orders
from staging_counts s
cross join mart_counts m
where s.stg_orders <> m.fct_orders
