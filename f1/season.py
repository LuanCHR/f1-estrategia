"""Classificação da temporada a partir dos resultados de cada corrida (pandas puro).

Os pontos vêm da coluna ``points`` de cada corrida principal mais os pontos de sprint, quando foram
coletados. Se faltar alguma corrida no banco, o total fica abaixo do oficial.
"""

from __future__ import annotations

import pandas as pd

OK_STATUS = ("finished", "lapped", "+")


def finished(status) -> bool:
    return str(status).strip().lower().startswith(OK_STATUS)


def with_points(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["total_points"] = out["points"].fillna(0) + out["sprint_points"].fillna(0)
    return out


def standings(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por piloto, da primeira à última posição do campeonato."""
    if df.empty:
        return pd.DataFrame()
    d = with_points(df)
    d["gain"] = (d["grid"] - d["position"]).where(d["grid"] > 0)
    d["dnf"] = ~d["status"].map(finished)
    last = d.sort_values("round").groupby("driver").tail(1).set_index("driver")
    g = d.groupby("driver")
    out = pd.DataFrame({
        "name": last["name"], "team": last["team"], "number": last["number"],
        "points": g["total_points"].sum(),
        "wins": g["position"].apply(lambda s: int((s == 1).sum())),
        "podiums": g["position"].apply(lambda s: int((s <= 3).sum())),
        "best": g["position"].min(),
        "dnfs": g["dnf"].sum().astype(int),
        "races": g["round"].nunique(),
        "avg_finish": g["position"].mean(),
        "avg_gain": g["gain"].mean(),
    }).reset_index()
    out = out.sort_values(["points", "wins", "podiums"], ascending=False).reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out


def progression(df: pd.DataFrame) -> pd.DataFrame:
    """Pontos acumulados: uma linha por rodada, uma coluna por piloto."""
    d = with_points(df)
    table = d.pivot_table(index="round", columns="driver", values="total_points", aggfunc="sum").fillna(0)
    return table.sort_index().cumsum()


def driver_races(df: pd.DataFrame, driver: str) -> pd.DataFrame:
    """Corrida a corrida de um piloto: largada, chegada, pontos e pontos acumulados."""
    d = with_points(df[df["driver"] == driver]).sort_values("round")
    d["cumulative"] = d["total_points"].cumsum()
    if "circuit" not in d:
        d["circuit"] = None
    return d[["round", "race_name", "circuit", "country_code", "grid", "position", "status", "total_points", "cumulative"]]


def team_points(df: pd.DataFrame) -> pd.DataFrame:
    d = with_points(df)
    out = d.groupby("team")["total_points"].sum().sort_values(ascending=False).reset_index()
    out.columns = ["team", "points"]
    return out


def constructors(df: pd.DataFrame) -> pd.DataFrame:
    """Classificação de construtores: pontos somados dos pilotos de cada equipe."""
    if df.empty:
        return pd.DataFrame()
    d = with_points(df)
    g = d.groupby("team")
    out = pd.DataFrame({
        "points": g["total_points"].sum(),
        "wins": g["position"].apply(lambda s: int((s == 1).sum())),
        "podiums": g["position"].apply(lambda s: int((s <= 3).sum())),
        "drivers": g["name"].apply(lambda s: ", ".join(sorted(set(s.dropna())))),
    }).reset_index()
    out = out.sort_values(["points", "wins", "podiums"], ascending=False).reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out


def team_progression(df: pd.DataFrame) -> pd.DataFrame:
    """Pontos acumulados por equipe, rodada a rodada."""
    d = with_points(df)
    table = d.pivot_table(index="round", columns="team", values="total_points", aggfunc="sum").fillna(0)
    return table.sort_index().cumsum()


def compare(table: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """Dois pilotos lado a lado; ``better`` diz quem leva cada linha (a, b ou vazio no empate)."""
    t = table.set_index("driver")
    rows = [("Pontos", "points", True), ("Vitórias", "wins", True), ("Pódios", "podiums", True),
            ("Melhor resultado", "best", False), ("Chegada média", "avg_finish", False),
            ("Abandonos", "dnfs", False), ("Posições ganhas por corrida", "avg_gain", True)]
    out = []
    for label, col, high in rows:
        va, vb = t.loc[a, col], t.loc[b, col]
        better = "" if pd.isna(va) or pd.isna(vb) or va == vb else (a if (va > vb) == high else b)
        out.append({"metric": label, "a": va, "b": vb, "better": better})
    return pd.DataFrame(out)
