with raw as (
    select * from {{ source('bronze', 'raw_player_seasons') }}
    where not (comp_id = '205' and season_year < 2009)
),

fixes as (
    select * from {{ ref('team_name_fixes') }}
),

dob_overrides as (
    select * from {{ ref('player_dob_overrides') }}
),

with_pos_str as (
    select
        r.*,
        coalesce(f.canonical_name, trim(r.team_name)) as clean_team_name,
        nullif(trim(cast(d.dob_override as varchar)), '') as dob_override_clean,
        coalesce(
            nullif(nullif(nullif(trim(r.regular_position), ''), '-1'), 'None'),
            nullif(trim(r.position_name), ''),
            ''
        ) as raw_pos_clean
    from raw r
    left join fixes f on trim(r.team_name) = f.raw_name
    left join dob_overrides d on lower(trim(r.player_name)) = lower(trim(d.player_name))
),

cleaned as (
    select
        source_file,
        comp_id,
        competition,
        cast(file_year as integer) as file_year,
        cast(season_year as integer) as year,
        cast(player_id as varchar) as raw_player_id,
        cast(player_team_id as varchar) as player_team_id,
        trim(player_name) as raw_player_name,
        clean_team_name as team_name,
        coalesce(
            dob_override_clean,
            case
                when nullif(trim(dob), '') > '1900' then trim(dob)
                else null
            end
        ) as dob_clean,
        case when height_cm_raw > 0 then cast(height_cm_raw as double) else null end as height_cm,
        case when weight_kg_raw > 0 then cast(weight_kg_raw as double) else null end as weight_kg,
        raw_pos_clean as raw_position,
        {{ map_position_unit('raw_pos_clean') }} as unit,
        {{ map_position_group('raw_pos_clean') }} as pos_group,
        total_games,
        minutes_played_total,
        case
            when has_lineout_takes then lineout_takes
            else lineouts_to_own_player
        end as lineout_catches,
        case
            when penalties_conceded is null or penalties_conceded = 0
                then coalesce(pen_defs, 0) + coalesce(pen_offs, 0)
            else penalties_conceded
        end as penalties_conceded,
        carries,
        metres,
        clean_breaks,
        defenders_beaten,
        offloads,
        passes,
        try_assist,
        tries,
        points,
        tackles,
        missed_tackles,
        turnovers_won,
        turnovers_conceded,
        lineout_won_steal,
        kicks_from_hand,
        conversion_goals,
        penalty_goals,
        missed_conversion_goals,
        missed_penalty_goals,
        pen_defs,
        pen_offs,
        bad_passes,
        lineouts_won,
        throws_lost,
        yellow_cards,
        red_cards,
        post_contact_metres,
        av_post_contact_metres,
        carries_crossed_gain_line,
        carries_not_made_gain_line,
        av_gain,
        carry_dominant,
        dominant_carry_percent,
        dominant_tackles,
        tackle_turnover,
        tackle_try_saver,
        tackle_offload_allowed,
        tackle_penalty_conceded,
        ruck_arrival,
        ruck_arrival_attack,
        ruck_arrival_defence,
        att_ruck_arrival_effectiveness,
        def_ruck_arrival_effectiveness,
        line_break_assists,
        touches,
        handling_error,
        kick_metres,
        carries_one_out_drive,
        carries_one_out_drive_metres,
        carries_pick_and_go,
        carries_pick_and_go_metres,
        carries_kick_return,
        carries_kick_return_metres,
        carries_support_metres,
        ruck_arrivals_within_1st_3,
        tackle_height_legs,
        tackle_height_lower_torso,
        tackle_height_upper_torso,
        tackle_height_no_contact,
        tackles_try_conceded
    from with_pos_str
)

select * from cleaned
