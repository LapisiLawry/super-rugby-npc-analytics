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
),

pos_bio_medians as (
    select
        pos_group,
        median(case when height_cm between 155 and 220 then height_cm end) as pos_med_h,
        median(case when weight_kg between 60 and 160 then weight_kg end) as pos_med_w
    from with_canonical
    where pos_group != 'Unclassified'
    group by pos_group
),

player_max_year as (
    select
        player_id,
        max(year) as max_year
    from with_canonical
    group by player_id
),

height_counts as (
    select
        wc.player_id,
        wc.height_cm,
        sum(case when wc.year >= pmy.max_year - 3 then 2.0 else 1.0 end) as recency_score,
        count(*) as freq,
        max(wc.year) as latest_yr,
        sum(wc.minutes_played_total) as mins_sum
    from with_canonical wc
    join player_max_year pmy on wc.player_id = pmy.player_id
    where wc.height_cm between 155 and 220
    group by wc.player_id, wc.height_cm
),

height_consensus as (
    select
        hc.player_id,
        hc.height_cm as canonical_height_cm
    from (
        select
            hc.*,
            row_number() over (
                partition by hc.player_id
                order by
                    hc.recency_score desc,
                    hc.freq desc,
                    abs(hc.height_cm - coalesce(pbm.pos_med_h, hc.height_cm)) asc,
                    hc.latest_yr desc,
                    hc.mins_sum desc
            ) as rn
        from height_counts hc
        left join pos_mode pm on hc.player_id = pm.player_id
        left join pos_bio_medians pbm on pm.mode_pos_group = pbm.pos_group
    ) hc
    where rn = 1
),

weight_counts as (
    select
        wc.player_id,
        wc.weight_kg,
        sum(case when wc.year >= pmy.max_year - 3 then 2.0 else 1.0 end) as recency_score,
        count(*) as freq,
        max(wc.year) as latest_yr,
        sum(wc.minutes_played_total) as mins_sum
    from with_canonical wc
    join player_max_year pmy on wc.player_id = pmy.player_id
    where wc.weight_kg between 60 and 160
    group by wc.player_id, wc.weight_kg
),

weight_consensus as (
    select
        wco.player_id,
        wco.weight_kg as canonical_weight_kg
    from (
        select
            wco.*,
            row_number() over (
                partition by wco.player_id
                order by
                    wco.recency_score desc,
                    wco.freq desc,
                    abs(wco.weight_kg - coalesce(pbm.pos_med_w, wco.weight_kg)) asc,
                    wco.latest_yr desc,
                    wco.mins_sum desc
            ) as rn
        from weight_counts wco
        left join pos_mode pm on wco.player_id = pm.player_id
        left join pos_bio_medians pbm on pm.mode_pos_group = pbm.pos_group
    ) wco
    where rn = 1
),

weight_stats as (
    select
        wc.player_id,
        median(wc.weight_kg) as player_median_w,
        count(*) as weight_seasons,
        arg_min(wc.weight_kg, abs(wc.weight_kg - coalesce(pbm.pos_med_w, wc.weight_kg))) as closest_to_pos_w
    from with_canonical wc
    left join pos_mode pm on wc.player_id = pm.player_id
    left join pos_bio_medians pbm on pm.mode_pos_group = pbm.pos_group
    where wc.weight_kg between 60 and 160
    group by wc.player_id
),

same_year_weight as (
    select
        wc.player_id,
        wc.year,
        max(wc.weight_kg) - min(wc.weight_kg) as yr_weight_spread,
        arg_min(wc.weight_kg, abs(wc.weight_kg - wcon.canonical_weight_kg)) as yr_best_weight
    from with_canonical wc
    left join weight_consensus wcon on wc.player_id = wcon.player_id
    where wc.weight_kg between 60 and 160
    group by wc.player_id, wc.year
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
    coalesce(hc.canonical_height_cm, case when c.height_cm between 155 and 220 then c.height_cm else null end) as height_cm,
    c.height_cm as height_cm_raw,
    case
        when c.weight_kg is null or c.weight_kg not between 60 and 160 then wcon.canonical_weight_kg
        when sy.yr_weight_spread >= 5 then sy.yr_best_weight
        when ws.weight_seasons = 2 and abs(c.weight_kg - ws.player_median_w) >= 7.5 then ws.closest_to_pos_w
        when wf.freq = 1 and abs(c.weight_kg - ws.player_median_w) >= 10 then wcon.canonical_weight_kg
        else c.weight_kg
    end as weight_kg,
    c.weight_kg as weight_kg_raw,
    (
        (c.height_cm is not null and coalesce(hc.canonical_height_cm, case when c.height_cm between 155 and 220 then c.height_cm else null end) != c.height_cm)
        or (
            c.weight_kg is not null
            and case
                when c.weight_kg not between 60 and 160 then wcon.canonical_weight_kg
                when sy.yr_weight_spread >= 5 then sy.yr_best_weight
                when ws.weight_seasons = 2 and abs(c.weight_kg - ws.player_median_w) >= 7.5 then ws.closest_to_pos_w
                when wf.freq = 1 and abs(c.weight_kg - ws.player_median_w) >= 10 then wcon.canonical_weight_kg
                else c.weight_kg
            end != c.weight_kg
        )
    ) as biometrics_reconciled,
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
left join height_consensus hc on c.player_id = hc.player_id
left join weight_consensus wcon on c.player_id = wcon.player_id
left join weight_stats ws on c.player_id = ws.player_id
left join weight_counts wf on c.player_id = wf.player_id and c.weight_kg = wf.weight_kg
left join same_year_weight sy on c.player_id = sy.player_id and c.year = sy.year
