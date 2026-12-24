import pandas as pd
import pytest

from f1 import collect, db


def fake_session():
    td = pd.Timedelta
    laps = pd.DataFrame({
        "Driver": ["VER", "VER", "VER", "HAM", "HAM", "HAM"],
        "LapNumber": [1.0, 2.0, 3.0, 1.0, 2.0, 3.0],
        "LapTime": [td(seconds=98.5), td(seconds=84.2), pd.NaT, td(seconds=99.1), td(seconds=84.9), td(seconds=85.3)],
        "Compound": ["soft", "SOFT", "SOFT", "MEDIUM", None, "MEDIUM"],
        "TyreLife": [1.0, 2.0, 3.0, 1.0, 2.0, 3.0],
        "PitInTime": [pd.NaT, pd.NaT, td(seconds=1), pd.NaT, pd.NaT, pd.NaT],
        "PitOutTime": [td(seconds=1), pd.NaT, pd.NaT, pd.NaT, pd.NaT, pd.NaT],
        "TrackStatus": ["1", "1", "12", "1", None, "1"],
        "Position": [1.0, 1.0, 1.0, 2.0, 2.0, float("nan")],
        "IsAccurate": [False, True, False, False, True, True],
    })
    results = pd.DataFrame({
        "Abbreviation": ["VER", "HAM"], "FullName": ["Piloto Um", "Piloto Dois"],
        "TeamName": ["Equipe A", "Equipe B"], "GridPosition": [1.0, 2.0], "Position": [1.0, 2.0],
        "Status": ["Finished", "Finished"], "Points": [25.0, 18.0],
    })

    class Session:
        def __init__(self):
            self.laps, self.results = laps, results
            self.event = {"EventName": "Grande Prêmio de Teste", "Location": "Circuito Teste",
                          "EventDate": pd.Timestamp("2024-09-01")}
            self.loaded = None

        def load(self, **kwargs):
            self.loaded = kwargs

    return Session()


class FakeF1:
    def __init__(self):
        self.session = fake_session()

    def get_session(self, season, rnd, kind):
        assert (season, rnd, kind) == (2024, 16, "R")
        return self.session


def test_normalize_converte_tipos_e_cria_stints():
    s = fake_session()
    laps, results = collect.normalize(s.laps, s.results)
    ver = laps[laps.driver == "VER"].reset_index(drop=True)
    assert ver.loc[0, "lap_time_s"] == 98.5 and pd.isna(ver.loc[2, "lap_time_s"])
    assert list(ver["compound"]) == ["SOFT", "SOFT", "SOFT"]  # tudo em maiúsculas
    assert list(ver["pit_in"]) == [False, False, True] and list(ver["pit_out"]) == [True, False, False]
    assert list(ver["stint"]) == [1, 1, 1]  # a troca de stint só vale na volta seguinte à entrada
    ham = laps[laps.driver == "HAM"].reset_index(drop=True)
    assert ham.loc[1, "compound"] == "UNKNOWN" and ham.loc[1, "track_status"] == ""
    assert results.loc[0, "driver"] == "VER" and results.loc[0, "points"] == 25.0


def test_stint_muda_depois_da_parada():
    s = fake_session()
    s.laps.loc[2, "PitInTime"] = pd.NaT
    s.laps.loc[1, "PitInTime"] = pd.Timedelta(seconds=1)
    laps, _ = collect.normalize(s.laps, s.results)
    assert list(laps[laps.driver == "VER"]["stint"]) == [1, 1, 2]


def test_collect_race_monta_os_metadados_e_grava_no_banco(tmp_path):
    ff1 = FakeF1()
    race, results, laps = collect.collect_race(ff1, 2024, 16)
    assert ff1.session.loaded == {"laps": True, "telemetry": False, "weather": False, "messages": False}
    assert race == {"race_id": "2024-16", "season": 2024, "round": 16, "name": "Grande Prêmio de Teste",
                    "circuit": "Circuito Teste", "date": "2024-09-01", "total_laps": 3}
    con = db.connect(tmp_path / "f1.db")
    db.save_race(con, race, results, laps)
    _, _, back = db.load_race(con, "2024-16")
    assert len(back) == 6 and back["pit_in"].dtype == bool


@pytest.mark.parametrize("text,expected", [
    ("all", [1, 2, 3, 4]), ("2", [2]), ("2-3", [2, 3]), ("3-9", [3, 4]), ("9", []),
])
def test_parse_rounds(text, expected):
    assert collect.parse_rounds(text, [1, 2, 3, 4]) == expected
