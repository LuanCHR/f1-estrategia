"""Corrida fictícia para o painel funcionar sem baixar nada.

Pilotos, equipes e circuito são inventados, e os tempos são simulados (pneus que
desgastam, combustível que acaba, um safety car, paradas variadas e um abandono).
O painel avisa que são dados de demonstração. Com a mesma semente, o resultado é sempre igual.
"""

from __future__ import annotations

import random

import numpy as np
import pandas as pd

from f1.analysis import FUEL_EFFECT
from f1.timing import gap_text, race_time

TEAMS = ["Norte", "Vela", "Brasa", "Cinza", "Lume", "Rio", "Pedra", "Ouro", "Areia", "Cobre"]
FIRST = ["Álvaro", "Bruno", "Caio", "Davi", "Enzo", "Fábio", "Gil", "Hugo", "Ivo", "Jonas",
         "Kaio", "Leo", "Mário", "Nando", "Otto", "Pedro", "Rui", "Saulo", "Tito", "Vítor"]
LAST = ["Vela", "Brandão", "Campos", "Dantas", "Esteves", "Fontes", "Garcia", "Heitor", "Ibarra",
        "Jardim", "Klein", "Lopes", "Moura", "Nunes", "Osório", "Prado", "Queiroz", "Rocha",
        "Sales", "Telles"]
CODES = ["VEL", "BRA", "CAM", "DAN", "EST", "FON", "GAR", "HEI", "IBA", "JAR",
         "KLE", "LOP", "MOU", "NUN", "OSO", "PRA", "QUE", "ROC", "SAL", "TEL"]

OFFSET = {"SOFT": -0.7, "MEDIUM": 0.0, "HARD": 0.55}
DEGRADATION = {"SOFT": 0.095, "MEDIUM": 0.055, "HARD": 0.032}
POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
PIT_LOSS = 21.0


def demo_race(seed: int = 7, total_laps: int = 52):
    """Devolve (race, results, laps) no mesmo formato que o coletor grava no banco."""
    rng = random.Random(seed)
    sc_laps = set(range(21, 24))  # safety car
    drivers = []
    for i, code in enumerate(CODES):
        team = i // 2
        strength = 0.18 * team + rng.uniform(-0.25, 0.25)  # equipes de trás são mais lentas
        drivers.append({
            "code": code, "name": f"{FIRST[i]} {LAST[i]}", "team": f"Escuderia {TEAMS[team]}",
            "base": 91.0 + strength, "start": i, "number": [1, 4, 16, 44, 63, 12, 81, 55, 14, 18, 23, 27, 10, 31, 22, 30, 5, 87, 6, 43][i],
        })
    drivers.sort(key=lambda d: d["base"] + rng.gauss(0, 0.3))  # o grid segue o ritmo, com ruído
    for grid, d in enumerate(drivers, start=1):
        d["grid"] = grid

    retire = {drivers[rng.randrange(8, 18)]["code"]: rng.randrange(30, 44)}

    rows = []
    totals = {}
    for d in drivers:
        stops = rng.choice([1, 1, 2, 2, 2])
        compounds = {1: [["MEDIUM", "HARD"], ["SOFT", "HARD"], ["HARD", "MEDIUM"]],
                     2: [["SOFT", "MEDIUM", "HARD"], ["MEDIUM", "HARD", "MEDIUM"], ["SOFT", "HARD", "SOFT"]]}[stops]
        plan = rng.choice(compounds)
        cuts = sorted(rng.sample(range(11, total_laps - 9), stops))
        if rng.random() < 0.6:  # parte do pelotão aproveita o safety car
            cuts[0] = rng.choice(sorted(sc_laps)[:2])
        for i in range(1, len(cuts)):  # stints de pelo menos 9 voltas
            cuts[i] = min(max(cuts[i], cuts[i - 1] + 9), total_laps - 5)
        pits = set(cuts)
        time = d["grid"] * 0.4
        stint, age = 0, 0
        for lap in range(1, total_laps + 1):
            if d["code"] in retire and lap > retire[d["code"]]:
                break
            comp = plan[min(stint, len(plan) - 1)]
            age += 1
            pit_in = lap in pits
            pit_out = (lap - 1) in pits
            slow = lap in sc_laps
            t = (d["base"] + OFFSET[comp] + DEGRADATION[comp] * age
                 + FUEL_EFFECT * (total_laps - lap) + rng.gauss(0, 0.22))
            if slow:
                t += 26 + rng.uniform(-1, 1)
            if lap == 1:
                t += 6.0
            if pit_in:
                t += 3.5 if not slow else 1.0
            if pit_out:
                t += (PIT_LOSS - 3.5) if (lap - 1) not in sc_laps else (PIT_LOSS * 0.45)
            time += t
            rows.append({
                "driver": d["code"], "lap": lap, "lap_time_s": round(t, 3), "compound": comp,
                "tyre_life": age, "pit_in": pit_in, "pit_out": pit_out,
                "track_status": "4" if slow else "1", "total": time, "accurate": not (lap == 1),
            })
            if pit_in:
                stint += 1
                age = 0
        totals[d["code"]] = time

    laps = pd.DataFrame(rows)
    laps["position"] = laps.groupby("lap")["total"].rank(method="first").astype(int)
    laps["stint"] = laps.groupby("driver")["pit_in"].transform(lambda s: s.cumsum().shift(fill_value=0)) + 1
    laps = laps.drop(columns="total").sort_values(["driver", "lap"]).reset_index(drop=True)

    finishers = sorted((c for c in totals if c not in retire), key=totals.get)
    order = finishers + sorted(retire, key=retire.get, reverse=True)
    results = pd.DataFrame([
        {
            "driver": c,
            "name": next(d["name"] for d in drivers if d["code"] == c),
            "team": next(d["team"] for d in drivers if d["code"] == c),
            "grid": next(d["grid"] for d in drivers if d["code"] == c),
            "position": pos,
            "status": "Finished" if c in finishers else "Retired",
            "points": float(POINTS[pos - 1]) if pos <= len(POINTS) and c in finishers else 0.0,
            "number": next(d["number"] for d in drivers if d["code"] == c),
            "laps": retire.get(c, total_laps),
            "time_text": (race_time(totals[c]) if pos == 1 else gap_text(totals[c] - totals[finishers[0]]))
            if c in finishers else "Abandonou",
            "sprint_points": float("nan"),
        }
        for pos, c in enumerate(order, start=1)
    ])
    race = {
        "race_id": "demo", "season": 0, "round": 0, "name": "Grande Prêmio Fictício",
        "circuit": "Autódromo Imaginário", "date": "", "total_laps": total_laps,
        "country": "Fictício", "country_code": "demo",
    }
    return race, results, laps


def demo_season(races: int = 6) -> pd.DataFrame:
    """Temporada fictícia: várias corridas fictícias juntas, no formato de ``db.load_season``."""
    frames = []
    for i in range(1, races + 1):
        race, results, _ = demo_race(seed=10 + i)
        frames.append(results.assign(round=i, race_id=f"demo-{i:02d}", race_name=f"Grande Prêmio Fictício {i}",
                                     country_code="demo", circuit="Autódromo Imaginário"))
    return pd.concat(frames, ignore_index=True)
