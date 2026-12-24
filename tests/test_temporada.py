import sqlite3

import pandas as pd

from f1 import db, season
from synthetic import demo_race, demo_season
from f1.timing import flag_code, gap_text, race_time


def test_textos_de_tempo_e_bandeira():
    assert race_time(8611.243) == "2:23:31.243"
    assert gap_text(6.271) == "+6.271s"
    assert gap_text("+1 LAP") == "+1 LAP"
    assert gap_text(None) == ""
    assert flag_code("Monaco") == "mc"
    assert flag_code("UK") == "gb"
    assert flag_code(None, "GBR") == "gb"
    assert flag_code("Atlântida") is None


def test_banco_antigo_ganha_as_colunas_novas(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE races (race_id TEXT PRIMARY KEY, season INTEGER, round INTEGER, name TEXT,"
                      " circuit TEXT, date TEXT, total_laps INTEGER);")
    con.close()
    con = db.connect(path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(races)")}
    assert {"country", "country_code"} <= cols
    assert "time_text" in {r[1] for r in con.execute("PRAGMA table_info(results)")}


def test_dados_extras_sao_gravados_e_atualizados(tmp_path):
    con = db.connect(tmp_path / "f1.db")
    race, results, laps = demo_race()
    race = {**race, "race_id": "2026-01", "season": 2026, "round": 1}
    db.save_race(con, race, results.assign(time_text=None, number=None), laps)
    extra = results[["driver", "number", "laps", "time_text"]].assign(sprint_points=3.0)
    db.update_meta(con, "2026-01", {"country": "Monaco", "country_code": "mc"}, extra)
    loaded_race, loaded, _ = db.load_race(con, "2026-01")
    assert loaded_race["country_code"] == "mc"
    assert loaded.iloc[0]["time_text"] == results.iloc[0]["time_text"]
    assert (loaded["sprint_points"] == 3.0).all()
    assert len(db.load_season(con, 2026)) == len(results)


def test_classificacao_soma_pontos_e_conta_vitorias():
    df = demo_season(4)
    table = season.standings(df)
    assert table["rank"].tolist() == list(range(1, len(table) + 1))
    assert table["points"].is_monotonic_decreasing
    assert table["wins"].sum() == 4
    expected = df.groupby("driver")["points"].sum()
    assert (table.set_index("driver")["points"] == expected.reindex(table["driver"])).all()
    prog = season.progression(df)
    assert prog.iloc[-1].sort_values(ascending=False).iloc[0] == table.iloc[0]["points"]


def test_pontos_de_sprint_entram_no_total():
    df = pd.DataFrame({"round": [1, 2], "driver": ["AAA", "AAA"], "name": ["A", "A"], "team": ["X", "X"],
                       "number": [1, 1], "grid": [1, 2], "position": [1, 3], "status": ["Finished", "Retired"],
                       "points": [25.0, 0.0], "sprint_points": [8.0, None], "race_name": ["a", "b"],
                       "country_code": ["mc", "mc"]})
    row = season.standings(df).iloc[0]
    assert row["points"] == 33 and row["dnfs"] == 1 and row["wins"] == 1
    assert season.driver_races(df, "AAA")["cumulative"].tolist() == [33.0, 33.0]


def test_construtores_e_comparacao():
    df = demo_season(4)
    teams = season.constructors(df)
    assert teams["points"].is_monotonic_decreasing
    assert teams["points"].sum() == df["points"].sum()
    assert teams["wins"].sum() == 4
    assert season.team_progression(df).iloc[-1].sum() == df["points"].sum()
    table = season.standings(df)
    a, b = table.iloc[0]["driver"], table.iloc[1]["driver"]
    cmp = season.compare(table, a, b).set_index("metric")
    assert cmp.loc["Pontos", "better"] == a
    assert cmp.loc["Chegada média", "better"] in (a, b, "")
