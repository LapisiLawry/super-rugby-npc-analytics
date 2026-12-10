with raw as (
    select * from {{ source('bronze', 'raw_player_seasons') }}
    where not (comp_id = '205' and season_year < 2009)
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
        case
            when nullif(trim(dob), '') > '1900' then trim(dob)
            else null
        end as dob_clean,
        case when height_cm_raw > 0 then cast(height_cm_raw as double) else null end as height_cm,
        case when weight_kg_raw > 0 then cast(weight_kg_raw as double) else null end as weight_kg,
        coalesce(
            nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'),
            nullif(trim(position_name), ''),
            ''
        ) as raw_position,
        case
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%prop%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 1', 'forward 3') then 'Forwards'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%hooker%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'forward 2' then 'Forwards'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%lock%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 4', 'forward 5') then 'Forwards'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%flanker%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%number 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%no. 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%no 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%back row%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%loose%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 6', 'forward 7', 'forward 8') then 'Forwards'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%scrum half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%halfback%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'back 1' then 'Backs'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%fly half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%outside half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%first five%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'back 2' then 'Backs'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%centre%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%center%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('back 4', 'back 5') then 'Backs'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%wing%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%full back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%fullback%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%utility back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%outside back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('back 3', 'back 6', 'back 7') then 'Backs'
            else 'Other'
        end as unit,
        case
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%prop%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 1', 'forward 3') then 'Prop'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%hooker%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'forward 2' then 'Hooker'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%lock%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 4', 'forward 5') then 'Lock'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%flanker%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%number 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%no. 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%no 8%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%back row%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%loose%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('forward 6', 'forward 7', 'forward 8') then 'Loose Forward'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%scrum half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%halfback%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'back 1' then 'Halfback'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%fly half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%outside half%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%first five%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) = 'back 2' then 'First Five'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%centre%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%center%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('back 4', 'back 5') then 'Midfield'
            when lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%wing%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%full back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%fullback%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%utility back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) like '%outside back%'
                 or lower(coalesce(nullif(nullif(nullif(trim(regular_position), ''), '-1'), 'None'), nullif(trim(position_name), ''), '')) in ('back 3', 'back 6', 'back 7') then 'Outside Back'
            else 'Unclassified'
        end as pos_group,
        total_games,
        minutes_played_total,
        -- Semantic shift harmonization: modern Opta puts catches in lineout_takes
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
    from raw
)

select * from cleaned
