{#
  Standard schema-name behaviour:
  staging/intermediate/mart custom schemas become <target_schema>_<custom>
  so layers never collide inside one warehouse schema.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- set default_schema = target.schema -%}
  {%- if custom_schema_name is none -%}
    {{ default_schema }}
  {%- else -%}
    {{ default_schema }}_{{ custom_schema_name | trim }}
  {%- endif -%}
{%- endmacro %}
