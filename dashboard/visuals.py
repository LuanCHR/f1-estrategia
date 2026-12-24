"""Peças visuais em HTML/SVG: bandeira, emblema da equipe, avatar, pódio e tabela de resultados."""

from __future__ import annotations

import base64
import html
import re
from functools import lru_cache
from pathlib import Path

import unicodedata

import pandas as pd

from f1.timing import DRIVER_FLAG

STATIC = Path(__file__).resolve().parent / "static"


def esc(value: object) -> str:
    return html.escape(str(value))


def _data_uri(path: Path) -> str:
    kind = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}[path.suffix.lower()]
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


@lru_cache(maxsize=None)
def flag_uri(code: str | None) -> str | None:
    if not code or not re.fullmatch(r"[a-z]{2}", str(code)):
        return None
    path = STATIC / "flags" / f"{code}.svg"
    return _data_uri(path) if path.exists() else None


def flag(code: str | None, label: str = "") -> str:
    uri = flag_uri(code)
    return f'<img class="flag" src="{uri}" alt="{esc(label)}">' if uri else ""


@lru_cache(maxsize=None)
def _team_file(team: str) -> str | None:
    """Logo da equipe em dashboard/static/teams/. O arquivo é achado pelo nome da equipe: 'Haas F1 Team' usa haas.svg."""
    base = slug(team)
    files = {p.stem: p for p in (STATIC / "teams").glob("*") if p.suffix.lower() in (".svg", ".png", ".webp")}
    for key in sorted(files, key=len, reverse=True):  # o nome mais longo primeiro
        if key in base:
            return _data_uri(files[key])
    return None


def team_badge(team: str, color: str, size: str = "") -> str:
    """Emblema da equipe: o arquivo da pasta teams, ou um disco na cor da equipe com a inicial."""
    cls = f"badge {size}".strip()
    uri = _team_file(team or "")
    if uri:
        return f'<span class="{cls} has-logo" style="--team:{color}"><img src="{uri}" alt="{esc(team)}"></span>'
    initial = esc((team or "?").replace("Escuderia ", "").strip()[:1].upper())
    return f'<span class="{cls}" style="--team:{color}">{initial}</span>'


def avatar(color: str) -> str:
    """Silhueta de piloto na cor da equipe (não uso fotos de pilotos)."""
    return (
        f'<svg class="avatar" viewBox="0 0 100 100" aria-hidden="true">'
        f'<circle cx="50" cy="50" r="50" fill="{color}" opacity=".22"/>'
        f'<circle cx="50" cy="38" r="17" fill="{color}"/>'
        f'<path d="M16 92c2-22 17-33 34-33s32 11 34 33a50 50 0 0 1-68 0z" fill="{color}"/></svg>'
    )


@lru_cache(maxsize=None)
def _photo_uri(code: str) -> str | None:
    """Foto do piloto em dashboard/static/drivers/<SIGLA>.webp|png|jpg."""
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        path = STATIC / "drivers" / f"{str(code).upper()}{ext}"
        if path.exists():
            kind = "jpeg" if ext in (".jpg", ".jpeg") else ext[1:]
            return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()
    return None


def portrait(code: str, team: str, color: str, size: str = "") -> str:
    """Foto redonda do piloto com o emblema da equipe no canto; sem foto, só o emblema."""
    uri = _photo_uri(code)
    if not uri:
        return team_badge(team, color, "huge" if size == "big" else size)
    return (f'<span class="portrait {size}" style="--team:{color}"><img src="{uri}" alt="">'
            f'{team_badge(team, color, "corner")}</span>')


ALIASES = {
    "monaco": "montecarlo", "madrid": "madring", "abudhabi": "yasmarinacircuit", "bahrain": "sakhir",
    "saudi": "jeddah", "qatar": "lusail", "austrian": "spielberg", "belgian": "spafrancorchamps",
    "spanish": "catalunya", "barcelona": "catalunya", "brazilian": "interlagos", "saopaulo": "interlagos",
    "hungarian": "hungaroring", "mexican": "mexicocity", "azerbaijan": "baku", "australian": "melbourne",
    "canadian": "montreal", "chinese": "shanghai", "british": "silverstone", "italian": "monza",
    "japanese": "suzuka", "dutch": "zandvoort", "singapore": "singapore",
}


def _norm(text: object) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


