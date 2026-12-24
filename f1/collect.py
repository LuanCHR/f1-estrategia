"""Coleta de corridas e gravação no banco.

    python -m f1.collect --season 2026 --rounds all                  # OpenF1 (padrão, sem conta)
    python -m f1.collect --season 2024 --rounds 1-5 --source fastf1  # FastF1

A OpenF1 é gratuita e não pede conta. A FastF1 baixa os dados dos servidores da F1 e guarda um
cache em ``cache/``; nas versões recentes ela pode pedir login. O módulo só importa a FastF1
quando ela é usada; ``normalize`` e ``collect_race`` recebem os dados já carregados, o que
permite testá-los sem rede.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from f1 import db


def _seconds(value) -> float:
    return float(value.total_seconds()) if pd.notna(value) else np.nan


def normalize(laps_raw: pd.DataFrame, results_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Converte as tabelas da FastF1 para o formato do projeto."""
    raw = laps_raw.dropna(subset=["Driver", "LapNumber"])
    laps = pd.DataFrame({
        "driver": raw["Driver"].astype(str),
        "lap": raw["LapNumber"].astype(int),
        "lap_time_s": raw["LapTime"].map(_seconds),
        "compound": raw["Compound"].fillna("UNKNOWN").astype(str).str.upper(),
        "tyre_life": pd.to_numeric(raw["TyreLife"], errors="coerce"),
        "pit_in": raw["PitInTime"].notna(),
        "pit_out": raw["PitOutTime"].notna(),
        "track_status": raw["TrackStatus"].fillna("").astype(str),
        "position": pd.to_numeric(raw["Position"], errors="coerce"),
        "accurate": raw["IsAccurate"].fillna(False).astype(bool),
    }).sort_values(["driver", "lap"]).reset_index(drop=True)
    # o stint muda na volta seguinte à entrada nos boxes
    laps["stint"] = laps.groupby("driver")["pit_in"].transform(lambda s: s.cumsum().shift(fill_value=0)) + 1

    results = pd.DataFrame({
        "driver": results_raw["Abbreviation"].astype(str),
        "name": results_raw["FullName"].astype(str),
        "team": results_raw["TeamName"].astype(str),
        "grid": pd.to_numeric(results_raw["GridPosition"], errors="coerce"),
        "position": pd.to_numeric(results_raw["Position"], errors="coerce"),
        "status": results_raw["Status"].astype(str),
        "points": pd.to_numeric(results_raw["Points"], errors="coerce"),
    }).reset_index(drop=True)
    return laps, results


def collect_race(ff1, season: int, rnd: int) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Baixa e normaliza a corrida de uma rodada. ``ff1`` é o módulo fastf1."""
    session = ff1.get_session(season, rnd, "R")
    session.load(laps=True, telemetry=False, weather=False, messages=False)
    laps, results = normalize(session.laps, session.results)
    event = session.event
    race = {
        "race_id": f"{season}-{rnd:02d}",
        "season": season,
        "round": rnd,
        "name": str(event["EventName"]),
        "circuit": str(event["Location"]),
        "date": str(pd.Timestamp(event["EventDate"]).date()),
        "total_laps": int(laps["lap"].max()),
    }
    return race, results, laps


def parse_rounds(text: str, available: list[int]) -> list[int]:
    """'all', '7' ou '1-5' viram uma lista de rodadas que existem na temporada."""
    text = text.strip().lower()
    if text == "all":
        return sorted(available)
    if "-" in text:
        start, end = (int(x) for x in text.split("-", 1))
        wanted = range(start, end + 1)
    else:
        wanted = [int(text)]
    return [r for r in wanted if r in available]


def refresh_meta(con, season: int, rounds: list[int]) -> int:
    """Completa as corridas já salvas com os dados extras da OpenF1."""
    from f1 import openf1

    rounds_info = openf1.list_rounds(openf1.http_get, season)
    done = failed = 0
    for rnd in rounds:
        race_id = f"{season}-{rnd:02d}"
        if not db.has_race(con, race_id):
            continue
        try:
            race, results = openf1.collect_meta(openf1.http_get, season, rnd, rounds_info)
            db.update_meta(con, race_id, race, results)
            print(f"{race_id}: dados extras salvos")
            done += 1
        except Exception as error:
            print(f"{race_id}: falhou ({type(error).__name__}: {error})")
            failed += 1
    print(f"Pronto: {done} atualizadas, {failed} com erro.")
    return 0 if done else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Coleta corridas de F1 (OpenF1 ou FastF1).")
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--rounds", default="all", help="'all', '7' ou '1-5'")
    parser.add_argument("--source", choices=["openf1", "fastf1"], default="openf1",
                        help="fonte dos dados (padrão: openf1, gratuita e sem conta)")
    parser.add_argument("--db", default=None, help="caminho do banco (padrão: data/f1.db)")
    parser.add_argument("--cache", default="cache", help="pasta de cache da FastF1")
    parser.add_argument("--meta", action="store_true",
                        help="só completa corridas já salvas (país, número, tempo, pontos de sprint), sem baixar voltas")
    parser.add_argument("--force", action="store_true", help="baixa de novo corridas já salvas")
    args = parser.parse_args(argv)

    if args.source == "openf1":
        from f1 import openf1

        try:
            rounds_info = openf1.list_rounds(openf1.http_get, args.season)
        except Exception as error:
            print(f"Não consegui buscar o calendário de {args.season} ({type(error).__name__}: {error}). "
                  "Confira a conexão com a internet.")
            return 1
        rounds = parse_rounds(args.rounds, list(rounds_info))

        def fetch(rnd):
            return openf1.collect_race(openf1.http_get, args.season, rnd, rounds_info)
    else:
        import fastf1  # só aqui: o resto do projeto roda sem a FastF1

        Path(args.cache).mkdir(parents=True, exist_ok=True)
        fastf1.Cache.enable_cache(args.cache)
        try:
            schedule = fastf1.get_event_schedule(args.season, include_testing=False)
        except Exception as error:
            print(f"Não consegui buscar o calendário de {args.season} ({type(error).__name__}). "
                  "Confira a conexão com a internet e se a temporada existe.")
            return 1
        rounds = parse_rounds(args.rounds, [int(r) for r in schedule["RoundNumber"] if int(r) > 0])

        def fetch(rnd):
            return collect_race(fastf1, args.season, rnd)

    if not rounds:
        print("Nenhuma rodada encontrada para esse intervalo.")
        return 1

    con = db.connect(args.db)
    if args.meta:
        return refresh_meta(con, args.season, rounds)
    saved = failed = empty = 0
    for rnd in rounds:
        race_id = f"{args.season}-{rnd:02d}"
        if db.has_race(con, race_id) and not args.force:
            print(f"{race_id}: já salva, pulando (use --force para baixar de novo)")
            continue
        try:
            race, results, laps = fetch(rnd)
            db.save_race(con, race, results, laps)
            print(f"{race_id}: {race['name']} ({len(laps)} voltas)")
            saved += 1
        except LookupError as error:  # sem dados: corrida cancelada ou ainda não disponível
            print(f"{race_id}: sem dados ({error}); provavelmente cancelada ou ainda não disponível")
            empty += 1
        except Exception as error:  # uma corrida com problema não derruba as outras
            print(f"{race_id}: falhou ({type(error).__name__}: {error})")
            failed += 1
    print(f"Pronto: {saved} salvas, {empty} sem dados, {failed} com erro.")
    return 0 if saved or not failed else 1


if __name__ == "__main__":
    sys.exit(main())
