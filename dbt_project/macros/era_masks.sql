{% macro mask_turnover_era(expr, comp_col='competition', year_col='year') -%}
case
    when ({{ comp_col }} = 'Super Rugby' and {{ year_col }} < 2014)
      or ({{ comp_col }} = 'NPC' and {{ year_col }} < 2016) then null
    else {{ expr }}
end
{%- endmacro %}

{% macro mask_tier2_era(expr, comp_col='competition', year_col='year') -%}
case
    when ({{ comp_col }} = 'Super Rugby' and {{ year_col }} < 2022)
      or ({{ comp_col }} = 'NPC' and {{ year_col }} < 2021) then null
    else {{ expr }}
end
{%- endmacro %}

{% macro mask_tier2_partial_era(expr, comp_col='competition', year_col='year') -%}
case
    when ({{ comp_col }} = 'Super Rugby' and {{ year_col }} < 2022)
      or ({{ comp_col }} = 'NPC' and {{ year_col }} < 2021)
      or {{ year_col }} in (2021, 2022) then null
    else {{ expr }}
end
{%- endmacro %}

{% macro mask_tier3_era(expr, year_col='year') -%}
case
    when {{ year_col }} < 2026 then null
    else {{ expr }}
end
{%- endmacro %}
