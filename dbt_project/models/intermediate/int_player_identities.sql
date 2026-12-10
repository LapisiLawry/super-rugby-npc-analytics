with staged as (
    select
        *,
        regexp_replace(lower(strip_accents(raw_player_name)), '[^a-z]', '', 'g') as name_norm
    from {{ ref('stg_player_seasons') }}
),

-- Merge split Opta player_ids that share normalized name + DOB (taking newest ID)
id_map_source as (
    select
        raw_player_id,
        last_value(raw_player_id) over (
            partition by name_norm, dob_clean
            order by year, raw_player_id
            rows between unbounded preceding and unbounded following
        ) as canonical_player_id
    from staged
    where dob_clean is not null and name_norm != ''
),

id_map as (
    select
        raw_player_id,
        max(canonical_player_id) as canonical_player_id
    from id_map_source
    group by raw_player_id
),

with_canonical as (
    select
        s.*,
        coalesce(m.canonical_player_id, s.raw_player_id) as player_id
    from staged s
    left join id_map m on s.raw_player_id = m.raw_player_id
),

-- Resolve canonical display name, aliases, and backfill profile attributes across seasons
profile_rollups as (
    select
        player_id,
        arg_max(raw_player_name, year) as canonical_name,
        arg_max(height_cm, case when height_cm is not null then year end) as latest_height_cm,
        arg_max(weight_kg, case when weight_kg is not null then year end) as latest_weight_kg,
        arg_max(dob_clean, case when dob_clean is not null then year end) as latest_dob,
        string_agg(distinct raw_player_name, ', ' order by raw_player_name) as all_spellings
    from with_canonical
    group by player_id
),

pos_counts as (
    select
        player_id,
        unit,
        pos_group,
        count(*) as cnt,
        row_number() over (partition by player_id order by count(*) desc, pos_group) as rn
    from with_canonical
    where pos_group != 'Unclassified'
    group by player_id, unit, pos_group
),

pos_mode as (
    select player_id, unit as mode_unit, pos_group as mode_pos_group
    from pos_counts
    where rn = 1
)

select
    c.source_file,
    c.comp_id,
    c.competition,
    c.file_year,
    c.year,
    c.raw_player_id,
    c.player_id as canonical_player_id,
    c.player_id,
    pr.canonical_name as player_name,
    coalesce(
        nullif(
            trim(both ', ' from regexp_replace(
                replace(', ' || pr.all_spellings || ', ', ', ' || pr.canonical_name || ', ', ', '),
                ',\s*,', ','
            )),
            ''
        ),
        ''
    ) as all_names,
    c.player_team_id,
    c.team_name,
    coalesce(c.dob_clean, pr.latest_dob) as dob_clean,
    coalesce(c.height_cm, pr.latest_height_cm) as height_cm,
    coalesce(c.weight_kg, pr.latest_weight_kg) as weight_kg,
    round(
        datediff('day', try_cast(coalesce(c.dob_clean, pr.latest_dob) as date), make_date(c.year, 7, 1)) / 365.25,
        1
    ) as age,
    c.raw_position,
    case when c.pos_group = 'Unclassified' then coalesce(pm.mode_unit, 'Other') else c.unit end as unit,
    case when c.pos_group = 'Unclassified' then coalesce(pm.mode_pos_group, 'Unclassified') else c.pos_group end as pos_group,
    c.total_games,
    c.minutes_played_total,
    c.lineout_catches,
    c.penalties_conceded,
    c.carries,
    c.metres,
    c.clean_breaks,
    c.defenders_beaten,
    c.offloads,
    c.passes,
    c.try_assist,
    c.tries,
    c.points,
    c.tackles,
    c.missed_tackles,
    c.turnovers_won,
    c.turnovers_conceded,
    c.lineout_won_steal,
    c.kicks_from_hand,
    c.conversion_goals,
    c.penalty_goals,
    c.missed_conversion_goals,
    c.missed_penalty_goals,
    c.pen_defs,
    c.pen_offs,
    c.bad_passes,
    c.lineouts_won,
    c.throws_lost,
    c.yellow_cards,
    c.red_cards,
    c.post_contact_metres,
    c.av_post_contact_metres,
    c.carries_crossed_gain_line,
    c.carries_not_made_gain_line,
    c.av_gain,
    c.carry_dominant,
    c.dominant_carry_percent,
    c.dominant_tackles,
    c.tackle_turnover,
    c.tackle_try_saver,
    c.tackle_offload_allowed,
    c.tackle_penalty_conceded,
    c.ruck_arrival,
    c.ruck_arrival_attack,
    c.ruck_arrival_defence,
    c.att_ruck_arrival_effectiveness,
    c.def_ruck_arrival_effectiveness,
    c.line_break_assists,
    c.touches,
    c.handling_error,
    c.kick_metres,
    c.carries_one_out_drive,
    c.carries_one_out_drive_metres,
    c.carries_pick_and_go,
    c.carries_pick_and_go_metres,
    c.carries_kick_return,
    c.carries_kick_return_metres,
    c.carries_support_metres,
    c.ruck_arrivals_within_1st_3,
    c.tackle_height_legs,
    c.tackle_height_lower_torso,
    c.tackle_height_upper_torso,
    c.tackle_height_no_contact,
    c.tackles_try_conceded
from with_canonical c
join profile_rollups pr on c.player_id = pr.player_id
left join pos_mode pm on c.player_id = pm.player_id
