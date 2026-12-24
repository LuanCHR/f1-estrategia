"""Painel de estratégia de corrida.   streamlit run dashboard/app.py"""

from __future__ import annotations

import html
import sys
from collections import Counter
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # acha o pacote `f1`

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import charts  # noqa: E402
from theme import team_color  # noqa: E402
from f1 import analysis, db  # noqa: E402
from f1 import season as seasons  # noqa: E402
import visuals  # noqa: E402

HERE = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("F1_DB") or HERE.parent / "data" / "f1.db")

st.set_page_config(page_title="f1 | estratégia de corrida", page_icon=":material/sports_score:", layout="wide")
st.html(f"<style>{(HERE / 'style.css').read_text(encoding='utf-8')}</style>")


@st.cache_data(show_spinner=False)
def collected_races(path: str) -> pd.DataFrame:
    if not Path(path).exists():
        return pd.DataFrame()
    con = db.connect(path)
    try:
        return db.list_races(con)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def collected(path: str, race_id: str):
    con = db.connect(path)
    try:
        return db.load_race(con, race_id)
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def collected_season(path: str, year: int) -> pd.DataFrame:
    con = db.connect(path)
    try:
        return db.load_season(con, year)
    finally:
        con.close()


def esc(value: object) -> str:
    return html.escape(str(value))


def b(value: object) -> str:
    return f"<b>{esc(value)}</b>"


