"""Banco SQLite com as corridas coletadas (tabelas races, results e laps)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "f1.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS races (
    race_id TEXT PRIMARY KEY,
    season INTEGER NOT NULL,
    round INTEGER NOT NULL,
    name TEXT NOT NULL,
    circuit TEXT,
    date TEXT,
    total_laps INTEGER,
    country TEXT,
    country_code TEXT
);
CREATE TABLE IF NOT EXISTS results (
    race_id TEXT NOT NULL REFERENCES races(race_id) ON DELETE CASCADE,
    driver TEXT NOT NULL,
    name TEXT,
    team TEXT,
    grid INTEGER,
    position INTEGER,
    status TEXT,
    points REAL,
    number INTEGER,
    laps INTEGER,
    time_text TEXT,
    sprint_points REAL,
    PRIMARY KEY (race_id, driver)
);
CREATE TABLE IF NOT EXISTS laps (
    race_id TEXT NOT NULL REFERENCES races(race_id) ON DELETE CASCADE,
    driver TEXT NOT NULL,
    lap INTEGER NOT NULL,
    lap_time_s REAL,
    compound TEXT,
    tyre_life REAL,
    stint INTEGER,
    pit_in INTEGER NOT NULL DEFAULT 0,
    pit_out INTEGER NOT NULL DEFAULT 0,
    track_status TEXT,
    position REAL,
    accurate INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (race_id, driver, lap)
);
"""

LAP_COLUMNS = ["driver", "lap", "lap_time_s", "compound", "tyre_life", "stint", "pit_in",
               "pit_out", "track_status", "position", "accurate"]
RESULT_COLUMNS = ["driver", "name", "team", "grid", "position", "status", "points", "number", "laps",
                  "time_text", "sprint_points"]
# colunas acrescentadas depois: bancos criados por versões antigas ganham elas ao abrir
ADDED = [("races", "country", "TEXT"), ("races", "country_code", "TEXT"), ("results", "number", "INTEGER"),
         ("results", "laps", "INTEGER"), ("results", "time_text", "TEXT"), ("results", "sprint_points", "REAL")]


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(path) if path else DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    for table, column, kind in ADDED:
        if column not in {row[1] for row in con.execute(f"PRAGMA table_info({table})")}:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
    con.commit()
    return con


def save_race(con: sqlite3.Connection, race: dict, results: pd.DataFrame, laps: pd.DataFrame) -> None:
    """Grava (ou substitui) uma corrida inteira."""
    rid = race["race_id"]
    with con:
        con.execute("DELETE FROM races WHERE race_id = ?", (rid,))
        con.execute(
            "INSERT INTO races (race_id, season, round, name, circuit, date, total_laps, country, country_code)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (rid, race["season"], race["round"], race["name"], race.get("circuit"), race.get("date"),
             race.get("total_laps"), race.get("country"), race.get("country_code")),
        )
        res = results.reindex(columns=RESULT_COLUMNS).assign(race_id=rid)
        res.to_sql("results", con, if_exists="append", index=False)
        lp = laps.reindex(columns=LAP_COLUMNS).assign(
            race_id=rid,
            pit_in=laps["pit_in"].astype(int),
            pit_out=laps["pit_out"].astype(int),
            accurate=laps["accurate"].astype(int),
        )
        lp.to_sql("laps", con, if_exists="append", index=False)


def list_races(con: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql("SELECT * FROM races ORDER BY season, round", con)


def has_race(con: sqlite3.Connection, race_id: str) -> bool:
    return con.execute("SELECT 1 FROM races WHERE race_id = ?", (race_id,)).fetchone() is not None


def load_race(con: sqlite3.Connection, race_id: str) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    race = pd.read_sql("SELECT * FROM races WHERE race_id = ?", con, params=(race_id,))
    if race.empty:
        raise KeyError(race_id)
    results = pd.read_sql(
        f"SELECT {', '.join(RESULT_COLUMNS)} FROM results WHERE race_id = ?", con, params=(race_id,),
    )
    laps = pd.read_sql(
        f"SELECT {', '.join(LAP_COLUMNS)} FROM laps WHERE race_id = ? ORDER BY driver, lap",
        con, params=(race_id,),
    )
    for col in ("pit_in", "pit_out", "accurate"):
        laps[col] = laps[col].astype(bool)
    laps["track_status"] = laps["track_status"].fillna("").astype(str)
    return race.iloc[0].to_dict(), results.sort_values("position").reset_index(drop=True), laps


def update_meta(con: sqlite3.Connection, race_id: str, race: dict, results: pd.DataFrame) -> None:
    """Completa uma corrida já salva (país, número, tempo, voltas e pontos de sprint) sem baixar as voltas."""
    with con:
        con.execute("UPDATE races SET country = ?, country_code = ? WHERE race_id = ?",
                    (race.get("country"), race.get("country_code"), race_id))
        for r in results.itertuples():
            con.execute(
                "UPDATE results SET number = ?, laps = ?, time_text = ?, sprint_points = ? "
                "WHERE race_id = ? AND driver = ?",
                (None if pd.isna(r.number) else int(r.number), None if pd.isna(r.laps) else int(r.laps),
                 r.time_text, None if pd.isna(r.sprint_points) else float(r.sprint_points), race_id, r.driver),
            )


def load_season(con: sqlite3.Connection, season: int) -> pd.DataFrame:
    """Todos os resultados da temporada, uma linha por piloto e corrida, com os dados da corrida."""
    return pd.read_sql(
        "SELECT r.round, r.race_id, r.name AS race_name, r.circuit, r.country_code, s.driver, s.name, s.team, s.grid, "
        "s.position, s.status, s.points, s.number, s.laps, s.sprint_points "
        "FROM results s JOIN races r ON r.race_id = s.race_id WHERE r.season = ? ORDER BY r.round, s.position",
        con, params=(season,),
    )
