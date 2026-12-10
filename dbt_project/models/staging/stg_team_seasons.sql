with raw as (
    select * from {{ source('bronze', 'raw_team_seasons') }}
    where not (comp_id = '205' and season_year < 2009)
)

select
    source_file,
    comp_id,
    competition,
    cast(file_year as integer) as file_year,
    cast(season_year as integer) as year,
    cast(team_id as varchar) as team_id,
    case trim(team_name)
        when 'Brumbies' then 'ACT Brumbies'
        when 'Force' then 'Western Force'
        when 'Rebels' then 'Melbourne Rebels'
        when 'Reds' then 'Queensland Reds'
        when 'Waratahs' then 'NSW Waratahs'
        when 'Bay Of Plenty' then 'Bay of Plenty'
        when 'Manawatu' then 'Manawatū'
        else trim(team_name)
    end as team_name,
    coalesce(total_games, 0) as total_games,
    coalesce(carries, 0) as carries,
    coalesce(metres, 0) as metres,
    coalesce(tackles, 0) as tackles,
    coalesce(missed_tackles, 0) as missed_tackles,
    coalesce(rucks_won, 0) as rucks_won,
    coalesce(rucks_lost, 0) as rucks_lost,
    coalesce(lineouts_won, 0) as lineouts_won,
    coalesce(lineouts_lost_raw, 0) as lineouts_lost,
    coalesce(scrums_won, 0) as scrums_won,
    coalesce(scrums_lost, 0) as scrums_lost,
    coalesce(tries, 0) as tries,
    coalesce(points, 0) as points
from raw
