import pandas as pd
import pytest

from f1 import db
from synthetic import demo_race


def test_corrida_sintetica_e_deterministica_e_coerente():
    a, b = demo_race(seed=3), demo_race(seed=3)
    assert a[2].equals(b[2]) and a[1].equals(b[1])
    race, results, laps = a
    assert len(results) == 20 and laps["driver"].nunique() == 20
    for _, g in laps.groupby("lap"):  # em cada volta, as posições são 1..n sem repetir
        assert sorted(g["position"]) == list(range(1, len(g) + 1))
    assert list(results["position"]) == list(range(1, 21))
    assert (results[results.status == "Retired"]["points"] == 0).all()
    assert race["name"] == "Grande Prêmio Fictício"


def test_banco_guarda_e_devolve_a_corrida(tmp_path, race):
    info, results, laps = race
    con = db.connect(tmp_path / "f1.db")
    assert db.list_races(con).empty
    meta = {**info, "race_id": "2099-01", "season": 2099, "round": 1}
    db.save_race(con, meta, results, laps)
    assert db.has_race(con, "2099-01")
    back_race, back_results, back_laps = db.load_race(con, "2099-01")
    assert back_race["name"] == info["name"]
    pd.testing.assert_frame_equal(back_laps.reset_index(drop=True), laps[db.LAP_COLUMNS].reset_index(drop=True),
                                  check_dtype=False)
    assert list(back_results["driver"]) == list(results.sort_values("position")["driver"])
    # gravar de novo substitui, não duplica
    db.save_race(con, meta, results, laps)
    assert len(db.list_races(con)) == 1
    assert con.execute("SELECT COUNT(*) FROM laps").fetchone()[0] == len(laps)


def test_carregar_corrida_inexistente(tmp_path):
    con = db.connect(tmp_path / "f1.db")
    with pytest.raises(KeyError):
        db.load_race(con, "nao-existe")
