with raw as (
    select * from {{ source('bronze', 'raw_team_seasons') }}
    where not (comp_id = '205' and season_year < 2009)
),

fixes as (
    select * from {{ ref('team_name_fixes') }}
)

select
    r.source_file,
    r.comp_id,
    r.competition,
    cast(r.file_year as integer) as file_year,
    cast(r.season_year as integer) as year,
    cast(r.team_id as varchar) as team_id,
    coalesce(f.canonical_name, trim(r.team_name)) as team_name,
    coalesce(r.total_games, 0) as total_games,
    coalesce(r.carries, 0) as carries,
    coalesce(r.metres, 0) as metres,
    coalesce(r.tackles, 0) as tackles,
    coalesce(r.missed_tackles, 0) as missed_tackles,
    coalesce(r.rucks_won, 0) as rucks_won,
    coalesce(r.rucks_lost, 0) as rucks_lost,
    coalesce(r.lineouts_won, 0) as lineouts_won,
    coalesce(r.lineouts_lost_raw, 0) as lineouts_lost,
    coalesce(r.scrums_won, 0) as scrums_won,
    coalesce(r.scrums_lost, 0) as scrums_lost,
    coalesce(r.tries, 0) as tries,
    coalesce(r.points, 0) as points
from raw r
left join fixes f on trim(r.team_name) = f.raw_name
