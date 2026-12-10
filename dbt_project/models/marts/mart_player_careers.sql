with seasons as (
    select * from {{ ref('mart_player_seasons') }}
),

ranked_seasons as (
    select
        *,
        row_number() over (
            partition by player_id
            order by minutes_played_total desc, tries desc, year desc
        ) as peak_rn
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
        sum(tackles) as career_tackles,
        sum(turnovers_won) as career_turnovers_won,
        string_agg(distinct split_part(team_name, ' / ', 1), ', ' order by split_part(team_name, ' / ', 1)) as teams
    from seasons
    group by player_id
)

select
    a.*,
    r.year as peak_minutes_year,
    r.competition as peak_minutes_competition,
    r.team_name as peak_minutes_team
from agg a
left join ranked_seasons r
  on a.player_id = r.player_id and r.peak_rn = 1
