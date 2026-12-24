"""Análises de uma corrida (funções puras sobre DataFrames).

Todas recebem o DataFrame de voltas de *uma* corrida, uma linha por piloto e volta, com
as colunas: driver, lap, lap_time_s, compound, tyre_life, stint, pit_in, pit_out,
track_status, position, accurate. Nenhuma conhece banco, FastF1 nem Streamlit.

Duas premissas ficam explícitas aqui, porque mudam os números:
- FUEL_EFFECT: quanto o carro ganha por volta ao ficar mais leve (estimativa, ajustável).
- "Volta limpa": sem entrada ou saída dos boxes, sem bandeira ou safety car, sem volta
  de largada e marcada como precisa pelos dados.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FUEL_EFFECT = 0.05  # segundos ganhos por volta com o consumo de combustível (estimativa)
MIN_CLEAN_LAPS = 5  # mínimo de voltas limpas para falar do ritmo de um piloto
MIN_STINT_LAPS = 6  # mínimo de voltas limpas para medir a degradação de um stint
COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"]
COMPOUND_PT = {
    "SOFT": "macio", "MEDIUM": "médio", "HARD": "duro",
    "INTERMEDIATE": "intermediário", "WET": "chuva", "UNKNOWN": "desconhecido",
}


def fmt_time(seconds: float | None) -> str:
    """83.456 vira '1:23.456'."""
    if seconds is None or pd.isna(seconds):
        return "-"
    minutes, rest = divmod(float(seconds), 60)
    return f"{int(minutes)}:{rest:06.3f}"


def clean_laps(laps: pd.DataFrame) -> pd.DataFrame:
    """Voltas em que o ritmo do carro aparece sem interferência de boxes, bandeiras ou largada."""
    df = laps[laps["lap_time_s"].notna()]
    df = df[~df["pit_in"].astype(bool) & ~df["pit_out"].astype(bool)]
    df = df[df["accurate"].astype(bool)]
    df = df[df["track_status"].astype(str) == "1"]
    return df[df["lap"] > 1]


def neutralized_laps(laps: pd.DataFrame) -> list[int]:
    """Voltas sob safety car, VSC ou bandeira vermelha (em pelo menos metade dos pilotos)."""
    flagged = laps["track_status"].astype(str).str.contains("[4567]", regex=True)
    share = flagged.groupby(laps["lap"]).mean()
    return [int(lap) for lap in share[share >= 0.5].index]


def stints(laps: pd.DataFrame) -> pd.DataFrame:
    """Um stint por linha: composto, voltas e ritmo mediano (só voltas limpas)."""
    columns = ["driver", "stint", "compound", "start_lap", "end_lap", "laps", "median_pace"]
    if laps.empty:
        return pd.DataFrame(columns=columns)
    clean = clean_laps(laps)
    rows = []
    for (driver, stint), group in laps.groupby(["driver", "stint"]):
        compound = group["compound"].mode().iat[0] if group["compound"].notna().any() else "UNKNOWN"
        mine = clean[(clean["driver"] == driver) & (clean["stint"] == stint)]
        rows.append({
            "driver": driver,
            "stint": int(stint),
            "compound": compound,
            "start_lap": int(group["lap"].min()),
            "end_lap": int(group["lap"].max()),
            "laps": int(len(group)),
            "median_pace": float(mine["lap_time_s"].median()) if len(mine) else np.nan,
        })
    return pd.DataFrame(rows, columns=columns)


def pit_stops(laps: pd.DataFrame) -> pd.DataFrame:
    """Cada parada nos boxes: volta de entrada e troca de composto."""
    columns = ["driver", "lap", "from_compound", "to_compound"]
    rows = []
    for driver, group in laps.sort_values("lap").groupby("driver"):
        group = group.reset_index(drop=True)
        for i in group.index[group["pit_in"].astype(bool)]:
            nxt = group.at[i + 1, "compound"] if i + 1 < len(group) else None
            rows.append({
                "driver": driver,
                "lap": int(group.at[i, "lap"]),
                "from_compound": group.at[i, "compound"],
                "to_compound": nxt,
            })
    return pd.DataFrame(rows, columns=columns)


def race_pace(results: pd.DataFrame, laps: pd.DataFrame) -> pd.DataFrame:
    """Ritmo mediano de cada piloto contra a posição em que terminou.

    ``delta`` positivo: terminou atrás de onde o ritmo indicava. Negativo: terminou à frente.
    O ritmo mediano também reflete trânsito e estratégia, então é um indício, não uma sentença.
    """
    columns = ["driver", "team", "grid", "position", "median_pace", "gap", "pace_rank", "delta"]
    clean = clean_laps(laps)
    counts = clean.groupby("driver")["lap_time_s"].count()
    enough = counts[counts >= MIN_CLEAN_LAPS].index
    pace = clean[clean["driver"].isin(enough)].groupby("driver")["lap_time_s"].median()
    if pace.empty:
        return pd.DataFrame(columns=columns)
    table = results.set_index("driver")[["team", "grid", "position"]].join(pace.rename("median_pace"), how="inner")
    table = table.dropna(subset=["position"])
    table["gap"] = table["median_pace"] - table["median_pace"].min()
    table["pace_rank"] = table["median_pace"].rank(method="first").astype(int)
    table["position"] = table["position"].astype(int)
    table["delta"] = table["position"] - table["pace_rank"]
    return table.reset_index().sort_values("position")[columns].reset_index(drop=True)


def tyre_degradation(laps: pd.DataFrame, fuel_effect: float = FUEL_EFFECT) -> pd.DataFrame:
    """Quanto cada composto perde por volta de uso, depois de descontar o combustível queimado.

    Para cada stint com voltas limpas suficientes, ajusta uma reta do tempo de volta contra
    a idade do pneu; o resultado é a mediana das inclinações por composto.
    """
    columns = ["compound", "stints", "seconds_per_lap"]
    clean = clean_laps(laps).dropna(subset=["tyre_life"])
    slopes: dict[str, list[float]] = {}
    for (_, _), group in clean.groupby(["driver", "stint"]):
        if len(group) < MIN_STINT_LAPS or group["tyre_life"].nunique() < 3:
            continue
        adjusted = group["lap_time_s"] + fuel_effect * group["lap"]  # como se o tanque não esvaziasse
        slope = np.polyfit(group["tyre_life"].astype(float), adjusted.astype(float), 1)[0]
        slopes.setdefault(group["compound"].mode().iat[0], []).append(float(slope))
    rows = [
        {"compound": c, "stints": len(v), "seconds_per_lap": round(float(np.median(v)), 3)}
        for c, v in slopes.items()
    ]
    out = pd.DataFrame(rows, columns=columns)
    if out.empty:
        return out
    order = {c: i for i, c in enumerate(COMPOUNDS)}
    return out.sort_values("compound", key=lambda s: s.map(lambda c: order.get(c, 99))).reset_index(drop=True)


def undercuts(laps: pd.DataFrame, window: int = 6) -> pd.DataFrame:
    """Tentativas de undercut e se funcionaram.

    Conta como tentativa quando o piloto A para e o piloto B, que estava logo à frente na
    volta anterior, só para até ``window`` voltas depois. Funcionou se, duas voltas após a
    parada de B, A está à frente de B. Outras paradas e ultrapassagens no meio do caminho
    não são separadas, então é uma leitura simples do que aconteceu, não uma prova de causa.
    """
    columns = ["attacker", "defender", "attacker_stop", "defender_stop", "worked"]
    position = laps.pivot_table(index="lap", columns="driver", values="position")
    stops = laps[laps["pit_in"].astype(bool)][["driver", "lap"]]
    stop_laps = stops.groupby("driver")["lap"].apply(list).to_dict()
    rows = []
    for _, stop in stops.iterrows():
        attacker, lap = stop["driver"], int(stop["lap"])
        if lap - 1 not in position.index:
            continue
        before = position.loc[lap - 1]
        spot = before.get(attacker)
        if pd.isna(spot) or spot <= 1:
            continue
        ahead = before[before == spot - 1].index
        if not len(ahead):
            continue
        defender = ahead[0]
        later = [m for m in stop_laps.get(defender, []) if lap < m <= lap + window]
        if not later:
            continue
        check = min(later) + 2
        if check not in position.index:
            continue
        a, d = position.at[check, attacker], position.at[check, defender]
        if pd.isna(a) or pd.isna(d):
            continue
        rows.append({
            "attacker": attacker,
            "defender": defender,
            "attacker_stop": lap,
            "defender_stop": min(later),
            "worked": bool(a < d),
        })
    return pd.DataFrame(rows, columns=columns)


def summary(results: pd.DataFrame, laps: pd.DataFrame) -> dict:
    """Números gerais da corrida."""
    stops = pit_stops(laps)
    clean = clean_laps(laps)
    fastest = None
    if not clean.empty:
        row = clean.loc[clean["lap_time_s"].idxmin()]
        fastest = {"driver": row["driver"], "lap": int(row["lap"]), "time": float(row["lap_time_s"])}
    winner = results.loc[results["position"] == 1, "driver"]
    return {
        "drivers": int(laps["driver"].nunique()),
        "laps": int(laps["lap"].max()) if len(laps) else 0,
        "stops": int(len(stops)),
        "winner": winner.iat[0] if len(winner) else None,
        "winner_stops": int((stops["driver"] == winner.iat[0]).sum()) if len(winner) else None,
        "fastest": fastest,
    }
