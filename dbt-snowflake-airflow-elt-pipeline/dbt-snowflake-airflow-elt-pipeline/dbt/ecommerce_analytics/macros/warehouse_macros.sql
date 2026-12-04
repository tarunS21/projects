{#
  Adapter-dispatch macro: DATEDIFF syntax differs between Snowflake and DuckDB.
  Keeps every model SQL portable across both targets.
#}
{% macro days_between(start_date, end_date) -%}
  {%- if adapter.type == 'duckdb' -%}
    date_diff('day', {{ start_date }}, {{ end_date }})
  {%- else -%}
    DATEDIFF('day', {{ start_date }}, {{ end_date }})
  {%- endif -%}
{%- endmacro %}


{#
  Raw-table resolver.
  - On the local DuckDB target the pipeline reads from dbt seeds (dbt seed
    materialises them as raw_* tables).
  - On Snowflake it reads from the RAW schema via a declared source.
#}
{% macro raw_source(model_name) -%}
  {%- if target.name == 'dev_local' -%}
    {{ ref('raw_' ~ model_name) }}
  {%- else -%}
    {{ source('raw', model_name) }}
  {%- endif -%}
{%- endmacro %}
