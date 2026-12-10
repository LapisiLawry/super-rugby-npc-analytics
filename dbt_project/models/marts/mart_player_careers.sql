with seasons as (
    select * from {{ ref('mart_player_seasons') }}
),

most_mins_season as (
    select
        *,
        row_number() over (
            partition by player_id
            order by minutes_played_total desc, tries desc, year desc
        ) as mins_rn
    from seasons
),

agg as (
    select
        player_id,
        arg_max(player_name, year) as player_name,
        arg_max(pos_group, minutes_played_total) as primary_pos_group,
        min(year) as first_year,
        max(year) as last_year,
        count(*) as total_player_seasons,
        sum(total_games) as career_games,
        sum(minutes_played_total) as career_minutes,
        sum(tries) as career_tries,
        sum(carries) as career_carries,
        sum(metres) as career_metres,
        round(sum(metres) / nullif(sum(carries), 0), 2) as career_av_gain,
        sum(tackles) as career_tackles,
        round(sum(tackles) / nullif(sum(tackles) + sum(missed_tackles), 0) * 100.0, 1) as career_tackle_pct,
        sum(turnovers_won) as career_turnovers_won,
        string_agg(distinct split_part(team_name, ' / ', 1), ', ' order by split_part(team_name, ' / ', 1)) as teams
    from seasons
    group by player_id
)

select
    a.*,
    r.year as most_minutes_year,
    r.competition as most_minutes_competition,
    r.team_name as most_minutes_team
from agg a
left join most_mins_season r
  on a.player_id = r.player_id and r.mins_rn = 1
