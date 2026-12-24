import numpy as np
import pandas as pd

from f1 import analysis
from tests.conftest import make_laps


def test_clean_laps_tira_boxes_largada_safety_car_e_voltas_imprecisas():
    laps = make_laps([("AAA", n, 1, False) for n in range(1, 9)])
    laps.loc[laps.lap == 3, "pit_in"] = True
    laps.loc[laps.lap == 4, "pit_out"] = True
    laps.loc[laps.lap == 5, "track_status"] = "4"
    laps.loc[laps.lap == 6, "accurate"] = False
    laps.loc[laps.lap == 7, "lap_time_s"] = np.nan
    assert list(analysis.clean_laps(laps)["lap"]) == [2, 8]  # a volta 1 também sai


def test_stints_e_paradas():
    race_laps = make_laps([("AAA", n, 1, n == 3) for n in range(1, 7)])
    race_laps["stint"] = [1, 1, 1, 2, 2, 2]
    race_laps["compound"] = ["SOFT"] * 3 + ["HARD"] * 3
    stints = analysis.stints(race_laps)
    assert list(stints["compound"]) == ["SOFT", "HARD"]
    assert list(stints["laps"]) == [3, 3]
    stops = analysis.pit_stops(race_laps)
    assert stops.iloc[0].to_dict() == {"driver": "AAA", "lap": 3, "from_compound": "SOFT", "to_compound": "HARD"}


def test_undercut_que_funcionou_e_que_nao_funcionou():
    # B está na frente de A; A para na volta 3, B na 5. Duas voltas depois (7), A passou B.
    ok = make_laps(
        [("A", n, 2, n == 3) for n in range(1, 9)] + [("B", n, 1, n == 5) for n in range(1, 9)]
    )
    ok.loc[(ok.driver == "A") & (ok.lap >= 6), "position"] = 1
    ok.loc[(ok.driver == "B") & (ok.lap >= 6), "position"] = 2
    result = analysis.undercuts(ok)
    assert len(result) == 1 and bool(result.iloc[0]["worked"]) is True
    assert result.iloc[0]["attacker"] == "A" and result.iloc[0]["defender"] == "B"

    fail = make_laps(
        [("A", n, 2, n == 3) for n in range(1, 9)] + [("B", n, 1, n == 5) for n in range(1, 9)]
    )
    assert bool(analysis.undercuts(fail).iloc[0]["worked"]) is False


def test_undercut_ignora_quem_lidera_e_rival_que_nao_para_logo():
    leader = make_laps([("A", n, 1, n == 3) for n in range(1, 9)])
    assert analysis.undercuts(leader).empty
    late = make_laps([("A", n, 2, n == 3) for n in range(1, 20)] + [("B", n, 1, n == 15) for n in range(1, 20)])
    assert analysis.undercuts(late).empty  # B só para 12 voltas depois


def test_degradacao_recupera_a_inclinacao_e_desconta_combustivel(race):
    _, _, laps = race
    deg = analysis.tyre_degradation(laps).set_index("compound")["seconds_per_lap"]
    assert abs(deg["SOFT"] - 0.095) < 0.02
    assert abs(deg["MEDIUM"] - 0.055) < 0.02
    assert abs(deg["HARD"] - 0.032) < 0.02
    assert deg["SOFT"] > deg["MEDIUM"] > deg["HARD"]
    sem_ajuste = analysis.tyre_degradation(laps, fuel_effect=0.0).set_index("compound")["seconds_per_lap"]
    assert (sem_ajuste < deg).all()  # sem descontar o combustível, o desgaste parece menor


def test_ritmo_contra_resultado(race):
    _, results, laps = race
    pace = analysis.race_pace(results, laps)
    assert set(pace["pace_rank"]) == set(range(1, len(pace) + 1))
    assert (pace["delta"] == pace["position"] - pace["pace_rank"]).all()
    assert pace["gap"].min() == 0
    assert list(pace["position"]) == sorted(pace["position"])


def test_ritmo_ignora_piloto_com_poucas_voltas_limpas(race):
    _, results, laps = race
    few = laps[laps["driver"] == results.iloc[0]["driver"]].head(3)
    pace = analysis.race_pace(results, pd.concat([laps[laps["driver"] != few.iloc[0]["driver"]], few]))
    assert few.iloc[0]["driver"] not in set(pace["driver"])


def test_voltas_neutralizadas_so_quando_metade_do_grid_esta_sob_bandeira(race):
    _, _, laps = race
    assert analysis.neutralized_laps(laps) == [21, 22, 23]
    one = laps.copy()
    one["track_status"] = "1"
    one.loc[(one.driver == "BRA") & (one.lap == 10), "track_status"] = "4"
    assert analysis.neutralized_laps(one) == []


def test_resumo_e_formato_de_tempo(race):
    _, results, laps = race
    info = analysis.summary(results, laps)
    assert info["drivers"] == 20 and info["laps"] == 52 and info["winner"] == results.iloc[0]["driver"]
    assert analysis.fmt_time(83.456) == "1:23.456"
    assert analysis.fmt_time(None) == "-"
