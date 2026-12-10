"""Silver Fern Almanac visual tokens, bundled OFL fonts, word-wrapping, and shared card primitives."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"
FONT_FILES = {
    "serif": "InstrumentSerif-Regular.ttf",
    "sans": "DMSans-Regular.ttf",
    "sans_bold": "DMSans-Bold.ttf",
    "mono": "JetBrainsMono-Bold.ttf",
}

CANVAS, OBSIDIAN, SURFACE, LINEN = (244, 241, 234), (22, 22, 24), (250, 248, 243), (234, 229, 218)
INK, MUTED, HAIRLINE = (22, 22, 24), (109, 106, 98), (214, 209, 196)
POUNAMU, SAGE, ALERT, SLATE_BLUE, OCHRE = (27, 67, 50), (74, 107, 93), (153, 27, 27), (43, 76, 111), (158, 119, 40)

CLUB_COLOURS: dict[str, str] = {
    "ACT Brumbies": "#002B5C", "Auckland": "#004B93", "Bay of Plenty": "#00529B", "Blues": "#0047AB",
    "Bulls": "#0057A8", "Canterbury": "#B81D24", "Cheetahs": "#C25900", "Chiefs": "#B8860B",
    "Counties Manukau": "#B5121B", "Crusaders": "#B81D24", "Fijian Drua": "#0066B2", "Hawke's Bay": "#161618",
    "Hawkes Bay": "#161618", "Highlanders": "#003B73", "Hurricanes": "#C69B00", "Jaguares": "#C25900",
    "Kings": "#B81D24", "Lions": "#B81D24", "Manawatū": "#006847", "Manawatu": "#006847",
    "Melbourne Rebels": "#1A2B5C", "Moana Pasifika": "#007A87", "NSW Waratahs": "#0072CE",
    "North Harbour": "#7A1C33", "Northland": "#007298", "Otago": "#003366", "Queensland Reds": "#7A1228",
    "Sharks": "#161618", "Southland": "#6E1D34", "Stormers": "#003366", "Sunwolves": "#B81D24",
    "Taranaki": "#B8860B", "Tasman": "#005A70", "Waikato": "#B8292F", "Wellington": "#B89000", "Western Force": "#0038A8",
}
ASPECT_DIMS = {"portrait": (1080, 1350), "story": (1080, 1920)}


def club_rgb(team_name: str | None) -> tuple[int, int, int]:
    """Resolve primary club colour from team_name (without Streamlit imports)."""
    primary = str(team_name or "").split(" / ")[0].strip()
    h = CLUB_COLOURS.get(primary, "#1B4332").lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def canvas_size(aspect: str = "portrait") -> tuple[int, int]:
    key = (aspect or "portrait").strip().lower()
    if key not in ASPECT_DIMS:
        raise ValueError(f"Unsupported aspect '{aspect}'; expected 'portrait' or 'story'.")
    return ASPECT_DIMS[key]


@lru_cache(maxsize=64)
def load_font(role: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = FONT_DIR / FONT_FILES.get(role, "DMSans-Regular.ttf")
    return ImageFont.truetype(str(path), size=size) if path.exists() else ImageFont.load_default(size=size)


def to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=4)
    return buf.getvalue()


def _split_token(draw: ImageDraw.ImageDraw, token: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    if draw.textlength(token, font=font) <= max_w:
        return [token]
    parts = [p + ("-" if i < token.count("-") else "") for i, p in enumerate(token.split("-"))] if "-" in token else list(token)
    out, cur = [], ""
    for piece in parts:
        if cur and draw.textlength(cur + piece, font=font) > max_w:
            out.append(cur)
            cur = piece
        else:
            cur += piece
    out = out + ([cur] if cur else [])
    if any(draw.textlength(c, font=font) > max_w for c in out) and "-" in token:
        return _split_token(draw, token.replace("-", ""), font, max_w)
    return out


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    """Word-wrap text strictly using measured draw.textlength widths."""
    words = str(text or "").split()
    if not words:
        return [""]
    lines, cur = [], ""
    for word in words:
        for piece in _split_token(draw, word, font, max_w):
            cand = f"{cur} {piece}".strip() if cur else piece
            if cur and draw.textlength(cand, font=font) > max_w:
                lines.append(cur)
                cur = piece
            else:
                cur = cand
    return lines + ([cur] if cur else [])


def fit_wrapped(
    draw: ImageDraw.ImageDraw, text: str, max_w: int, role: str, start_size: int, min_size: int = 16, max_lines: int = 2
) -> tuple[ImageFont.ImageFont, list[str], int]:
    """Find largest font size where wrapped lines fit within max_lines without mid-word breaks."""
    clean = str(text or "").strip()
    for sz in range(start_size, min_size - 1, -2):
        font = load_font(role, sz)
        if sz > min_size and any(draw.textlength(w, font=font) > max_w for w in clean.split()):
            continue
        lines = wrap_text(draw, clean, font, max_w)
        if len(lines) <= max_lines:
            return font, lines, int(sz * 1.18)
    font = load_font(role, min_size)
    return font, wrap_text(draw, clean, font, max_w)[:max_lines], int(min_size * 1.18)


def draw_wrapped(
    draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, max_w: int, role: str, start_size: int,
    fill: tuple[int, int, int], min_size: int = 16, max_lines: int = 2,
) -> int:
    """Draw measured word-wrapped text and return bottom y coordinate."""
    font, lines, line_h = fit_wrapped(draw, text, max_w, role, start_size, min_size, max_lines)
    x, y = xy
    for line in lines:
        draw.text((x, y), line, fill=fill, font=font)
        y += line_h
    return y


def ovr_tier_rgb(ovr: float) -> tuple[str, tuple[int, int, int]]:
    for floor, label, col in ((90, "Elite", POUNAMU), (85, "Excellent", SLATE_BLUE), (79, "Standout", SAGE), (71, "Solid", OBSIDIAN)):
        if ovr >= floor:
            return label, col
    return "Developing", ALERT


def bar_rgb(pct: float) -> tuple[int, int, int]:
    return POUNAMU if pct >= 85 else SLATE_BLUE if pct >= 65 else OCHRE if pct >= 40 else ALERT


def extract_ovr_metrics(row: pd.Series, dossier: dict | None = None) -> dict:
    """Extract Sports OVR, All-Time %ile, Per-80 Impact, and sample string with fallbacks."""
    drivers = (dossier or {}).get("drivers", {})
    imp = float(drivers.get("impact_rating", row.get("impact_rating", 50.0)) or 50.0)
    ovr = float(row["sports_ovr"]) if pd.notna(row.get("sports_ovr")) else float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0))
    tier_lbl, tier_col = ovr_tier_rgb(ovr)
    at_pct = row.get("all_time_pos_pct")
    if pd.isna(at_pct):
        at_pct = drivers.get("rating_pct", row.get("rating_pct", 50.0))
    p80 = drivers.get("rating_per80", row.get("rating_per80", 50.0))
    gms, mins = int(row.get("total_games", 0) or 0), int(row.get("minutes_played_total", 0) or 0)
    return {
        "ovr": ovr, "tier": tier_lbl, "tier_rgb": tier_col, "impact": imp,
        "all_time_pct": float(50.0 if pd.isna(at_pct) else at_pct),
        "per80": float(50.0 if pd.isna(p80) else p80), "games": gms, "minutes": mins,
        "sample": f"{gms} gms · {mins} mins",
    }


def strongest_hook(row: pd.Series, dossier: dict, honours: pd.DataFrame, records: list[str], combos: pd.DataFrame | None = None) -> str:
    """Pick strongest verified hook: first-since record -> #1 honour -> combo -> standout stat."""
    if records:
        return str(records[0])
    if honours is not None and not honours.empty:
        top = honours.iloc[0]
        return f"{top['Rank']} in {top['Stat']} ({top['Scope']}) · {top['Per 80']}/80"
    if combos is not None and not combos.empty:
        c = combos.iloc[0]
        return f"{c['Club']} ({c['Role Rarity']}): {c['Metric A']} & {c['Metric B']}"
    if dossier.get("strengths"):
        s = dossier["strengths"][0]
        return f"{s['rank']} in {s['label']} ({s['value']:.2f}/80 · {s['pct']:.0f}th %ile)"
    return f"{int(row.get('carries', 0) or 0)} carries · {int(row.get('metres', 0) or 0)}m · {int(row.get('tackles', 0) or 0)} tackles"


