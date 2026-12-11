"""Status badge glyphs, legend and Spotlight pills.

One badge per player (highest tier wins) and no new colours: the elite tiers reuse
the Prodigy purple, Almanac ochre (gold) and obsidian, escalating by fill style.
Apex/Phenom list rows go obsidian + silver/gold; the Spotlight card stays bone and only its pill carries the tier.
"""

from __future__ import annotations

from ui.theme import CANVAS, FONT_MONO, INK, OBSIDIAN, OCHRE, POUNAMU

DIAMOND = "#1D5B86"
PRODIGY = "#5B2C6F"
FREAK_GLYPH = "★"
SILVER, SILVER_DIM = "#C9CDD3", "#8E939A"  # Apex row text
GOLD, GOLD_DIM = "#C9A54E", "#9E7728"  # Phenom row text (bright gold reads on obsidian)
DARK_RULE = "#34343A"

GLYPHS = {
    "Phenom": "✦", "Apex": "▲", "Sovereign": "⚜️", "Prodigy": "👑",
    "Rising Star": "⭐", "Diamond Prospect": "💎", "One To Watch": "",
}
_PILLS = {
    "Phenom": ("oc-phenom", "✦ PHENOM"),
    "Apex": ("oc-apex", "▲ APEX"),
    "Sovereign": ("oc-sovereign", "⚜️ SOVEREIGN"),
    "Prodigy": ("oc-prodigy", "👑 PRODIGY"),
    "Rising Star": ("oc-rising", "⭐"),
    "Diamond Prospect": ("oc-diamond", "💎 DIAMOND PROSPECT"),
    "One To Watch": ("oc-otw-green", "ONE TO WATCH"),
}

STATUS_LEGEND = (
    "✦ Phenom = Apex & U24 · ▲ Apex = Top 5 in the league · ⚜️ Sovereign = Top 5 Prodigies · "
    "👑 Prodigy = Top 25% + U24 Diamond · ⭐ Top 25% (<=24.5y) · "
    "💎 Diamond = U24, 3+ signals (>=250m, P80>=50, max 3) · Green = OTW · ★ Freak. Highest badge only."
)

_PILL = f"font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px"
STATUS_CSS = (
    f".oc-prodigy{{background:{PRODIGY};color:{CANVAS};{_PILL}}}"
    f".oc-rising{{background:{OCHRE};color:{CANVAS};{_PILL}}}"
    f".oc-diamond{{background:{DIAMOND};color:{CANVAS};{_PILL}}}"
    f".oc-otw-green{{background:{POUNAMU};color:{CANVAS};{_PILL}}}"
    f".oc-sovereign{{background:{PRODIGY};color:{CANVAS};box-shadow:inset 0 0 0 1px {OCHRE};{_PILL}}}"
    f".oc-apex{{background:{OBSIDIAN};color:{SILVER};box-shadow:inset 0 0 0 1px {SILVER};{_PILL}}}"
    f".oc-phenom{{background:{OBSIDIAN};color:{GOLD};box-shadow:inset 0 0 0 1px {GOLD};{_PILL}}}"
    f".oc-freak{{background:transparent;color:{INK};box-shadow:inset 0 0 0 1px {INK};{_PILL}}}"
)


def elite_list_css() -> str:
    """Top 10 / Prospect Pool rows: Apex = obsidian + silver, Phenom = obsidian + gold (selected row adds a metal ring)."""
    css = ""
    for slug, main in (("apex", SILVER), ("phenom", GOLD)):
        sel = f'[class*="st-key-otw-lists"] [class*="st-key-tier_{slug}_"] button'
        css += (
            f"{sel}{{background-color:{OBSIDIAN} !important;color:{main} !important;"
            f"border:1px solid {DARK_RULE} !important;border-left:4px solid {main} !important}}"
            f"{sel} *{{color:{main} !important}}"
            f'{sel}[kind="primary"]{{box-shadow:0 0 0 2px {main} !important}}'
        )
    return css


def tier_glyph(tier: str) -> str:
    return GLYPHS.get(tier, "")


def status_pill_html(tier: str) -> str:
    cls_label = _PILLS.get(tier)
    return f"<span class='{cls_label[0]}'>{cls_label[1]}</span>" if cls_label else ""


def freak_pill_html() -> str:
    return f"<span class='oc-freak'>{FREAK_GLYPH} STATISTICAL FREAK</span>"
