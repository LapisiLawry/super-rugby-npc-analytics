with seasons as (
    select * from {{ ref('int_player_seasons_dedup') }}
)

select
    *,
    -- SQL Window Functions: positional percentiles, rankings, and YoY deltas
    round(
        percent_rank() over (
            partition by competition, year, pos_group
            order by metres_p80
        ) * 100.0,
        1
    ) as sql_metres_p80_pos_pct,
    round(
        percent_rank() over (
            partition by competition, year, pos_group
            order by tackles_p80
        ) * 100.0,
        1
    ) as sql_tackles_p80_pos_pct,
    dense_rank() over (
        partition by competition, year, pos_group
        order by coalesce(tries, 0) desc, coalesce(metres, 0) desc
    ) as sql_tries_pos_rank,
    minutes_played_total - lag(minutes_played_total) over (
        partition by competition, player_id
        order by year
    ) as yoy_minutes_delta,
    tries - lag(tries) over (
        partition by competition, player_id
        order by year
    ) as yoy_tries_delta,
    metres - lag(metres) over (
        partition by competition, player_id
        order by year
    ) as yoy_metres_delta
from seasons