@lru_cache(maxsize=None)
def circuit_uri(circuit: str | None, race_name: str | None = None) -> str | None:
    """Traçado da pista (dashboard/static/circuits/<pista>.svg), em branco para o fundo escuro."""
    files = {p.stem: p for p in (STATIC / "circuits").glob("*.svg")}
    for text in (_norm(circuit), _norm(race_name)):
        if not text:
            continue
        for key in sorted(files, key=len, reverse=True):
            if key in text:
                return _circuit_data(files[key])
        for alias, key in ALIASES.items():
            if alias in text and key in files:
                return _circuit_data(files[key])
    return None


def _circuit_data(path: Path) -> str:
    svg = path.read_text(encoding="utf-8").replace("#15151E", "@@").replace('"white"', '"#15151E"').replace("@@", "#FFFFFF")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def circuit(circuit_name: str | None, race_name: str | None = None, cls: str = "track") -> str:
    uri = circuit_uri(circuit_name, race_name)
    return f'<img class="{cls}" src="{uri}" alt="">' if uri else ""


def driver_flag(driver: str) -> str:
    return flag(DRIVER_FLAG.get(str(driver).upper()), "")


def race_header(name: str, circuit_name: str, laps: int, code: str | None, country: str | None) -> str:
    circ = circuit_name
    sub = f"{esc(circuit_name)}, <b>{laps}</b> voltas" if circuit_name else f"<b>{laps}</b> voltas"
    return (
        '<div class="race-head"><div><h1 class="race">' + esc(name) + f'</h1><p class="intro">{sub}</p></div>'
        + '<div class="head-art">' + circuit(circ, name)
        + (f'<div class="flag-box">{flag(code, country or "")}</div>' if flag_uri(code) else "") + "</div>"
        + "</div>"
    )


def num_tag(r) -> str:
    n = getattr(r, "number", None)
    return "" if n is None or pd.isna(n) else f'<span class="num">{int(n)}</span>'


def podium(rows: pd.DataFrame, colors: dict[str, str]) -> str:
    """Pódio com o 1º no meio, o 2º à esquerda e o 3º à direita."""
    by_pos = {int(r.position): r for r in rows.itertuples()}
    cells = ""
    for pos in (2, 1, 3):
        r = by_pos.get(pos)
        if r is None:
            continue
        color = colors[r.driver]
        first, *rest = str(r.name or r.driver).split(" ", 1)
        last = rest[0] if rest else ""
        cells += (
            f'<div class="step step-{pos}" style="--team:{color}">'
            f'{portrait(r.driver, r.team or "", color, "big" if pos == 1 else "mid")}'
            f'<span class="first">{driver_flag(r.driver)}{esc(first)}</span><b class="last">{esc(last or first)}</b>'
            f'<span class="team">{esc(r.team or "")}</span>{num_tag(r)}<span class="place">{pos}</span></div>'
        )
    return f'<div class="podium-row">{cells}</div>'


def fl_tag(driver: str, fastest: dict | None) -> str:
    if not fastest or fastest.get("driver") != driver:
        return ""
    return f'<span class="fl" title="Volta {fastest["lap"]}">Mais rápida</span>'


def results_table(results: pd.DataFrame, colors: dict[str, str], fastest: dict | None = None) -> str:
    """Tabela no estilo da página de resultados oficial."""
    head = ("<tr><th>Pos.</th><th>No.</th><th>Piloto</th><th>Equipe</th><th class='r'>Voltas</th>"
            "<th>Tempo / abandono</th><th class='r'>Pts.</th></tr>")
    body = ""
    for r in results.sort_values("position", na_position="last").itertuples():
        color = colors.get(r.driver, "#949498")
        pos = "-" if pd.isna(r.position) else int(r.position)
        number = "" if pd.isna(r.number) else int(r.number)
        laps = "" if pd.isna(r.laps) else int(r.laps)
        time = r.time_text if isinstance(r.time_text, str) and r.time_text else (
            "" if str(r.status).lower().startswith(("finished", "lapped", "+")) else "Abandonou")
        pts = 0 if pd.isna(r.points) else r.points
        pts = int(pts) if float(pts).is_integer() else pts
        body += (
            f"<tr><td>{pos}</td><td>{number}</td>"
            f'<td><span class="who">{portrait(r.driver, r.team or "", color, "tiny") if _photo_uri(r.driver) else f'<span class="dot" style="--team:{color}"></span>'}{driver_flag(r.driver)}{esc(r.name or r.driver)}</span></td>'
            f'<td><span class="who">{team_badge(r.team or "", color, "small")}{esc(r.team or "")}</span></td>'
            f'<td class="r">{laps}</td><td>{esc(time)}{fl_tag(r.driver, fastest)}</td><td class="r">{pts}</td></tr>'
        )
    return f'<div class="table-wrap"><table class="results"><thead>{head}</thead><tbody>{body}</tbody></table></div>'
