import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import pytest

from synthetic import demo_race


@pytest.fixture(scope="session")
def race():
    return demo_race()


def make_laps(rows):
    """Monta voltas mínimas: (driver, lap, position, pit_in)."""
    return pd.DataFrame([
        {"driver": d, "lap": lap, "lap_time_s": 90.0, "compound": "MEDIUM", "tyre_life": lap, "stint": 1,
         "pit_in": pit, "pit_out": False, "track_status": "1", "position": pos, "accurate": True}
        for d, lap, pos, pit in rows
    ])


@pytest.fixture
def banco(tmp_path, monkeypatch):
    """Banco temporário com três corridas sintéticas, usado pelo painel nos testes."""
    from f1 import db
    from synthetic import demo_race

    path = tmp_path / "f1.db"
    con = db.connect(path)
    for rnd, seed in enumerate((7, 8, 9), start=1):
        race, results, laps = demo_race(seed=seed)
        race = {**race, "race_id": f"2026-{rnd:02d}", "season": 2026, "round": rnd,
                "name": f"Grande Prêmio {rnd}"}
        db.save_race(con, race, results, laps)
    con.close()
    monkeypatch.setenv("F1_DB", str(path))
    return path
