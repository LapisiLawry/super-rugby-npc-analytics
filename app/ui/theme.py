"""Silver Fern Almanac (Template D) design tokens, CSS, Plotly template, and HTML primitives."""

from __future__ import annotations

import html

import plotly.io as pio
import streamlit as st

CANVAS = "#F4F1EA"
OBSIDIAN = "#161618"
SURFACE = "#FAF8F3"
LINEN = "#EAE5DA"
INK = "#161618"
MUTED = "#6D6A62"
HAIRLINE = "#D6D1C4"
POUNAMU = "#1B4332"
ALERT = "#991B1B"
NEUTRAL = "#8E8E93"
SLATE_BLUE = "#2B4C6F"
OCHRE = "#9E7728"

FONT_DISPLAY = "'Instrument Serif', 'Iowan Old Style', 'Didot', Georgia, serif"
FONT_SANS = "'DM Sans', 'Avenir Next', -apple-system, BlinkMacSystemFont, sans-serif"
FONT_MONO = "'JetBrains Mono', 'SF Mono', Menlo, monospace"

CLUB_COLOURS: dict[str, str] = {
    "ACT Brumbies": "#002B5C",
    "Auckland": "#004B93",
    "Bay of Plenty": "#00529B",
    "Blues": "#0047AB",
    "Bulls": "#0057A8",
    "Canterbury": "#B81D24",
    "Cheetahs": "#C25900",
    "Chiefs": "#B8860B",
    "Counties Manukau": "#B5121B",
    "Crusaders": "#B81D24",
    "Fijian Drua": "#0066B2",
    "Hawke's Bay": "#161618",
    "Hawkes Bay": "#161618",
    "Highlanders": "#003B73",
    "Hurricanes": "#C69B00",
    "Jaguares": "#C25900",
    "Kings": "#B81D24",
    "Lions": "#B81D24",
    "Manawatū": "#006847",
    "Manawatu": "#006847",
    "Melbourne Rebels": "#1A2B5C",
    "Moana Pasifika": "#007A87",
    "NSW Waratahs": "#0072CE",
    "North Harbour": "#7A1C33",
    "Northland": "#007298",
    "Otago": "#003366",
    "Queensland Reds": "#7A1228",
    "Sharks": "#161618",
    "Southland": "#6E1D34",
    "Stormers": "#003366",
    "Sunwolves": "#B81D24",
    "Taranaki": "#B8860B",
    "Tasman": "#005A70",
    "Waikato": "#B8292F",
    "Wellington": "#B89000",
    "Western Force": "#0038A8",
}


def club_colour(team_name: str | None) -> str:
    """Return primary franchise/union hex colour for a club or multi-club string."""
    if not team_name:
        return POUNAMU
    primary = str(team_name).split(" / ")[0].strip()
    return CLUB_COLOURS.get(primary, POUNAMU)


def register_plotly_template() -> None:
    """Register and activate the transparent editorial Plotly theme."""
    template = dict(
        layout=dict(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family=FONT_SANS, color=INK, size=12),
            colorway=[POUNAMU, ALERT, SLATE_BLUE, OCHRE, NEUTRAL],
            xaxis=dict(
                showgrid=False,
                zeroline=False,
                linecolor=HAIRLINE,
                tickfont=dict(family=FONT_MONO, color=MUTED, size=11),
                title_font=dict(family=FONT_SANS, color=MUTED, size=12),
            ),
            yaxis=dict(
                showgrid=True,
                gridcolor=HAIRLINE,
                gridwidth=1,
                zeroline=False,
                linecolor=HAIRLINE,
                tickfont=dict(family=FONT_MONO, color=MUTED, size=11),
                title_font=dict(family=FONT_SANS, color=MUTED, size=12),
            ),
            hoverlabel=dict(
                bgcolor=OBSIDIAN,
                bordercolor=OBSIDIAN,
                font=dict(family=FONT_SANS, color=CANVAS, size=12),
            ),
        )
    )
    pio.templates["silver_fern_almanac"] = template
    pio.templates.default = "silver_fern_almanac"


ALMANAC_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {{
  --alm-canvas: {CANVAS};
  --alm-obsidian: {OBSIDIAN};
  --alm-surface: {SURFACE};
  --alm-linen: {LINEN};
  --alm-ink: {INK};
  --alm-muted: {MUTED};
  --alm-hairline: {HAIRLINE};
  --alm-pounamu: {POUNAMU};
  --alm-alert: {ALERT};
}}

html, body, [data-testid="stAppViewContainer"], .stApp {{
  background-color: {CANVAS};
  color: {INK};
  font-family: {FONT_SANS};
}}

