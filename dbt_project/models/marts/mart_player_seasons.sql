with seasons as (
    select * from {{ ref('int_player_seasons_dedup') }}
),

qualified_pcts as (
    select
        row_id,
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
        ) as sql_tackles_p80_pos_pct
    from seasons
    where minutes_played_total >= 300
)

select
    s.*,
    q.sql_metres_p80_pos_pct,
    q.sql_tackles_p80_pos_pct,
    dense_rank() over (
        partition by s.competition, s.year, s.pos_group
        order by coalesce(s.tries, 0) desc, coalesce(s.metres, 0) desc
    ) as sql_tries_pos_rank,
    s.minutes_played_total - lag(s.minutes_played_total) over (
        partition by s.competition, s.player_id
        order by s.year
    ) as yoy_minutes_delta,
    s.tries - lag(s.tries) over (
        partition by s.competition, s.player_id
        order by s.year
    ) as yoy_tries_delta,
    s.metres - lag(s.metres) over (
        partition by s.competition, s.player_id
        order by s.year
    ) as yoy_metres_delta
from seasons s
left join qualified_pcts q on s.row_id = q.row_id
