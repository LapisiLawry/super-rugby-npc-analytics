with teams as (
    select * from {{ ref('stg_team_seasons') }}
)

select
    competition || '|' || cast(year as varchar) || '|' || team_id as team_season_id,
    competition,
    year,
    team_id,
    team_name,
    total_games,
    carries,
    metres,
    round(metres / nullif(carries, 0), 2) as metres_per_carry,
    tackles,
    missed_tackles,
    round(tackles / nullif(tackles + missed_tackles, 0) * 100.0, 1) as tackle_pct,
    rucks_won,
    rucks_lost,
    round(rucks_won / nullif(rucks_won + rucks_lost, 0) * 100.0, 1) as ruck_retention_pct,
    lineouts_won,
    lineouts_lost,
    round(lineouts_won / nullif(lineouts_won + lineouts_lost, 0) * 100.0, 1) as lineout_success_pct,
    scrums_won,
    scrums_lost,
    round(scrums_won / nullif(scrums_won + scrums_lost, 0) * 100.0, 1) as scrum_success_pct,
    tries,
    points,
    rank() over (partition by competition, year order by points desc, tries desc) as scoring_rank
from teams
