"""Plotly radar and 3-circle Venn figure builders styled for Silver Fern Almanac."""

from __future__ import annotations

import plotly.graph_objects as go

from ui.theme import ALERT, FONT_MONO, FONT_SANS, HAIRLINE, INK, MUTED, POUNAMU, SLATE_BLUE

VENN_COLOURS = [POUNAMU, ALERT, SLATE_BLUE]
VENN_CIRCLES = [(-1.0, 0.6), (1.0, 0.6), (0.0, -1.1)]
VENN_RADIUS = 1.75
VENN_SPOTS = {
    (0,): (-1.75, 1.05),
    (1,): (1.75, 1.05),
    (2,): (0.0, -2.0),
    (0, 1): (0.0, 1.3),
    (0, 2): (-1.17, -0.52),
    (1, 2): (1.17, -0.52),
    (0, 1, 2): (0.0, 0.08),
}
VENN_SHOW = {1: 8, 2: 4, 3: 5}
VENN_SIZE = {1: 12, 2: 11.5, 3: 12}


def radar_figure(
    traces: list[tuple[str, list[float]]], labels: list[str], colours: list[str] | None = None
) -> go.Figure:
    palette = colours or [POUNAMU, ALERT]
    fig = go.Figure()
    for (name, values), colour in zip(traces, palette):
        fig.add_trace(
            go.Scatterpolar(
                r=values + values[:1],
                theta=labels + labels[:1],
                name=name,
                fill="toself",
                line=dict(color=colour, width=2),
                opacity=0.62,
                hovertemplate="%{theta}: %{r:.0f}<extra>" + name + "</extra>",
            )
        )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(
                range=[0, 100],
                tickvals=[25, 50, 75, 100],
                gridcolor=HAIRLINE,
                linecolor=HAIRLINE,
                tickfont=dict(family=FONT_MONO, size=10, color=MUTED),
            ),
            angularaxis=dict(
                gridcolor=HAIRLINE,
                linecolor=HAIRLINE,
                tickfont=dict(family=FONT_SANS, size=11, color=INK),
            ),
        ),
        margin=dict(l=70, r=70, t=30, b=30),
        height=470,
        legend=dict(orientation="h", yanchor="bottom", y=-0.16, x=0.5, xanchor="center", font=dict(color=INK)),
    )
    return fig


def venn_figure(labels: list[str], regions: dict[tuple[int, ...], list[str]]) -> go.Figure:
    fig = go.Figure()
    for (cx, cy), colour in zip(VENN_CIRCLES, VENN_COLOURS):
        fig.add_shape(
            type="circle",
            x0=cx - VENN_RADIUS,
            y0=cy - VENN_RADIUS,
            x1=cx + VENN_RADIUS,
            y1=cy + VENN_RADIUS,
            fillcolor=colour,
            opacity=0.20,
            line=dict(color=colour, width=2),
            layer="below",
        )
    for key, (x, y) in VENN_SPOTS.items():
        members = regions.get(key, [])
        cap = VENN_SHOW[len(key)]
        names = members[:cap]
        lines = [f"<b>{len(members)}</b>"] + names
        if len(members) > cap:
            lines.append(f"+{len(members) - cap} more")
        if not members:
            continue
        fig.add_annotation(
            x=x,
            y=y,
            text="<br>".join(lines),
            showarrow=False,
            align="center",
            borderpad=3,
            font=dict(size=VENN_SIZE[len(key)], color=INK, family=FONT_SANS),
            bgcolor="rgba(244,241,234,0.88)",
        )
    title_spots = [(-1.5, 2.55, "right"), (1.5, 2.55, "left"), (0.0, -3.08, "center")]
    for (x, y, anchor), label, colour in zip(title_spots, labels, VENN_COLOURS):
        fig.add_annotation(
            x=x, y=y, text=f"<b>{label}</b>", showarrow=False, xanchor=anchor, font=dict(size=14, color=colour, family=FONT_SANS)
        )
    fig.update_xaxes(visible=False, range=[-3.4, 3.4], fixedrange=True)
    fig.update_yaxes(visible=False, range=[-3.3, 2.8], scaleanchor="x", scaleratio=1, fixedrange=True)
    fig.update_layout(height=700, margin=dict(l=0, r=0, t=0, b=0), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig
