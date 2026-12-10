"""1080x1350 Instagram-ready PNG generator for Spotlight & Then-vs-Now cards."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350
BG = (13, 21, 34)
CARD = (22, 33, 52)
BORDER = (46, 68, 98)
WHITE = (245, 248, 252)
MUTED = (158, 174, 198)
TEAL = (29, 179, 146)
GOLD = (242, 184, 75)
CORAL = (224, 102, 74)
BLUE = (58, 155, 220)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


def _bar_rgb(pct: float) -> tuple[int, int, int]:
    if pct >= 85:
        return TEAL
    if pct >= 65:
        return BLUE
    if pct >= 40:
        return GOLD
    return CORAL


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_spotlight_card(row: pd.Series, dossier: dict, honours: pd.DataFrame, records: list[str]) -> bytes:
    """Render a 1080x1350 'Shining Lights' PNG spotlight card for Instagram/LinkedIn."""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_tag = _font(24, bold=True)
    f_title = _font(58, bold=True)
    f_sub = _font(30, bold=False)
    f_big = _font(72, bold=True)
    f_label = _font(26, bold=True)
    f_body = _font(24, bold=False)
    f_small = _font(20, bold=False)

    # Header accent bar
    draw.rectangle([0, 0, W, 14], fill=TEAL)
    tags = [t for t in (dossier.get("freak_tag"), dossier.get("player_type_tag")) if t]
    badge_txt = " · ".join(t.upper() for t in tags) if tags else "SPOTLIGHT"
    comp_tag = f"{int(row['year'])} {row['competition'].upper()}  |  {badge_txt}"
    draw.text((64, 52), comp_tag[:56], fill=TEAL, font=f_tag)
    draw.text((64, 92), str(row["player_name"]), fill=WHITE, font=f_title)

    h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
    w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
    age_s = f"Age {row['age']:.0f}" if pd.notna(row.get("age")) else ""
    meta = f"{row['team_name']}  |  {row['pos_group']}  |  {h_s} / {w_s}  |  {age_s}".strip(" |")
    draw.text((64, 170), meta, fill=MUTED, font=f_sub)
    draw.text((64, 214), str(dossier.get("plays_like", "")), fill=GOLD, font=f_body)

    # Top KPI strip (3 boxes)
    drivers = dossier["drivers"]
    imp = drivers.get("impact_rating", 50)
    imp_pct = drivers.get("rating_pct", 50)
    p80_rat = drivers.get("rating_per80", 50)
    kpis = [
        ("IMPACT RATING", f"{imp:.0f}", f"{imp_pct:.0f}th %ile in role"),
        ("PER-80 LEVEL", f"{p80_rat:.0f}", f"{int(row['minutes_played_total'])} mins ({int(row['total_games'])} gms)"),
        ("TEAM VALUE", f"{row.get('team_value_share', 0):.1f}%", "Share of squad value"),
    ]
    for i, (k_lbl, k_val, k_sub) in enumerate(kpis):
        x0 = 64 + i * 324
        draw.rounded_rectangle([x0, 272, x0 + 304, 444], radius=18, fill=CARD, outline=BORDER, width=2)
        draw.text((x0 + 24, 294), k_lbl, fill=MUTED, font=f_small)
        draw.text((x0 + 24, 326), k_val, fill=WHITE, font=f_big)
        draw.text((x0 + 24, 404), k_sub, fill=TEAL, font=f_small)

    # Headline #1 / Record Pill
    headline = (
        records[0]
        if records
        else (
            f"{honours.iloc[0]['Rank']} in {honours.iloc[0]['Stat']} ({honours.iloc[0]['Scope']})"
            if not honours.empty
            else f"{int(row['carries'])} carries | {int(row['metres'])}m | {int(row['tackles'])} tackles"
        )
    )
    draw.rounded_rectangle([64, 474, W - 64, 558], radius=16, fill=(24, 62, 68), outline=TEAL, width=2)
    draw.text((88, 500), headline[:64], fill=WHITE, font=f_label)

    # Top Strengths Bars
    draw.text((64, 592), "STANDOUT PER-80 NUMBERS (POSITION PERCENTILE)", fill=MUTED, font=f_small)
    strengths = dossier["strengths"][:5]
    y = 636
    for st_item in strengths:
        pct = float(st_item["pct"])
        col = _bar_rgb(pct)
        draw.text((64, y), f"{st_item['label']} ({st_item['value']:.2f}/80 · {st_item['rank']})", fill=WHITE, font=f_body)
        draw.rounded_rectangle([64, y + 36, W - 150, y + 66], radius=8, fill=(32, 46, 70))
        bar_w = max(24, int((W - 214) * pct / 100.0))
        draw.rounded_rectangle([64, y + 36, 64 + bar_w, y + 66], radius=8, fill=col)
        draw.text((W - 126, y + 34), f"{pct:.0f}th", fill=col, font=f_label)
        y += 92

    # Twin & Footer
    twins = dossier["similar_cross"] if not dossier["similar_cross"].empty else dossier["similar_same"]
    twin_line = (
        f"Closest {dossier['other_comp']} Twin: {twins.iloc[0]['Player']} ({twins.iloc[0]['Season']}) - {twins.iloc[0]['Match Strength']} ({twins.iloc[0]['Similarity %']}%)"
        if not twins.empty
        else "Super Rugby & NPC Analytics Platform"
    )
    draw.rounded_rectangle([64, 1140, W - 64, 1230], radius=16, fill=CARD, outline=BORDER, width=2)
    draw.text((88, 1170), twin_line[:68], fill=GOLD, font=f_body)
    draw.text((64, 1278), "Super Rugby & NPC Analytics Platform  |  Opta Era-Adjusted Metrics", fill=MUTED, font=f_small)
    return _to_png_bytes(img)


def render_then_vs_now_card(
    row_a: pd.Series, row_b: pd.Series, match_strength: str, sim_pct: float, shared_bars: list[tuple[str, float, float, float, float]]
) -> bytes:
    """Render a 1080x1350 'THEN vs NOW' mirrored comparison PNG card."""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_tag = _font(24, bold=True)
    f_name = _font(42, bold=True)
    f_sub = _font(22, bold=False)
    f_stat = _font(22, bold=True)
    f_small = _font(20, bold=False)

    draw.rectangle([0, 0, W, 14], fill=GOLD)
    draw.text((64, 48), f"THEN vs NOW  |  {match_strength.upper()} ({sim_pct:.1f}%)", fill=GOLD, font=f_tag)

    for x0, row, col in ((64, row_a, BLUE), (558, row_b, CORAL)):
        draw.rounded_rectangle([x0, 100, x0 + 458, 290], radius=18, fill=CARD, outline=col, width=3)
        draw.text((x0 + 22, 122), str(row["player_name"])[:20], fill=WHITE, font=f_name)
        draw.text((x0 + 22, 180), f"{int(row['year'])} {row['competition']} · {row['team_name']}", fill=col, font=f_sub)
        h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
        w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
        age_s = f"Age {row['age']:.0f}" if pd.notna(row.get("age")) else ""
        draw.text((x0 + 22, 222), f"{row['pos_group']} | {h_s}/{w_s} | {age_s}", fill=MUTED, font=f_small)
        draw.text((x0 + 22, 254), f"Impact {row.get('impact_rating', 50):.0f} ({int(row['minutes_played_total'])} mins)", fill=WHITE, font=f_small)

    draw.text((64, 330), "ERA-ADJUSTED POSITION PERCENTILES (PER 80)", fill=MUTED, font=f_small)
    y = 376
    mid = W // 2
    max_bar = 340
    for label, va, pa, vb, pb in shared_bars[:8]:
        draw.text((mid - len(label) * 6, y), label, fill=WHITE, font=f_stat)
        # Left bar (Player A)
        draw.rounded_rectangle([mid - max_bar - 20, y + 34, mid - 20, y + 64], radius=6, fill=(32, 46, 70))
        wa = max(12, int(max_bar * pa / 100.0))
        draw.rounded_rectangle([mid - 20 - wa, y + 34, mid - 20, y + 64], radius=6, fill=BLUE)
        draw.text((64, y + 36), f"{va:.2f} ({pa:.0f}%)", fill=BLUE, font=f_small)
        # Right bar (Player B)
        draw.rounded_rectangle([mid + 20, y + 34, mid + 20 + max_bar, y + 64], radius=6, fill=(32, 46, 70))
        wb = max(12, int(max_bar * pb / 100.0))
        draw.rounded_rectangle([mid + 20, y + 34, mid + 20 + wb, y + 64], radius=6, fill=CORAL)
        draw.text((W - 180, y + 36), f"{vb:.2f} ({pb:.0f}%)", fill=CORAL, font=f_small)
        y += 104

    draw.text((64, 1278), "Super Rugby & NPC Analytics Platform  |  Cross-Era Comparison", fill=MUTED, font=f_small)
    return _to_png_bytes(img)
