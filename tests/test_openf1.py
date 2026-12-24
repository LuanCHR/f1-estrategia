import pandas as pd
import pytest

from f1 import analysis, db, openf1

T0 = pd.Timestamp("2026-03-08 04:00:00", tz="UTC")


def iso(seconds):
    return (T0 + pd.Timedelta(seconds=seconds)).isoformat()


def fake_get(endpoint, **params):
    """Respostas simuladas da OpenF1: 2 pilotos, 6 voltas, uma parada do #1 na volta 3, safety car nas voltas 3 e 4."""
    laps = []
    for number, offset in ((1, 0.0), (44, 1.5)):
        for lap in range(1, 7):
            laps.append({
                "driver_number": number, "lap_number": lap, "date_start": iso(offset + (lap - 1) * 90),
                "lap_duration": None if lap == 1 else 89.0 + (0.1 * number % 1), "is_pit_out_lap": lap == 4 and number == 1,
            })
    data = {
        "meetings": [
            {"meeting_key": 10, "meeting_name": "Testes de pré-temporada", "date_start": "2026-02-10T00:00:00+00:00"},
            {"meeting_key": 20, "meeting_name": "Grande Prêmio B", "date_start": "2026-03-22T00:00:00+00:00",
             "circuit_short_name": "Circuito B"},
            {"meeting_key": 30, "meeting_name": "Grande Prêmio A", "date_start": "2026-03-08T00:00:00+00:00",
             "circuit_short_name": "Circuito A"},
        ],
        "sessions": [{"session_key": 999, "session_name": "Race"}] if params.get("meeting_key") == 30 else [],
        "drivers": [
            {"driver_number": 1, "name_acronym": "AAA", "full_name": "Piloto Um", "team_name": "Equipe X"},
            {"driver_number": 44, "name_acronym": "BBB", "full_name": "Piloto Dois", "team_name": "Equipe Y"},
        ],
        "laps": laps,
        "stints": [
            {"driver_number": 1, "stint_number": 1, "compound": "SOFT", "lap_start": 1, "lap_end": 3, "tyre_age_at_start": 0},
            {"driver_number": 1, "stint_number": 2, "compound": "HARD", "lap_start": 4, "lap_end": 6, "tyre_age_at_start": 2},
            {"driver_number": 44, "stint_number": 1, "compound": "MEDIUM", "lap_start": 1, "lap_end": 6, "tyre_age_at_start": 0},
        ],
        "position": [
            {"driver_number": 1, "date": iso(0), "position": 2}, {"driver_number": 1, "date": iso(200), "position": 1},
            {"driver_number": 44, "date": iso(0), "position": 1}, {"driver_number": 44, "date": iso(200), "position": 2},
        ],
        "session_result": [
            {"driver_number": 1, "position": 1, "dnf": False, "dsq": False, "points": 25},
            {"driver_number": 44, "position": 2, "dnf": False, "dsq": False, "points": 18},
        ],
        "starting_grid": [{"driver_number": 44, "position": 1}, {"driver_number": 1, "position": 2}],
        "race_control": [
            {"date": iso(100), "category": "SafetyCar", "message": "SAFETY CAR DEPLOYED", "lap_number": 3},
            {"date": iso(170), "category": "SafetyCar", "message": "SAFETY CAR IN THIS LAP", "lap_number": 4},
        ],
    }
    return data[endpoint]


def test_calendario_ignora_testes_e_numera_por_data():
    rounds = openf1.list_rounds(fake_get, 2026)
    assert {n: m["meeting_name"] for n, m in rounds.items()} == {1: "Grande Prêmio A", 2: "Grande Prêmio B"}


def test_corrida_vira_o_formato_do_projeto(tmp_path):
    race, results, laps = openf1.collect_race(fake_get, 2026, 1)
    assert race == {"race_id": "2026-01", "season": 2026, "round": 1, "name": "Grande Prêmio A",
                    "circuit": "Circuito A", "date": "2026-03-08", "total_laps": 6,
                    "country": None, "country_code": None}
    one = laps[laps.driver == "AAA"].reset_index(drop=True)
    assert list(one["compound"]) == ["SOFT"] * 3 + ["HARD"] * 3
    assert list(one["tyre_life"]) == [1, 2, 3, 3, 4, 5]  # o segundo jogo de pneus já chegou com 2 voltas
    assert list(one["pit_in"]) == [False, False, True, False, False, False]
    assert list(one["pit_out"]) == [False, False, False, True, False, False]
    assert list(one["stint"]) == [1, 1, 1, 2, 2, 2]
    assert list(one["track_status"]) == ["1", "1", "4", "4", "1", "1"]
    assert pd.isna(one.loc[0, "lap_time_s"]) and not one.loc[0, "accurate"]
    assert one.loc[5, "position"] == 1 and laps[laps.driver == "BBB"].iloc[5]["position"] == 2
    assert list(results["driver"]) == ["AAA", "BBB"]
    assert results.iloc[0][["grid", "position", "status", "points"]].tolist() == [2, 1, "Finished", 25]

    # funciona de ponta a ponta com o banco e as análises
    con = db.connect(tmp_path / "f1.db")
    db.save_race(con, race, results, laps)
    _, back_results, back_laps = db.load_race(con, "2026-01")
    assert analysis_ok(back_results, back_laps)


def analysis_ok(results, laps):
    return not analysis.stints(laps).empty and analysis.summary(results, laps)["winner"] == "AAA"


def test_corrida_sem_sessao_ou_sem_voltas_avisa():
    with pytest.raises(LookupError):
        openf1.collect_race(fake_get, 2026, 2)  # a rodada 2 não tem sessão de corrida na resposta simulada
    with pytest.raises(KeyError):
        openf1.collect_race(fake_get, 2026, 9)


def test_safety_car_sem_aviso_de_fim_conta_so_a_volta_de_inicio():
    control = [{"date": "2026-01-01T00:00:00", "message": "VIRTUAL SAFETY CAR DEPLOYED", "lap_number": 8},
               {"date": "2026-01-01T00:05:00", "message": "VIRTUAL SAFETY CAR DEPLOYED", "lap_number": 12}]
    assert openf1._neutral_laps(control) == {12}


def test_coleta_trata_corrida_sem_dados_como_aviso(tmp_path, monkeypatch, capsys):
    from f1 import collect

    monkeypatch.setattr(openf1, "http_get", fake_get)
    code = collect.main(["--season", "2026", "--rounds", "all", "--db", str(tmp_path / "f1.db")])
    out = capsys.readouterr().out
    assert code == 0
    assert "2026-01: Grande Prêmio A" in out
    assert "2026-02: sem dados" in out and "falhou" not in out
    assert "1 salvas, 1 sem dados, 0 com erro" in out