[data-testid="stSidebar"], [data-testid="collapsedControl"],
#MainMenu, footer, [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stToolbarActions"] {{
  display: none !important;
}}

/* Style top navigation bar as Matte Obsidian Masthead without hiding st.navigation */
[data-testid="stHeader"] {{
  background-color: {OBSIDIAN} !important;
  color: {CANVAS} !important;
  border-bottom: 1px solid #2A2A2E;
}}
[data-testid="stHeader"] a, [data-testid="stHeader"] button,
[data-testid="stHeader"] span, [data-testid="stHeader"] p {{
  color: {CANVAS} !important;
  font-family: {FONT_SANS} !important;
  font-size: 13px !important;
  letter-spacing: 0.02em;
}}

.block-container,
[data-testid="stMainBlockContainer"] {{
  padding-top: 4.75rem !important;
  padding-bottom: 2.5rem !important;
  max-width: 1320px;
}}

h1, h2, h3 {{
  font-family: {FONT_DISPLAY} !important;
  font-weight: 400 !important;
  color: {INK} !important;
  letter-spacing: -0.01em;
}}
h4, h5 {{
  font-family: {FONT_SANS} !important;
  font-weight: 600 !important;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  font-size: 12px !important;
  color: {MUTED} !important;
  border-bottom: 1px solid {HAIRLINE};
  padding-bottom: 4px;
  margin-top: 0.9rem !important;
}}

[data-testid="stMetric"] {{
  background: transparent;
  border-top: 1px solid {HAIRLINE};
  border-bottom: 1px solid {HAIRLINE};
  padding: 10px 4px;
}}
[data-testid="stMetricLabel"] p {{
  font-size: 11px !important;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: {MUTED} !important;
}}
[data-testid="stMetricValue"] {{
  font-family: {FONT_MONO} !important;
  font-variant-numeric: tabular-nums;
  font-weight: 600 !important;
  color: {INK} !important;
}}

[data-testid="stExpander"] details {{
  border: 0 !important;
  border-top: 1px solid {HAIRLINE} !important;
  border-bottom: 1px solid {HAIRLINE} !important;
  border-radius: 0 !important;
  background: transparent !important;
}}

.alm-masthead {{
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  padding: 4px 0 12px;
  border-bottom: 2px solid {INK};
  margin-bottom: 10px;
}}
.alm-brand {{
  font-family: {FONT_DISPLAY};
  font-size: 32px;
  line-height: 1.05;
  color: {INK};
}}
.alm-sub {{
  font-size: 11px;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  color: {MUTED};
  margin-top: 2px;
}}
.alm-meta {{
  font-family: {FONT_MONO};
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  color: {MUTED};
  text-align: right;
  white-space: nowrap;
}}
.alm-callout {{
  background: {SURFACE};
  border-top: 1px solid {HAIRLINE};
  border-bottom: 1px solid {HAIRLINE};
  padding: 10px 14px;
  margin: 8px 0 12px;
  font-size: 13px;
  line-height: 1.45;
}}
.alm-callout-kicker {{
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-bottom: 2px;
}}
</style>
"""


def inject_almanac_css() -> None:
    """Inject Google Fonts and Silver Fern Almanac stylesheet cleanly via st.html."""
    st.html(ALMANAC_CSS)


def almanac_masthead_html(season_span: str, player_count: int, row_count: int, mode_label: str) -> str:
    """Return the editorial print-almanac masthead HTML."""
    safe_mode = html.escape(mode_label)
    safe_span = html.escape(season_span)
    return (
        "<div class='alm-masthead'>"
        "<div>"
        "<div class='alm-brand'>The Silver Fern Almanac</div>"
        f"<div class='alm-sub'>Super Rugby &amp; NPC · Opta Era-Adjusted Archive · {safe_mode}</div>"
        "</div>"
        f"<div class='alm-meta'>{row_count:,} SEASONS · {player_count:,} PLAYERS · {safe_span}</div>"
        "</div>"
    )


def almanac_callout_html(kicker: str, body_html: str, tone: str = "neutral") -> str:
    """Clean hairline left-accent editorial callout replacing boxed Streamlit alerts."""
    accent = POUNAMU if tone == "elite" else ALERT if tone == "alert" else INK
    return (
        f"<div class='alm-callout' style='border-left:3px solid {accent}'>"
        f"<div class='alm-callout-kicker' style='color:{accent}'>{html.escape(kicker)}</div>"
        f"<div>{body_html}</div>"
        "</div>"
    )
