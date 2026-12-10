"""Streamlit table wrappers, formatting helpers, and shared CSS constants."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.theme import ALERT, CANVAS, NEUTRAL, OBSIDIAN, POUNAMU

TOOLTIP_CSS = (
    ".hv{position:relative;cursor:help}"
    ".hv .tip{display:none;position:absolute;z-index:50;bottom:100%;left:50%;transform:translateX(-50%);margin-bottom:4px;"
    f"background:{OBSIDIAN};color:{CANVAS};font-size:12px;font-weight:500;line-height:1.35;padding:5px 8px;border-radius:3px;"
    "white-space:nowrap;text-align:left;box-shadow:0 2px 6px rgba(0,0,0,.22);pointer-events:none}"
    ".hv:hover .tip{display:block}"
)


def stretch() -> dict[str, object]:
    major, minor = (int(x) for x in st.__version__.split(".")[:2])
    return {"width": "stretch"} if (major, minor) >= (1, 50) else {"use_container_width": True}


def show_table(frame: pd.DataFrame, config: dict | None = None, height: int | None = None) -> None:
    kwargs: dict[str, object] = dict(hide_index=True, column_config=config or {}, **stretch())
    if height:
        kwargs["height"] = height
    st.dataframe(frame, **kwargs)


def show_chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False}, **stretch())


def rank_col(label: str):
    return st.column_config.NumberColumn(label, format="#%d")


def pct_col(label: str):
    return st.column_config.NumberColumn(label, format="%.1f")


def bar_colour(pct: float) -> str:
    if pct >= 85:
        return POUNAMU
    if pct >= 65:
        return "#4A6B5D"
    if pct >= 35:
        return NEUTRAL
    return ALERT


def tip(text: str) -> str:
    return f"<span class='tip'>{text}</span>"


def ordinal(value: float) -> str:
    n = int(round(value))
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def season_label(row: pd.Series) -> str:
    return f"{int(row['year'])} {row['competition']}"


def clickable_table(frame: pd.DataFrame, config: dict, key: str, height: int) -> int | None:
    kwargs: dict[str, object] = dict(
        hide_index=True, column_config=config, height=height, key=key, on_select="rerun", **stretch()
    )
    try:
        event = st.dataframe(frame, selection_mode="single-cell", **kwargs)
    except Exception:
        event = st.dataframe(frame, selection_mode="single-row", **kwargs)
    chosen = event.selection
    cells = chosen.get("cells", []) if hasattr(chosen, "get") else []
    if cells:
        return int(cells[0][0])
    rows = chosen.get("rows", []) if hasattr(chosen, "get") else []
    return int(rows[0]) if rows else None