def new_almanac_canvas(aspect: str, kicker: str, club: tuple[int, int, int]) -> tuple[Image.Image, ImageDraw.ImageDraw, int, int]:
    """Create canvas with matte obsidian header bar, club rule, and bottom almanac footer."""
    w, h = canvas_size(aspect)
    img = Image.new("RGB", (w, h), CANVAS)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, w, 62], fill=OBSIDIAN)
    draw.rectangle([0, 62, w, 68], fill=club)
    f_brand = load_font("mono", 17)
    draw.text((60, 21), "THE SILVER FERN ALMANAC", fill=CANVAS, font=f_brand)
    left_end = 84 + int(draw.textlength("THE SILVER FERN ALMANAC", font=f_brand))
    k_font, k_lines, _ = fit_wrapped(draw, kicker.upper(), w - 60 - left_end, "mono", 17, 13, 1)
    draw.text((w - 60 - draw.textlength(k_lines[0], font=k_font), 21), k_lines[0], fill=HAIRLINE, font=k_font)
    fy = h - 56
    draw.line([(60, fy), (w - 60, fy)], fill=HAIRLINE, width=1)
    f_foot = load_font("mono", 15)
    draw.text((60, fy + 18), "Super Rugby & NPC Analytics · Opta Era-Adjusted Archive", fill=MUTED, font=f_foot)
    draw.text((w - 60 - draw.textlength(f"{w}x{h}", font=f_foot), fy + 18), f"{w}x{h}", fill=MUTED, font=f_foot)
    return img, draw, w, h


