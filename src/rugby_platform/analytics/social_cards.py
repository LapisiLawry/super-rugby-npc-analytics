"""Silver Fern Almanac 5-template PNG share card renderers (1080x1350 Portrait & 1080x1920 Story)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.social_templates import (
    HAIRLINE,
    INK,
    LINEN,
    MUTED,
    OBSIDIAN,
    POUNAMU,
    SLATE_BLUE,
    SURFACE,
    bar_rgb,
    club_rgb,
    draw_hook_box,
    draw_kpi_strip,
    draw_player_banner,
    draw_wrapped,
    extract_ovr_metrics,
    load_font,
    new_almanac_canvas,
    strongest_hook,
    to_png_bytes,
)


def breakout_stat_jumps(prev_row: pd.Series, curr_row: pd.Series, limit: int = 7) -> list[tuple[str, float, float, float]]:
    """Compute top YoY per-80 stat jumps between prev_row and curr_row."""
    stats = [
        ("Carries", "carries_p80"), ("Metres", "metres_p80"), ("Defenders Beaten", "defenders_beaten_p80"),
        ("Clean Breaks", "clean_breaks_p80"), ("Tries", "tries_p80"), ("Try Assists", "try_assist_p80"),
        ("Passes", "passes_p80"), ("Offloads", "offloads_p80"), ("Tackles", "tackles_p80"),
        ("Turnovers Won", "turnovers_won_p80"), ("Lineout Catches", "lineout_catches_p80"),
    ]
    jumps = []
    for label, col in stats:
        v0, v1 = prev_row.get(col, np.nan), curr_row.get(col, np.nan)
        if pd.notna(v0) and pd.notna(v1) and (v0 > 0 or v1 > 0):
            d = float(v1) - float(v0)
            jumps.append((label, float(v0), float(v1), d, d / max(float(v0), 0.25)))
    jumps.sort(key=lambda x: (x[3] > 0, x[4], x[3]), reverse=True)
    return [(lbl, v0, v1, d) for lbl, v0, v1, d, _ in jumps[:limit]]


def render_spotlight_card(
    row: pd.Series, dossier: dict, honours: pd.DataFrame, records: list[str], aspect: str = "portrait"
) -> bytes:
    """Render Silver Fern Almanac Spotlight card (1080x1350 Portrait or 1080x1920 Story)."""
    club = club_rgb(row.get("team_name"))
    img, draw, w, h = new_almanac_canvas(aspect, f"{int(row['year'])} {row['competition']} · SPOTLIGHT", club)
    y = draw_player_banner(draw, w, row, dossier)
    y = draw_hook_box(draw, y, w, "Verified Headline Hook", strongest_hook(row, dossier, honours, records), POUNAMU)

    m = extract_ovr_metrics(row, dossier)
    y = draw_kpi_strip(draw, y, w, [
        ("SPORTS OVR", f"{m['ovr']:.0f}", f"{m['tier']} · Impact {m['impact']:.0f}", m["tier_rgb"]),
        ("ALL-TIME %ILE", f"{m['all_time_pct']:.0f}th", f"Role history · {row['pos_group']}", POUNAMU),
        ("PER-80 IMPACT", f"{m['per80']:.0f}", m["sample"], club),
    ])

    draw.text((60, y), "STANDOUT PER-80 NUMBERS (POSITION PERCENTILE)", fill=MUTED, font=load_font("mono", 16))
    y += 30
    max_bars, step = (7, 94) if h > 1500 else (4, 80)
    f_val, f_pct = load_font("mono", 18), load_font("mono", 22)
    for st in dossier.get("strengths", [])[:max_bars]:
        pct, col = float(st["pct"]), bar_rgb(float(st["pct"]))
        right_txt = f"{st['value']:.2f}/80 · {st['rank']}"
        rw = int(draw.textlength(right_txt, font=f_val))
        draw_wrapped(draw, (60, y), st["label"], w - 140 - rw, "sans_bold", 22, INK, 16, 1)
        draw.text((w - 60 - rw, y + 3), right_txt, fill=MUTED, font=f_val)
        draw.rounded_rectangle([60, y + 32, w - 148, y + 58], radius=4, fill=LINEN)
        fw = max(20, int((w - 208) * min(max(pct, 0.0), 100.0) / 100.0))
        draw.rounded_rectangle([60, y + 32, 60 + fw, y + 58], radius=4, fill=col)
        draw.text((w - 130, y + 30), f"{pct:.0f}th", fill=col, font=f_pct)
        y += step

    twins = dossier.get("similar_cross")
    if twins is None or twins.empty:
        twins = dossier.get("similar_same")
    twin_txt = (
        f"Closest {dossier.get('other_comp', 'Cross-Comp')} Twin: {twins.iloc[0]['Player']} "
        f"({int(twins.iloc[0]['Season'])}) · {twins.iloc[0]['Match Strength']} ({twins.iloc[0]['Similarity %']}%)"
        if twins is not None and not twins.empty
        else f"Team Value Share: {float(row.get('team_value_share', 0) or 0):.1f}% of squad impact"
    )
    draw_hook_box(draw, min(y + 6, h - 186), w, "Cross-Comp Fluid Match", twin_txt, club, "sans", 20, 2)
    return to_png_bytes(img)


def render_breakout_card(
    row: pd.Series, prev_row: pd.Series, dossier: dict,
    stat_jumps: list[tuple[str, float, float, float]] | None = None, aspect: str = "portrait",
) -> bytes:
    """Render Breakout: Last Year vs This Year YoY progression PNG card."""
    club = club_rgb(row.get("team_name"))
    prev_yr, curr_yr = int(prev_row["year"]), int(row["year"])
    img, draw, w, h = new_almanac_canvas(aspect, f"BREAKOUT · {prev_yr} -> {curr_yr}", club)
    y = draw_player_banner(draw, w, row, dossier)

    pm, cm = extract_ovr_metrics(prev_row), extract_ovr_metrics(row, dossier)
    d_ovr, d_p80 = cm["ovr"] - pm["ovr"], cm["per80"] - pm["per80"]
    y = draw_kpi_strip(draw, y, w, [
        ("SPORTS OVR JUMP", f"{d_ovr:+.0f}", f"{pm['ovr']:.0f} -> {cm['ovr']:.0f} ({cm['tier']})", POUNAMU if d_ovr >= 0 else MUTED),
        ("PER-80 LEVEL", f"{d_p80:+.0f}", f"{pm['per80']:.0f} -> {cm['per80']:.0f} per-80", club),
        ("WORKLOAD", f"{cm['minutes']}m", f"{pm['minutes']}m -> {cm['minutes']}m ({cm['games']} gms)", OBSIDIAN),
    ])

    limit, step = (7, 104) if h > 1500 else (5, 88)
    jumps = stat_jumps if stat_jumps else breakout_stat_jumps(prev_row, row, limit=limit)
    f_lbl = load_font("mono", 16)
    draw.text((60, y), f"PER-80 STAT PROGRESSION  |  {prev_yr} (MUTED) vs {curr_yr} (POUNAMU)", fill=MUTED, font=f_lbl)
    y += 32
    bar_max_w = w - 280
    for label, v0, v1, delta in jumps[:limit]:
        d_txt = f"{delta:+.2f}/80"
        dw = int(draw.textlength(d_txt, font=f_lbl))
        draw_wrapped(draw, (60, y), label, w - 140 - dw, "sans_bold", 22, INK, 16, 1)
        draw.text((w - 60 - dw, y + 3), d_txt, fill=POUNAMU if delta >= 0 else MUTED, font=f_lbl)
        scale = max(v0, v1, 0.1) * 1.1
        for by, val, col, tag in ((y + 32, v0, MUTED, prev_yr), (y + 54, v1, POUNAMU, curr_yr)):
            bw = max(12, int(bar_max_w * max(val, 0.0) / scale))
            draw.rounded_rectangle([60, by, 60 + bar_max_w, by + 16], radius=3, fill=LINEN)
            draw.rounded_rectangle([60, by, 60 + bw, by + 16], radius=3, fill=col)
            draw.text((74 + bar_max_w, by - 1), f"{tag}: {val:.2f}", fill=col, font=f_lbl)
        y += step
    draw_hook_box(draw, min(y + 6, h - 176), w, "Almanac Context", f"All-Time Standing: {cm['all_time_pct']:.0f}th %ile · {cm['sample']}", club, "sans", 20, 2)
    return to_png_bytes(img)


def render_only_one_card(
    row: pd.Series, dossier: dict, records: list[str], combos: pd.DataFrame | None = None,
    stat_pair: tuple[dict, dict] | None = None, aspect: str = "portrait",
) -> bytes:
    """Render Only One: Rare 2-Stat Combo / First-Since historical outlier card."""
    club = club_rgb(row.get("team_name"))
    img, draw, w, h = new_almanac_canvas(aspect, f"{int(row['year'])} {row['competition']} · ONLY ONE", club)
    y = draw_player_banner(draw, w, row, dossier)
    headline = strongest_hook(row, dossier, pd.DataFrame(), records, combos=combos)
    y = draw_hook_box(draw, y, w, "Historical Outlier", headline, POUNAMU, role="serif", start_sz=38, max_lines=4)

    st_list = dossier.get("strengths", [])
    pair = stat_pair or (
        st_list[0] if len(st_list) > 0 else {"label": "Carries", "value": float(row.get("carries_p80", 0) or 0), "pct": 50.0, "rank": "-"},
        st_list[1] if len(st_list) > 1 else {"label": "Tackles", "value": float(row.get("tackles_p80", 0) or 0), "pct": 50.0, "rank": "-"},
    )
    box_w, box_h = (w - 140) // 2, (200 if h > 1500 else 174)
    for idx, st in enumerate(pair):
        bx, pct, col = 60 + idx * (box_w + 20), float(st.get("pct", 50.0)), (POUNAMU if idx == 0 else club)
        draw.rounded_rectangle([bx, y, bx + box_w, y + box_h], radius=6, fill=SURFACE, outline=HAIRLINE, width=1)
        draw.rectangle([bx, y, bx + box_w, y + 5], fill=col)
        draw_wrapped(draw, (bx + 20, y + 18), str(st["label"]).upper(), box_w - 40, "mono", 16, MUTED, 13, 1)
        draw.text((bx + 20, y + 48), f"{float(st['value']):.2f}/80", fill=INK, font=load_font("mono", 44))
        draw.rounded_rectangle([bx + 20, y + 114, bx + box_w - 20, y + 132], radius=4, fill=LINEN)
        fw = max(16, int((box_w - 40) * min(max(pct, 0.0), 100.0) / 100.0))
        draw.rounded_rectangle([bx + 20, y + 114, bx + 20 + fw, y + 132], radius=4, fill=col)
        draw_wrapped(draw, (bx + 20, y + 142), f"{pct:.0f}th %ile · {st.get('rank', '-')}", box_w - 40, "mono", 16, col, 13, 1)
    y += box_h + 20

    m = extract_ovr_metrics(row, dossier)
    y = draw_kpi_strip(draw, y, w, [
        ("SPORTS OVR", f"{m['ovr']:.0f}", f"{m['tier']} · Impact {m['impact']:.0f}", m["tier_rgb"]),
        ("ALL-TIME %ILE", f"{m['all_time_pct']:.0f}th", f"{row['pos_group']} archive", POUNAMU),
        ("SAMPLE", f"{m['games']}G", f"{m['minutes']} mins played", club),
    ])
    extra = list(records[1:3]) + ([f"{c['Club']} ({c['Role Rarity']}): {c['Metric A']} & {c['Metric B']}" for _, c in combos.head(2).iterrows()] if combos is not None and not combos.empty else [])
    if extra and y < h - 180:
        draw_hook_box(draw, y, w, "Verified Club & Record Ledger", " | ".join(extra[:2]), club, "sans", 19, 3)
    return to_png_bytes(img)


def render_then_vs_now_card(
    row_a: pd.Series, row_b: pd.Series, match_strength: str, sim_pct: float,
    shared_bars: list[tuple[str, float, float, float, float]], aspect: str = "portrait",
) -> bytes:
    """Render Silver Fern Almanac 'THEN vs NOW' mirrored comparison PNG card."""
    img, draw, w, h = new_almanac_canvas(aspect, f"THEN vs NOW · {match_strength.upper()} ({sim_pct:.1f}%)", club_rgb(row_b.get("team_name")))
    card_w, card_h = 468, (272 if h > 1500 else 248)
    for x0, row, col in ((60, row_a, SLATE_BLUE), (552, row_b, POUNAMU)):
        draw.rounded_rectangle([x0, 90, x0 + card_w, 90 + card_h], radius=6, fill=SURFACE, outline=HAIRLINE, width=1)
        draw.rectangle([x0, 90, x0 + card_w, 96], fill=col)
        cy = draw_wrapped(draw, (x0 + 20, 110), str(row["player_name"]), card_w - 40, "serif", 42, INK, 24, 2) + 4
        cy = draw_wrapped(draw, (x0 + 20, cy), f"{int(row['year'])} {row['competition']} · {row['team_name']}", card_w - 40, "sans_bold", 19, col, 14, 2) + 4
        m = extract_ovr_metrics(row)
        h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
        w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
        draw_wrapped(draw, (x0 + 20, cy), f"{row['pos_group']} · {h_s}/{w_s} · {m['sample']}", card_w - 40, "mono", 15, MUTED, 12, 1)
        draw.text((x0 + 20, 90 + card_h - 36), f"OVR {m['ovr']:.0f} · {m['all_time_pct']:.0f}th %ile · P80 {m['per80']:.0f}", fill=col, font=load_font("mono", 16))

    y = 90 + card_h + 24
    draw.text((60, y), "ERA-ADJUSTED POSITION PERCENTILES (PER 80)", fill=MUTED, font=load_font("mono", 16))
    y += 32
    mid, max_bar = w // 2, 326
    max_rows, step = (11, 114) if h > 1500 else (7, 104)
    f_stat, f_sm = load_font("sans_bold", 21), load_font("mono", 16)
    for label, va, pa, vb, pb in shared_bars[:max_rows]:
        draw.text((mid - draw.textlength(label, font=f_stat) / 2, y), label, fill=INK, font=f_stat)
        draw.rounded_rectangle([mid - max_bar - 18, y + 32, mid - 18, y + 60], radius=4, fill=LINEN)
        wa = max(12, int(max_bar * min(max(pa, 0.0), 100.0) / 100.0))
        draw.rounded_rectangle([mid - 18 - wa, y + 32, mid - 18, y + 60], radius=4, fill=SLATE_BLUE)
        draw.text((60, y + 35), f"{va:.2f} ({pa:.0f}%)", fill=SLATE_BLUE, font=f_sm)
        draw.rounded_rectangle([mid + 18, y + 32, mid + 18 + max_bar, y + 60], radius=4, fill=LINEN)
        wb = max(12, int(max_bar * min(max(pb, 0.0), 100.0) / 100.0))
        draw.rounded_rectangle([mid + 18, y + 32, mid + 18 + wb, y + 60], radius=4, fill=POUNAMU)
        r_txt = f"{vb:.2f} ({pb:.0f}%)"
        draw.text((w - 60 - draw.textlength(r_txt, font=f_sm), y + 35), r_txt, fill=POUNAMU, font=f_sm)
        y += step
    return to_png_bytes(img)


def render_top5_card(
    leaders_df: pd.DataFrame, title: str, subtitle: str, stat_label: str = "Sports OVR",
    stat_col: str = "sports_ovr", highlight_player_id: str | None = None, aspect: str = "portrait",
) -> bytes:
    """Render Top 5 Leaderboard graphic for a position, season, or competition."""
    top = leaders_df.head(5).copy()
    first_club = club_rgb(top.iloc[0].get("team_name")) if not top.empty else POUNAMU
    img, draw, w, h = new_almanac_canvas(aspect, f"TOP 5 LEADERBOARD · {stat_label}", first_club)
    y = draw_wrapped(draw, (60, 88), title, w - 120, "serif", 58, INK, 34, 2) + 4
    y = draw_wrapped(draw, (60, y), subtitle, w - 120, "sans", 22, MUTED, 16, 2) + 14
    draw.line([(60, y), (w - 60, y)], fill=HAIRLINE, width=1)
    y += 22
    gap, row_h = 18, min(220 if h > 1500 else 174, ((h - 76 - y) - 72) // 5)
    vals = [float(r[stat_col]) if stat_col in r.index and pd.notna(r[stat_col]) else extract_ovr_metrics(r)["ovr"] for _, r in top.iterrows()]
    max_v = max(vals) if vals else 100.0
    f_rank, f_val, f_sub = load_font("mono", 38), load_font("mono", 42), load_font("mono", 16)
    for idx, ((_, r), val) in enumerate(zip(top.iterrows(), vals)):
        club = club_rgb(r.get("team_name"))
        is_hl = highlight_player_id is not None and r.get("player_id") == highlight_player_id
        draw.rounded_rectangle([60, y, w - 60, y + row_h], radius=6, fill=SURFACE, outline=POUNAMU if is_hl else HAIRLINE, width=2 if is_hl else 1)
        draw.rectangle([60, y, 68, y + row_h], fill=club)
        draw.text((88, y + 26), f"{idx + 1:02d}", fill=POUNAMU if idx == 0 else MUTED, font=f_rank)
        m = extract_ovr_metrics(r)
        val_txt = f"{val:.1f}" if stat_col.endswith("_p80") else f"{val:.0f}"
        vw = int(draw.textlength(val_txt, font=f_val))
        draw.text((w - 84 - vw, y + 20), val_txt, fill=POUNAMU if idx == 0 else INK, font=f_val)
        draw.text((w - 84 - int(draw.textlength(stat_label, font=f_sub)), y + 72), stat_label, fill=MUTED, font=f_sub)
        name_w = w - 260 - vw
        ny = draw_wrapped(draw, (164, y + 20), str(r["player_name"]), name_w, "serif", 40, INK, 24, 1)
        draw_wrapped(draw, (164, ny + 2), f"{int(r['year'])} {r['competition']} · {r['team_name']} · {m['sample']}", name_w, "sans", 18, MUTED, 14, 2)
        if row_h >= 150:
            draw.rounded_rectangle([164, y + row_h - 32, w - 84, y + row_h - 18], radius=3, fill=LINEN)
            fw = max(18, int((w - 248) * min(max(val, 0.0) / max(max_v, 1.0), 1.0)))
            draw.rounded_rectangle([164, y + row_h - 32, 164 + fw, y + row_h - 18], radius=3, fill=POUNAMU if idx == 0 else club)
        y += row_h + gap
    return to_png_bytes(img)
