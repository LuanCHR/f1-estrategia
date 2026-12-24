"""Fonte de dados alternativa: API OpenF1 (https://openf1.org).

Os dados históricos da OpenF1 (de 2023 em diante) são gratuitos e não pedem conta nem
assinatura, então esta é a fonte padrão do coletor. A FastF1 continua disponível com
``--source fastf1``.

``collect_race`` recebe uma função ``get(endpoint, **params) -> list[dict]``, o que permite
testar tudo com respostas simuladas, sem rede.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from f1.timing import SPRINT_POINTS, flag_code, gap_text, race_time

BASE_URL = "https://api.openf1.org/v1"
PAUSE = 0.4  # segundos entre pedidos, para não sobrecarregar a API


def http_get(endpoint: str, **params) -> list[dict]:
    """Faz um pedido à OpenF1. Resposta vazia (404) vira lista vazia; limite de uso (429) tenta de novo."""
    url = f"{BASE_URL}/{endpoint}?{urllib.parse.urlencode(params)}"
    for attempt in range(6):
        time.sleep(PAUSE)
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return []
            if error.code in (429, 500, 502, 503) and attempt < 5:
                time.sleep(2 ** attempt)
                continue
            raise
    return []


def list_rounds(get, year: int) -> dict[int, dict]:
    """Rodadas da temporada (sem testes de pré-temporada), numeradas pela ordem das datas."""
    meetings = [m for m in get("meetings", year=year) if not re.search(r"\btest", str(m.get("meeting_name", "")).lower())]
    meetings.sort(key=lambda m: m["date_start"])
    return {i: m for i, m in enumerate(meetings, start=1)}


def _neutral_laps(control: list[dict]) -> set[int]:
    """Voltas sob safety car ou VSC, a partir das mensagens da direção de prova."""
    neutral: set[int] = set()
    start = None
    for message in sorted(control, key=lambda m: m.get("date", "")):
        text = str(message.get("message", "")).upper()
        lap = message.get("lap_number")
        if lap is None:
            continue
        if "DEPLOYED" in text and "SAFETY CAR" in text:
            start = int(lap)
        elif start is not None and ("IN THIS LAP" in text or "ENDING" in text or "CLEAR" in text):
            neutral.update(range(start, int(lap) + 1))
            start = None
    if start is not None:  # terminou sem aviso: conta só a volta em que começou
        neutral.add(start)
    return neutral


def _positions_at(position: pd.DataFrame, driver: int, moments: pd.Series) -> np.ndarray:
    """Posição de um piloto em cada instante (a última registrada até ali)."""
    mine = position[position["driver_number"] == driver].sort_values("date")
    if mine.empty:
        return np.full(len(moments), np.nan)
    index = np.searchsorted(mine["date"].to_numpy(), moments.to_numpy(), side="right") - 1
    values = mine["position"].to_numpy(dtype=float)
    return np.where(index >= 0, values[np.clip(index, 0, None)], np.nan)


def _country(meeting: dict) -> dict:
    name = meeting.get("country_name")
    return {"country": None if name is None else str(name),
            "country_code": flag_code(name, meeting.get("country_code"))}


def _finish_info(result_raw: pd.DataFrame) -> pd.DataFrame:
    """Voltas completas e texto de tempo (vencedor com tempo total, os outros com a diferença)."""
    res = result_raw.copy()
    res = res.sort_values("position")
    laps = pd.to_numeric(res.get("number_of_laps"), errors="coerce") if "number_of_laps" in res else np.nan
    texts = []
    for row in res.itertuples():
        dnf = bool(getattr(row, "dnf", False)) and not pd.isna(getattr(row, "dnf", False))
        dsq = bool(getattr(row, "dsq", False)) and not pd.isna(getattr(row, "dsq", False))
        duration = getattr(row, "duration", None)
        gap = getattr(row, "gap_to_leader", None)
        if dsq:
            texts.append("Desclassificado")
        elif dnf:
            texts.append("Abandonou")
        elif row.position == 1 and duration is not None and not pd.isna(duration):
            texts.append(race_time(duration))
        else:
            texts.append(gap_text(gap))
    return pd.DataFrame({"driver_number": res["driver_number"].to_numpy(), "laps": np.asarray(laps),
                         "time_text": texts})


def collect_meta(get, season: int, rnd: int, rounds: dict[int, dict] | None = None):
    """Só os dados extras (país, número, voltas, tempo, pontos da sprint), sem baixar as voltas."""
    rounds = rounds or list_rounds(get, season)
    if rnd not in rounds:
        raise KeyError(f"rodada {rnd} não existe em {season}")
    meeting = rounds[rnd]
    sessions = get("sessions", meeting_key=meeting["meeting_key"])
    race_s = [x for x in sessions if x.get("session_name") == "Race"]
    if not race_s:
        raise LookupError("a corrida desta rodada ainda não está disponível")
    key = race_s[0]["session_key"]
    drivers = pd.DataFrame(get("drivers", session_key=key)).drop_duplicates("driver_number")
    result_raw = pd.DataFrame(get("session_result", session_key=key))
    if drivers.empty or result_raw.empty:
        raise LookupError("a OpenF1 não devolveu o resultado desta corrida")
    info = _finish_info(result_raw)
    out = pd.DataFrame({"driver_number": drivers["driver_number"], "driver": drivers["name_acronym"].astype(str)})
    out = out.merge(info, on="driver_number", how="left")
    out["number"] = out["driver_number"]
    out["sprint_points"] = np.nan
    sprint = [x for x in sessions if x.get("session_name") == "Sprint"]
    if sprint:
        sres = pd.DataFrame(get("session_result", session_key=sprint[0]["session_key"]))
        if not sres.empty:
            pts = {int(r.driver_number): (SPRINT_POINTS[int(r.position) - 1]
                                          if 1 <= int(r.position) <= len(SPRINT_POINTS)
                                          and not bool(getattr(r, "dsq", False)) else 0.0)
                   for r in sres.itertuples() if not pd.isna(r.position)}
            out["sprint_points"] = out["driver_number"].map(pts).fillna(0.0)
    return _country(meeting), out[["driver", "number", "laps", "time_text", "sprint_points"]]


def collect_race(get, season: int, rnd: int, rounds: dict[int, dict] | None = None):
    """Baixa uma corrida pela OpenF1. Devolve (race, results, laps) no formato do projeto."""
    rounds = rounds or list_rounds(get, season)
    if rnd not in rounds:
        raise KeyError(f"rodada {rnd} não existe em {season}")
    meeting = rounds[rnd]
    sessions = get("sessions", meeting_key=meeting["meeting_key"], session_name="Race")
    if not sessions:
        raise LookupError("a corrida desta rodada ainda não está disponível")
    key = sessions[0]["session_key"]

    drivers = pd.DataFrame(get("drivers", session_key=key))
    laps_raw = pd.DataFrame(get("laps", session_key=key))
    stints_raw = pd.DataFrame(get("stints", session_key=key))
    if drivers.empty or laps_raw.empty:
        raise LookupError("a OpenF1 não devolveu voltas para esta corrida")
    position_raw = pd.DataFrame(get("position", session_key=key))
    result_raw = pd.DataFrame(get("session_result", session_key=key))
    grid_raw = pd.DataFrame(get("starting_grid", session_key=key))
    neutral = _neutral_laps(get("race_control", session_key=key))

    drivers = drivers.drop_duplicates("driver_number").set_index("driver_number")
    code = drivers["name_acronym"].astype(str)

    laps = laps_raw.dropna(subset=["lap_number"]).copy()
    laps["lap_number"] = laps["lap_number"].astype(int)
    laps["date_start"] = pd.to_datetime(laps.get("date_start"), utc=True, errors="coerce")
    laps = laps.sort_values(["driver_number", "lap_number"]).reset_index(drop=True)
    laps["lap_end"] = laps.groupby("driver_number")["date_start"].shift(-1)  # o fim é o começo da próxima volta
    last = laps["lap_end"].isna() & laps["date_start"].notna() & laps["lap_duration"].notna()
    laps.loc[last, "lap_end"] = laps.loc[last, "date_start"] + pd.to_timedelta(laps.loc[last, "lap_duration"], unit="s")

    # composto, idade do pneu e paradas a partir dos stints
    laps["compound"], laps["tyre_life"], laps["pit_in"], laps["pit_out"] = "UNKNOWN", np.nan, False, False
    if not stints_raw.empty:
        for driver, group in stints_raw.groupby("driver_number"):
            group = group.sort_values("stint_number")
            count = len(group)
            for i, stint in enumerate(group.itertuples(), start=1):
                start, end = int(stint.lap_start), int(stint.lap_end)
                mine = (laps["driver_number"] == driver) & laps["lap_number"].between(start, end)
                laps.loc[mine, "compound"] = str(stint.compound).upper()
                age = 0 if pd.isna(getattr(stint, "tyre_age_at_start", 0)) else int(stint.tyre_age_at_start)
                laps.loc[mine, "tyre_life"] = age + laps.loc[mine, "lap_number"] - start + 1
                if i < count:
                    laps.loc[mine & (laps["lap_number"] == end), "pit_in"] = True
                if i > 1:
                    laps.loc[mine & (laps["lap_number"] == start), "pit_out"] = True
    if "is_pit_out_lap" in laps:
        laps["pit_out"] = laps["pit_out"] | laps["is_pit_out_lap"].fillna(False).astype(bool)

    # posição ao fim de cada volta
    laps["position"] = np.nan
    if not position_raw.empty:
        position_raw["date"] = pd.to_datetime(position_raw["date"], utc=True, errors="coerce")
        position_raw = position_raw.dropna(subset=["date", "position"])
        for driver in laps["driver_number"].unique():
            mine = laps["driver_number"] == driver
            laps.loc[mine, "position"] = _positions_at(position_raw, driver, laps.loc[mine, "lap_end"])
        laps["position"] = laps.groupby("driver_number")["position"].transform(lambda s: s.ffill().bfill())

    out = pd.DataFrame({
        "driver": laps["driver_number"].map(code),
        "lap": laps["lap_number"],
        "lap_time_s": pd.to_numeric(laps["lap_duration"], errors="coerce"),
        "compound": laps["compound"],
        "tyre_life": laps["tyre_life"],
        "pit_in": laps["pit_in"],
        "pit_out": laps["pit_out"],
        "track_status": np.where(laps["lap_number"].isin(neutral), "4", "1"),
        "position": laps["position"],
        "accurate": pd.to_numeric(laps["lap_duration"], errors="coerce").notna(),
    })
    out = out.dropna(subset=["driver"]).sort_values(["driver", "lap"]).reset_index(drop=True)
    out["stint"] = out.groupby("driver")["pit_in"].transform(lambda s: s.cumsum().shift(fill_value=0)) + 1

    # resultado
    results = pd.DataFrame({"driver": code, "name": drivers["full_name"], "team": drivers["team_name"]})
    results.index.name = "driver_number"
    results = results.reset_index()
    if not grid_raw.empty:
        results = results.merge(grid_raw[["driver_number", "position"]].rename(columns={"position": "grid"}),
                                on="driver_number", how="left")
    else:
        results["grid"] = np.nan
    if not result_raw.empty:
        res = result_raw.copy()
        for flag in ("dnf", "dns", "dsq"):
            if flag not in res:
                res[flag] = False
        res["status"] = np.where(res["dnf"].fillna(False).astype(bool), "Retired",
                                 np.where(res["dsq"].fillna(False).astype(bool), "Disqualified", "Finished"))
        if "points" not in res:
            res["points"] = np.nan
        results = results.merge(res[["driver_number", "position", "status", "points"]], on="driver_number", how="left")
        results = results.merge(_finish_info(result_raw), on="driver_number", how="left")
    else:
        results["position"], results["status"], results["points"] = np.nan, "", np.nan
    results = results[results["driver"].isin(set(out["driver"]))]
    results = results.sort_values("position", na_position="last").reset_index(drop=True)
    results["number"] = results["driver_number"]
    results["sprint_points"] = np.nan
    for column in ("laps", "time_text"):
        if column not in results:
            results[column] = np.nan
    results = results[["driver", "name", "team", "grid", "position", "status", "points", "number", "laps",
                       "time_text", "sprint_points"]]

    race = {
        "race_id": f"{season}-{rnd:02d}",
        "season": season,
        "round": rnd,
        "name": str(meeting.get("meeting_name", f"Rodada {rnd}")),
        "circuit": str(meeting.get("circuit_short_name") or meeting.get("location") or ""),
        "date": str(meeting.get("date_start", ""))[:10],
        "total_laps": int(out["lap"].max()),
        **_country(meeting),
    }
    return race, results, out