def num(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def render_season(df: pd.DataFrame, note: str, source: str) -> None:
    st.markdown(
        '<div class="topbar"><span class="slashes"><i></i><i></i><i></i></span>'
        '<span class="name">estratégia de corrida</span>'
        f'<span class="chip">Dados coletados</span></div>',
        unsafe_allow_html=True,
    )
    if df.empty:
        st.markdown('<p class="reading">Nenhuma corrida coletada para esta temporada.</p>', unsafe_allow_html=True)
        return
    table = seasons.standings(df)
    colors = {r.driver: team_color(r.team) for r in table.itertuples()}
    rounds = int(df["round"].nunique())
    by_code = table.set_index("driver")
    pick = st.selectbox("Piloto", list(table["driver"]), format_func=lambda c: f"{by_code.loc[c, 'name']} ({c})")
    row = by_code.loc[pick]
    color = colors[pick]
    label = (f"Líder do campeonato após {plural(rounds, 'corrida', 'corridas')}" if int(row["rank"]) == 1
             else f"{int(row['rank'])}º no campeonato após {plural(rounds, 'corrida', 'corridas')}")
    st.markdown(
        f'<div class="champ" style="--team:{color}">{visuals.portrait(pick, row["team"] or "", color, "big")}'
        f'<div><span class="label">{label}</span>'
        f'<h1 class="race">{esc(row["name"])}</h1>'
        f'<p class="sub">{visuals.driver_flag(pick)}{esc(row["team"] or "")}'
        f'</p></div></div>',
        unsafe_allow_html=True,
    )
    pcolor = colors[pick]
    stats = [("Posição", f"{int(row['rank'])}º"), ("Pontos", num(row["points"])), ("Vitórias", int(row["wins"])),
             ("Pódios", int(row["podiums"])), ("Melhor resultado", f"{int(row['best'])}º"),
             ("Abandonos", int(row["dnfs"])), ("Chegada média", num(row["avg_finish"], 1)),
             ("Posições ganhas por corrida", ("+" if row["avg_gain"] > 0 else "") + num(row["avg_gain"], 1)
              if pd.notna(row["avg_gain"]) else "-")]
    st.markdown('<div class="stats">' + "".join(
        f'<div class="stat" style="--team:{pcolor}"><span>{esc(k)}</span><b>{esc(v)}</b></div>' for k, v in stats
    ) + "</div>", unsafe_allow_html=True)

    st.markdown('<h2 class="part">Pontos ao longo da temporada</h2>', unsafe_allow_html=True)
    st.plotly_chart(charts.points_chart(seasons.progression(df), pick, colors), width="stretch",
                    config=charts.CONFIG)

    st.markdown('<h2 class="part">Comparar dois pilotos</h2>', unsafe_allow_html=True)
    names_by_code = dict(zip(table["driver"], table["name"]))
    others = [c for c in table["driver"] if c != pick]
    rival = st.selectbox("Comparar com", others, index=0, format_func=lambda c: names_by_code[c])
    cmp = seasons.compare(table, pick, rival)
    head = (f"<tr><th>Métrica</th><th class='r'>{esc(names_by_code[pick])}</th>"
            f"<th class='r'>{esc(names_by_code[rival])}</th></tr>")
    body = ""
    for r in cmp.itertuples():
        fmt = (lambda v: "-" if pd.isna(v) else (f"{int(v)}" if float(v).is_integer() else num(v, 1)))
        ca = ' class="r better" style="--team:' + colors[pick] + '"' if r.better == pick else ' class="r"'
        cb = ' class="r better" style="--team:' + colors[rival] + '"' if r.better == rival else ' class="r"'
        body += f"<tr><td>{esc(r.metric)}</td><td{ca}>{fmt(r.a)}</td><td{cb}>{fmt(r.b)}</td></tr>"
    st.markdown(f'<div class="table-wrap"><table class="results"><thead>{head}</thead><tbody>{body}</tbody>'
                "</table></div>", unsafe_allow_html=True)
    st.plotly_chart(charts.compare_chart(seasons.progression(df), pick, rival, colors, names_by_code),
                    width="stretch", config=charts.CONFIG)
    st.markdown('<p class="reading">A linha sublinhada em cada métrica marca quem está melhor. Em chegada '
                "média e abandonos, menos é melhor.</p>", unsafe_allow_html=True)

    st.markdown('<h2 class="part">Corrida a corrida</h2>', unsafe_allow_html=True)
    head = ("<tr><th>Rodada</th><th>Grande Prêmio</th><th class='r'>Largada</th><th class='r'>Chegada</th>"
            "<th>Situação</th><th class='r'>Pontos</th><th class='r'>Acumulado</th></tr>")
    body = ""
    for r in seasons.driver_races(df, pick).itertuples():
        grid = "-" if pd.isna(r.grid) or r.grid <= 0 else int(r.grid)
        pos = "-" if pd.isna(r.position) else int(r.position)
        body += (f"<tr><td>{int(r.round)}</td><td><span class='who'>{visuals.flag(r.country_code)}{visuals.circuit(r.circuit, r.race_name, "track-mini")}"
                 f"{esc(r.race_name)}</span></td><td class='r'>{grid}</td><td class='r'>{pos}</td>"
                 f"<td>{esc('Terminou' if seasons.finished(r.status) else 'Abandonou')}</td>"
                 f"<td class='r'>{num(r.total_points)}</td><td class='r'>{num(r.cumulative)}</td></tr>")
    st.markdown(f'<div class="table-wrap"><table class="results"><thead>{head}</thead><tbody>{body}</tbody>'
                "</table></div>", unsafe_allow_html=True)

    st.markdown('<h2 class="part">Classificação de pilotos</h2>', unsafe_allow_html=True)
    head = ("<tr><th>Pos.</th><th>Piloto</th><th>Equipe</th><th class='r'>Vitórias</th><th class='r'>Pódios</th>"
            "<th class='r'>Pts.</th></tr>")
    body = ""
    for r in table.itertuples():
        c = colors[r.driver]
        cls = ' class="pick"' if r.driver == pick else ""
        body += (f"<tr{cls}><td>{r.rank}</td><td><span class='who'><span class='dot' style='--team:{c}'></span>"
                 f"{visuals.driver_flag(r.driver)}{esc(r.name)}</span></td><td><span class='who'>{visuals.team_badge(r.team or '', c, 'small')}"
                 f"{esc(r.team or '')}</span></td><td class='r'>{r.wins}</td><td class='r'>{r.podiums}</td>"
                 f"<td class='r'>{num(r.points)}</td></tr>")
    st.markdown(f'<div class="table-wrap"><table class="results"><thead>{head}</thead><tbody>{body}</tbody>'
                "</table></div>", unsafe_allow_html=True)
    teams = seasons.team_points(df)
    lead = teams.iloc[0]
    st.markdown(f'<p class="reading">Entre as equipes, {b(lead["team"])} soma {b(num(lead["points"]))} pontos. '
                f'{esc(note)}</p>', unsafe_allow_html=True)
    st.markdown('<p class="foot">Projeto independente, sem ligação com a Formula One group; F1 é marca de '
                "seus titulares.</p>", unsafe_allow_html=True)


def render_teams(df: pd.DataFrame, note: str, source: str) -> None:
    st.markdown(
        '<div class="topbar"><span class="slashes"><i></i><i></i><i></i></span>'
        '<span class="name">estratégia de corrida</span>'
        f'<span class="chip">Dados coletados</span></div>',
        unsafe_allow_html=True,
    )
    if df.empty:
        st.markdown('<p class="reading">Nenhuma corrida coletada para esta temporada.</p>', unsafe_allow_html=True)
        return
    table = seasons.constructors(df)
    colors = {t: team_color(t) for t in table["team"]}
    rounds = int(df["round"].nunique())
    pick = st.selectbox("Equipe", list(table["team"]))
    lead = table.set_index("team").loc[pick]
    label = (f"Líder dos construtores após {plural(rounds, 'corrida', 'corridas')}" if int(lead["rank"]) == 1
             else f"{int(lead['rank'])}º entre os construtores após {plural(rounds, 'corrida', 'corridas')}")
    st.markdown(
        f'<div class="champ" style="--team:{colors[pick]}">'
        f'{visuals.team_badge(pick, colors[pick], "huge")}'
        f'<div><span class="label">{label}</span>'
        f'<h1 class="race">{esc(pick)}</h1>'
        f'<p class="sub">{num(lead["points"])} pontos, {plural(int(lead["wins"]), "vitória", "vitórias")}</p></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<h2 class="part">Pontos ao longo da temporada</h2>', unsafe_allow_html=True)
    st.plotly_chart(charts.points_chart(seasons.team_progression(df), pick, colors, top=10), width="stretch",
                    config=charts.CONFIG)
    st.markdown('<h2 class="part">Classificação de construtores</h2>', unsafe_allow_html=True)
    head = ("<tr><th>Pos.</th><th>Equipe</th><th>Pilotos</th><th class='r'>Vitórias</th><th class='r'>Pódios</th>"
            "<th class='r'>Pts.</th></tr>")
    body = ""
    for r in table.itertuples():
        c = colors[r.team]
        cls = ' class="pick"' if r.team == pick else ""
        body += (f"<tr{cls}><td>{r.rank}</td><td><span class='who'>{visuals.team_badge(r.team, c, 'small')}"
                 f"{esc(r.team)}</span></td><td>{esc(r.drivers)}</td><td class='r'>{r.wins}</td>"
                 f"<td class='r'>{r.podiums}</td><td class='r'>{num(r.points)}</td></tr>")
    st.markdown(f'<div class="table-wrap"><table class="results"><thead>{head}</thead><tbody>{body}</tbody>'
                "</table></div>", unsafe_allow_html=True)
    st.markdown(f'<p class="reading">{esc(note)}</p>', unsafe_allow_html=True)
    st.markdown('<p class="foot">Projeto independente, sem ligação com a Formula One group; F1 é marca de '
                "seus titulares.</p>", unsafe_allow_html=True)


# --- escolha da corrida ------------------------------------------------------- #
races = collected_races(str(DB_PATH))
if races.empty:
    st.markdown(
        '<div class="topbar"><span class="slashes"><i></i><i></i><i></i></span>'
        '<span class="name">estratégia de corrida</span></div>'
        '<p class="reading">Ainda não há corridas no banco. Colete uma temporada e abra o painel de novo:</p>',
        unsafe_allow_html=True,
    )
    st.code("python -m f1.collect --season 2026 --rounds all\nstreamlit run dashboard/app.py", language="bash")
    st.stop()
source = "Dados coletados"

view = st.segmented_control("Tela", ["Corrida", "Temporada", "Equipes"], default="Corrida",
                            label_visibility="collapsed") or "Corrida"

if view in ("Temporada", "Equipes"):
    years = sorted(races["season"].unique(), reverse=True)
    year = int(st.selectbox("Temporada", years, label_visibility="collapsed")) if len(years) > 1 else int(years[0])
    season_df = collected_season(str(DB_PATH), year)
    season_note = (f"Pontos somados a partir das {season_df['race_id'].nunique()} corridas coletadas "
                   "(mais as sprints, se coletadas com --meta). Se faltar alguma corrida no banco, "
                   "o total fica abaixo do oficial.")
    (render_season if view == "Temporada" else render_teams)(season_df, season_note, source)
    st.stop()

labels = {r.race_id: f"{r.season}, rodada {r.round}: {r.name}" for r in races.itertuples()}
race_id = st.selectbox("Corrida", list(labels), format_func=labels.get, label_visibility="collapsed",
                       index=len(labels) - 1)
race, results, laps = collected(str(DB_PATH), race_id)
note = "Dados coletados com a OpenF1 ou a FastF1."

names = dict(zip(results["driver"], results["name"].fillna(results["driver"])))
who = lambda code: names.get(code, code)  # noqa: E731
total_laps = int(laps["lap"].max())
info = analysis.summary(results, laps)
stints = analysis.stints(laps)
neutral = analysis.neutralized_laps(laps)
order = list(results.sort_values("position")["driver"])
order = [d for d in order if d in set(laps["driver"])]

colors = {r.driver: team_color(r.team) for r in results.itertuples()}
for code in order:
    colors.setdefault(code, "#949498")
ordinal = lambda n: f"{int(n)}º"  # noqa: E731

# --- abertura ------------------------------------------------------------------ #
chip = "Dados coletados"
st.markdown(
    '<div class="topbar"><span class="slashes"><i></i><i></i><i></i></span>'
    f'<span class="name">estratégia de corrida</span><span class="chip">{esc(chip)}</span></div>',
    unsafe_allow_html=True,
)
st.markdown(visuals.race_header(race["name"], race.get("circuit") or "", total_laps,
                                race.get("country_code"), race.get("country")), unsafe_allow_html=True)

# --- pódio e resultado completo ------------------------------------------------------ #
podium = results.dropna(subset=["position"]).sort_values("position").head(3)
st.markdown(visuals.podium(podium, colors), unsafe_allow_html=True)
st.markdown('<h2 class="part">Resultado</h2>', unsafe_allow_html=True)
st.markdown(visuals.results_table(results, colors, info.get('fastest')), unsafe_allow_html=True)
st.markdown('<h2 class="part">Destaques</h2>', unsafe_allow_html=True)

# --- três destaques ------------------------------------------------------------------ #
tiles = []
moved = results.dropna(subset=["grid", "position"])
moved = moved[moved["grid"] > 0].assign(gain=lambda d: d["grid"] - d["position"])
if not moved.empty and moved["gain"].max() >= 2:
    top = moved.sort_values("gain", ascending=False).iloc[0]
    tiles.append(("Mais posições ganhas", who(top["driver"]),
                  f"largou em {ordinal(top['grid'])} e terminou em {ordinal(top['position'])}", colors[top["driver"]]))
if info["fastest"]:
    f = info["fastest"]
    tiles.append(("Volta mais rápida", who(f["driver"]),
                  f"{analysis.fmt_time(f['time'])}, na volta {f['lap']}", colors[f["driver"]]))
paths = Counter(
    " &rarr; ".join(analysis.COMPOUND_PT[c] for c in g.sort_values("stint")["compound"])
    for _, g in stints.groupby("driver")
)
if paths:
    path, count = paths.most_common(1)[0]
    tiles.append(("Estratégia mais usada", path, plural(count, "piloto", "pilotos"), "#949498"))
if tiles:
    st.markdown(
        '<div class="tiles">' + "".join(
            f'<div class="tile" style="--team:{c}"><span class="tile-label">{esc(t)}</span>'
            f'<b>{v if "&rarr;" in v else esc(v)}</b><span class="tile-note">{esc(n)}</span></div>'
            for t, v, n, c in tiles
        ) + "</div>",
        unsafe_allow_html=True,
    )

# --- estratégia de pneus -------------------------------------------------------- #
st.markdown('<h2 class="part">Estratégia de pneus</h2>', unsafe_allow_html=True)
st.plotly_chart(charts.strategy_chart(stints, order, total_laps, neutral, colors),
                width="stretch", config=charts.CONFIG)
per_driver = stints.groupby("driver")["stint"].max()
one = int((per_driver == 2).sum())
more = int((per_driver >= 3).sum())
text = (f"{b(plural(one, 'piloto fez', 'pilotos fizeram'))} uma parada e "
        f"{b(plural(more, 'piloto fez', 'pilotos fizeram'))} duas ou mais. "
        "Cada barra é um conjunto de pneus, com o número de voltas dentro dele.")
if neutral:
    text += f" A faixa escura marca o safety car, da volta {neutral[0]} à {neutral[-1]}."
st.markdown(f'<p class="reading">{text}</p>', unsafe_allow_html=True)

# --- largada e chegada ------------------------------------------------------------ #
if len(moved) > 3:
    st.markdown('<h2 class="part">Da largada à chegada</h2>', unsafe_allow_html=True)
    st.plotly_chart(charts.slope_chart(results, colors, names), width="stretch", config=charts.CONFIG)
    st.markdown('<p class="reading">Cada linha é um piloto, na cor da equipe. As linhas grossas são de quem '
                "ganhou ou perdeu três posições ou mais.</p>", unsafe_allow_html=True)

# --- ritmo --------------------------------------------------------------------------- #
pace = analysis.race_pace(results, laps)
if not pace.empty:
    st.markdown('<h2 class="part">Quem foi mais rápido</h2>', unsafe_allow_html=True)
    st.plotly_chart(charts.pace_gap_chart(pace, colors), width="stretch", config=charts.CONFIG)
    behind = pace.sort_values("delta").iloc[-1]
    parts = []
    if behind["delta"] >= 3:
        parts.append(f"{b(who(behind['driver']))} teve o {behind['pace_rank']}º melhor ritmo e terminou em "
                     f"{behind['position']}º.")
    parts.append("É a mediana das voltas limpas, sem boxes, safety car nem largada. Trânsito e estratégia "
                 "também mexem nela, então é um indício, não uma sentença.")
    st.markdown(f'<p class="reading">{" ".join(parts)}</p>', unsafe_allow_html=True)

# --- pneus ----------------------------------------------------------------------------- #
deg = analysis.tyre_degradation(laps)
if not deg.empty:
    st.markdown('<h2 class="part">O que cada pneu perde por volta</h2>', unsafe_allow_html=True)
    discs = "".join(
        f'<div class="disc-card"><span class="disc" style="--tyre:{charts.COMPOUND_COLOR[r.compound]}"></span>'
        f'<div><b>{esc(analysis.COMPOUND_PT[r.compound].capitalize())}</b>'
        f'<span class="loss">{esc(num(r.seconds_per_lap, 2))} s por volta</span>'
        f'<span class="from">{plural(int(r.stints), "stint medido", "stints medidos")}</span></div></div>'
        for r in deg.itertuples()
    )
    st.markdown(f'<div class="discs">{discs}</div>', unsafe_allow_html=True)
    st.markdown(
        f'<p class="reading">Já descontei {num(analysis.FUEL_EFFECT, 2)} s por volta do combustível que o carro '
        "queima; esse valor é uma estimativa minha e muda o resultado.</p>",
        unsafe_allow_html=True,
    )

# --- posição volta a volta ------------------------------------------------------------ #
st.markdown('<h2 class="part">Posição volta a volta</h2>', unsafe_allow_html=True)
choice = st.selectbox("Piloto em destaque", order, format_func=lambda c: f"{c}, {who(c)}")
st.plotly_chart(charts.position_chart(laps, choice, neutral, colors[choice]), width="stretch",
                config=charts.CONFIG)

# --- undercuts ------------------------------------------------------------------------- #
cuts = analysis.undercuts(laps)
st.markdown('<h2 class="part">Undercuts</h2>', unsafe_allow_html=True)
if cuts.empty:
    st.markdown('<p class="reading">Nenhuma tentativa de undercut encontrada nesta corrida.</p>',
                unsafe_allow_html=True)
else:
    worked = int(cuts["worked"].sum())
    st.markdown(
        f'<p class="reading">{b(plural(len(cuts), "tentativa", "tentativas"))}, e {b(worked)} '
        f'{"funcionou" if worked == 1 else "funcionaram"}. Conta como undercut quando o piloto para antes do '
        "rival que estava logo à frente, e como sucesso se ficou à frente dele duas voltas depois da "
        "parada do rival.</p>",
        unsafe_allow_html=True,
    )
    items = "".join(
        f'<li><span class="verdict">{"funcionou" if r.worked else "não funcionou"}</span>'
        f"{b(who(r.attacker))} parou na volta {r.attacker_stop}, antes de {b(who(r.defender))}, "
        f"que parou na {r.defender_stop}.</li>"
        for r in cuts.sort_values("attacker_stop").itertuples()
    )
    st.markdown(f'<ul class="attempts">{items}</ul>', unsafe_allow_html=True)

st.markdown(f'<p class="foot">{esc(note)} Projeto independente, sem ligação com a Formula One '
            "group; F1 é marca de seus titulares.</p>", unsafe_allow_html=True)
