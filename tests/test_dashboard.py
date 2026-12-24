from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")


def abrir():
    return AppTest.from_file(APP, default_timeout=90).run()


def textos(at):
    return " ".join(m.value for m in at.markdown)


def test_sem_banco_o_painel_explica_como_coletar(tmp_path, monkeypatch):
    monkeypatch.setenv("F1_DB", str(tmp_path / "vazio.db"))
    at = abrir()
    assert not at.exception
    assert "Ainda não há corridas no banco" in textos(at)
    assert "python -m f1.collect" in at.code[0].value


def test_painel_abre_a_corrida_sem_erros(banco):
    at = abrir()
    assert not at.exception
    for trecho in ("Estratégia de pneus", "Da largada à chegada", "Quem foi mais rápido",
                   "O que cada pneu perde por volta", "Posição volta a volta", "Undercuts"):
        assert trecho in textos(at)
    assert 'class="podium-row"' in textos(at) and 'class="results"' in textos(at)
    assert 'class="fl"' in textos(at)  # volta mais rápida marcada


def test_painel_troca_o_piloto_em_destaque(banco):
    at = abrir()
    piloto = at.selectbox[1]
    outro = piloto.options[3].split(",")[0]  # as opções aparecem como "COD, Nome"
    piloto.set_value(outro).run()
    assert not at.exception
    assert at.selectbox[1].value == outro


def test_tela_da_temporada_e_o_cabecalho_acompanha_o_piloto(banco):
    at = abrir()
    at.segmented_control[0].set_value("Temporada").run()
    assert not at.exception
    for trecho in ("Líder do campeonato", "Pontos ao longo da temporada", "Comparar dois pilotos",
                   "Corrida a corrida", "Classificação de pilotos"):
        assert trecho in textos(at)
    assert len(at.selectbox) == 2
    at.selectbox[0].select_index(3).run()
    assert "4º no campeonato" in textos(at)


def test_tela_das_equipes_e_o_cabecalho_acompanha_a_equipe(banco):
    at = abrir()
    at.segmented_control[0].set_value("Equipes").run()
    assert not at.exception
    assert "Classificação de construtores" in textos(at)
    at.selectbox[0].select_index(2).run()
    assert "3º entre os construtores" in textos(at)