def draw_hook_box(
    draw: ImageDraw.ImageDraw, y: int, w: int, kicker: str, text: str, accent: tuple[int, int, int],
    role: str = "sans_bold", start_sz: int = 25, max_lines: int = 3,
) -> int:
    font, lines, line_h = fit_wrapped(draw, text, w - 164, role, start_sz, 18, max_lines)
    box_h = 46 + len(lines) * line_h
    draw.rounded_rectangle([60, y, w - 60, y + box_h], radius=6, fill=SURFACE, outline=HAIRLINE, width=1)
    draw.rectangle([60, y, 66, y + box_h], fill=accent)
    draw.text((84, y + 14), kicker.upper(), fill=accent, font=load_font("mono", 14))
    ty = y + 36
    for line in lines:
        draw.text((84, ty), line, fill=INK, font=font)
        ty += line_h
    return y + box_h + 18


def draw_player_banner(draw: ImageDraw.ImageDraw, w: int, row: pd.Series, dossier: dict, y0: int = 88) -> int:
    """Draw player masthead block with measured wrapping and Freak/Type pills."""
    club, cw = club_rgb(row.get("team_name")), w - 120
    comp_line = f"{int(row['year'])} {str(row['competition']).upper()} · {str(row['team_name']).upper()} · {str(row['pos_group']).upper()}"
    y = draw_wrapped(draw, (60, y0), comp_line, cw, "sans_bold", 20, club, 15, 2) + 4
    y = draw_wrapped(draw, (60, y), str(row["player_name"]), cw, "serif", 72, INK, 42, 2) + 8
    freak = str(dossier.get("freak_tag") or row.get("freak_tag") or "").strip()
    ptype = str(dossier.get("player_type_tag") or "").strip()
    px, f_pill = 60, load_font("mono", 15)
    for label, is_freak in ((freak, True), (ptype, False)):
        if not label:
            continue
        txt = label.upper()
        pw = int(draw.textlength(txt, font=f_pill)) + 22
        if px + pw > w - 60:
            px, y = 60, y + 34
        bg, fg, bd = (POUNAMU, CANVAS, POUNAMU) if is_freak else (SURFACE, club, club)
        draw.rounded_rectangle([px, y, px + pw, y + 28], radius=4, fill=bg, outline=bd, width=2)
        draw.text((px + 11, y + 5), txt, fill=fg, font=f_pill)
        px += pw + 10
    if freak or ptype:
        y += 38
    h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
    w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
    age_s = f"Age {row['age']:.0f}" if pd.notna(row.get("age")) else "Age -"
    meta = f"{h_s} / {w_s} · {age_s} · {int(row.get('total_games', 0) or 0)} gms · {int(row.get('minutes_played_total', 0) or 0)} mins"
    if str(dossier.get("plays_like") or "").strip():
        meta = f"{dossier['plays_like']} · {meta}"
    y = draw_wrapped(draw, (60, y), meta, cw, "mono", 17, MUTED, 14, 2) + 10
    draw.line([(60, y), (w - 60, y)], fill=HAIRLINE, width=1)
    return y + 16


def draw_kpi_strip(draw: ImageDraw.ImageDraw, y: int, w: int, kpis: list[tuple[str, str, str, tuple[int, int, int]]]) -> int:
    """Draw 3 editorial KPI boxes on warm surface with hairline borders."""
    gap, box_h = 18, 152
    box_w = (w - 120 - 2 * gap) // 3
    f_lbl, f_val = load_font("mono", 15), load_font("mono", 56)
    for idx, (lbl, val, sub, accent) in enumerate(kpis[:3]):
        x0 = 60 + idx * (box_w + gap)
        draw.rounded_rectangle([x0, y, x0 + box_w, y + box_h], radius=6, fill=SURFACE, outline=HAIRLINE, width=1)
        draw.rectangle([x0, y, x0 + box_w, y + 4], fill=accent)
        draw.text((x0 + 18, y + 16), lbl, fill=MUTED, font=f_lbl)
        draw.text((x0 + 18, y + 42), val, fill=accent, font=f_val)
        draw_wrapped(draw, (x0 + 18, y + 114), sub, box_w - 36, "sans", 17, MUTED, 13, 1)
    return y + box_h + 18
