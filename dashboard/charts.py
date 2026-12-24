"""Gráficos do painel (Plotly).

As cores dos pneus são as da própria F1 (macio vermelho, médio amarelo, duro branco,
intermediário verde, chuva azul), então a cor sempre quer dizer o composto. O resto do
painel fica em cinza para não competir com elas.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from f1.analysis import COMPOUND_PT, COMPOUNDS

FONT = '"Formula1", "Titillium Web", "Segoe UI", system-ui, -apple-system, sans-serif'
BG = "#15151E"
INK = "#FFFFFF"
MUTED = "#949498"
GRID = "#38383F"
DARK_TEXT = "#15151E"
COMPOUND_COLOR = {
    "SOFT": "#E8483F", "MEDIUM": "#F2C230", "HARD": "#E9E9E6",
    "INTERMEDIATE": "#3FA85B", "WET": "#3E7BD8", "UNKNOWN": "#6B6F78",
}
CONFIG = {"displayModeBar": False}


def _base(fig: go.Figure, height: int, top: int = 8, bottom: int = 0) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=8, t=top, b=bottom),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13, color=MUTED),
        separators=",.",
        hoverlabel=dict(bgcolor="#1F1F27", bordercolor=GRID, font=dict(family=FONT, size=13, color=INK)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(color=INK, size=13)),
    )
    return fig


def _shade(fig: go.Figure, neutral: list[int], over: bool = False) -> None:
    """Faixa discreta nas voltas de safety car."""
    if not neutral:
        return
    runs, start = [], neutral[0]
    for prev, cur in zip(neutral, neutral[1:] + [None]):
        if cur is None or cur != prev + 1:
            runs.append((start, prev))
            start = cur
    for a, b in runs:
        if over:  # por cima das barras: escurece o trecho
            fig.add_vrect(x0=a - 0.5, x1=b + 0.5, fillcolor="#000000", opacity=0.28, line_width=0, layer="above")
        else:
            fig.add_vrect(x0=a - 0.5, x1=b + 0.5, fillcolor="#FFFFFF", opacity=0.06, line_width=0, layer="below")


def strategy_chart(stints: pd.DataFrame, order: list[str], total_laps: int, neutral: list[int],
                   colors: dict[str, str] | None = None) -> go.Figure:
    fig = go.Figure()
    present = [c for c in COMPOUNDS + ["UNKNOWN"] if c in set(stints["compound"])]
    for comp in present:
        d = stints[stints["compound"] == comp]
        fig.add_bar(
            y=d["driver"], x=d["laps"], base=d["start_lap"] - 1, orientation="h",
            name=COMPOUND_PT[comp],
            marker=dict(color=COMPOUND_COLOR[comp], line=dict(color=BG, width=2), cornerradius=6),
            text=[str(n) if n >= 6 else "" for n in d["laps"]],
            textposition="inside", insidetextanchor="middle", textangle=0,
            textfont=dict(color="#FFFFFF" if comp in ("SOFT", "WET", "UNKNOWN") else DARK_TEXT, size=12, family=FONT),
            customdata=d[["start_lap", "end_lap", "laps"]].to_numpy(),
            hovertemplate="%{y}: pneu " + COMPOUND_PT[comp]
            + ", voltas %{customdata[0]} a %{customdata[1]} (%{customdata[2]})<extra></extra>",
        )
    fig.update_layout(barmode="overlay", bargap=0.16)
    _shade(fig, neutral, over=True)
    fig.update_xaxes(range=[0, total_laps], showgrid=False, linecolor=GRID, ticks="outside",
                     tickcolor=GRID, tickfont=dict(color=MUTED), title=None)
    ticks = {"tickmode": "array", "tickvals": order,
             "ticktext": [_label(d, colors[d]) if colors else d for d in order]}
    fig.update_yaxes(autorange="reversed", categoryorder="array", categoryarray=order,
                     showgrid=False, ticks="", tickfont=dict(color=INK, size=13), **ticks)
    return _base(fig, height=30 * len(order) + 70, top=34, bottom=4)


def _label(code: str, color: str) -> str:
    return f"<span style='color:{color}'>&#9632;</span> {code}"


def slope_chart(results: pd.DataFrame, colors: dict[str, str], names: dict[str, str]) -> go.Figure:
    """Da largada à chegada: uma linha por piloto, na cor da equipe."""
    t = results.dropna(subset=["grid", "position"])
    t = t[t["grid"] > 0]
    fig = go.Figure()
    for r in t.itertuples():
        color = colors[r.driver]
        gained = int(r.grid - r.position)
        fig.add_trace(go.Scatter(
            x=["Largada", "Chegada"], y=[r.grid, r.position], mode="lines+markers+text",
            line=dict(color=color, width=3 if abs(gained) >= 3 else 1.6),
            marker=dict(size=9, color=color), opacity=1 if abs(gained) >= 3 else 0.55,
            text=[r.driver, r.driver], textposition=["middle left", "middle right"],
            textfont=dict(color=INK, size=12),
            hovertemplate=f"{names.get(r.driver, r.driver)}: largou em {int(r.grid)}º e terminou em "
                          f"{int(r.position)}º<extra></extra>",
            showlegend=False,
        ))
    top = int(max(t["grid"].max(), t["position"].max()))
    fig.update_xaxes(side="top", showgrid=False, ticks="", tickfont=dict(color=INK, size=15), fixedrange=True,
                     range=[-0.35, 1.35])
    fig.update_yaxes(autorange="reversed", range=[top + 0.5, 0.5], tickmode="array",
                     tickvals=list(range(1, top + 1)), showgrid=False, zeroline=False, ticks="",
                     tickfont=dict(color=MUTED, size=11), visible=False)
    return _base(fig, height=27 * top + 70, top=40, bottom=4)


def pace_gap_chart(pace: pd.DataFrame, colors: dict[str, str]) -> go.Figure:
    """Quanto cada piloto ficou mais lento que o mais rápido, no ritmo de corrida."""
    t = pace.sort_values("gap")
    fig = go.Figure(go.Bar(
        y=[_label(d, colors[d]) for d in t["driver"]], x=t["gap"], orientation="h",
        marker=dict(color=[colors[d] for d in t["driver"]], cornerradius=5),
        text=[("mais rápido" if g == 0 else f"+{g:.2f} s".replace(".", ",")) for g in t["gap"]],
        textposition="outside", textfont=dict(color=INK, size=12), cliponaxis=False,
        hovertemplate="%{customdata}: %{x:.3f} s mais lento que o mais rápido<extra></extra>",
        customdata=t["driver"],
    ))
    fig.update_layout(bargap=0.32)
    fig.update_xaxes(visible=False, range=[0, float(max(t["gap"].max(), 0.1)) * 1.25])
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(color=INK, size=13))
    return _base(fig, height=25 * len(t) + 30, top=4)


def position_chart(laps: pd.DataFrame, highlight: str, neutral: list[int], color: str = INK) -> go.Figure:
    fig = go.Figure()
    for driver, g in laps.groupby("driver"):
        if driver == highlight:
            continue
        fig.add_trace(go.Scatter(x=g["lap"], y=g["position"], mode="lines", name=driver,
                                 line=dict(color="#5A5A63", width=1), opacity=0.7,
                                 hovertemplate=driver + ", volta %{x}: %{y}º<extra></extra>", showlegend=False))
    g = laps[laps["driver"] == highlight]
    fig.add_trace(go.Scatter(x=g["lap"], y=g["position"], mode="lines", name=highlight,
                             line=dict(color=color, width=4),
                             hovertemplate=highlight + ", volta %{x}: %{y}º<extra></extra>", showlegend=False))
    stops = g[g["pit_in"]]
    fig.add_trace(go.Scatter(x=stops["lap"], y=stops["position"], mode="markers", name="parada nos boxes",
                             marker=dict(size=12, color=BG, line=dict(color=INK, width=2.5)),
                             hovertemplate="parada na volta %{x}<extra></extra>"))
    _shade(fig, neutral)
    top = int(laps["position"].max())
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="outside", tickcolor=GRID,
                     tickfont=dict(color=MUTED), title=None)
    fig.update_yaxes(range=[top + 0.5, 0.5], tickmode="array", tickvals=list(range(1, top + 1)), showgrid=True, gridcolor=GRID,
                     zeroline=False, ticks="", tickfont=dict(color=MUTED), title=None)
    return _base(fig, height=520, top=34)


def points_chart(progress: pd.DataFrame, highlight: str, colors: dict[str, str], top: int = 8) -> go.Figure:
    """Pontos acumulados rodada a rodada: o piloto em foco em destaque, os outros líderes em cinza."""
    fig = go.Figure()
    leaders = list(progress.iloc[-1].sort_values(ascending=False).head(top).index)
    for driver in leaders:
        if driver == highlight:
            continue
        fig.add_trace(go.Scatter(x=progress.index, y=progress[driver], mode="lines", name=driver,
                                 line=dict(color="#5A5A63", width=1.5), showlegend=False,
                                 hovertemplate=driver + ", rodada %{x}: %{y:.0f} pts<extra></extra>"))
    fig.add_trace(go.Scatter(x=progress.index, y=progress[highlight], mode="lines+markers", name=highlight,
                             line=dict(color=colors.get(highlight, INK), width=4), marker=dict(size=8),
                             showlegend=False,
                             hovertemplate=highlight + ", rodada %{x}: %{y:.0f} pts<extra></extra>"))
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickmode="linear", dtick=1, tickfont=dict(color=MUTED), title=None)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED), title=None)
    return _base(fig, height=380, top=10)


def compare_chart(progress: pd.DataFrame, a: str, b: str, colors: dict[str, str], names: dict[str, str]) -> go.Figure:
    """Pontos acumulados de dois pilotos."""
    fig = go.Figure()
    for code, color in ((a, colors.get(a, INK)), (b, colors.get(b, MUTED))):
        fig.add_trace(go.Scatter(x=progress.index, y=progress[code], mode="lines+markers", name=names.get(code, code),
                                 line=dict(color=color, width=4), marker=dict(size=8),
                                 hovertemplate=names.get(code, code) + ", rodada %{x}: %{y:.0f} pts<extra></extra>"))
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickmode="linear", dtick=1, tickfont=dict(color=MUTED), title=None)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED), title=None)
    return _base(fig, height=380, top=34)
