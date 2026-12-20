from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from waytempo.core import regras
from waytempo.core.conquistas import Conquista, avaliar, desbloqueadas
from waytempo.core.escala import Escala, carregar_perfil
from waytempo.core.estado import Estado
from waytempo.core.eventos import Registro
from waytempo.core.trilha import Curriculo, chefao_acordado, progresso_fase, topico_disponivel

PERFIL = carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")

SEG = date(2027, 3, 8)


def local(d: date, h=20, m=0):
    return datetime(d.year, d.month, d.day, h, m).astimezone()


def estado(tmp_path, curriculo, eventos=(), hoje=SEG + timedelta(days=2)):
    reg = Registro(tmp_path / "sync", "teste")
    for tipo, dados, ts in eventos:
        reg.adicionar(tipo, dados, ts)
    return Estado(reg, curriculo, Escala(PERFIL), hoje, local(hoje, 23), SEG)


def test_prerequisitos_padrao_e_explicitos(curriculo):
    a2 = curriculo.topico("teste/a2")
    c1 = curriculo.topico("teste/c1")
    assert a2.requer == ("teste/a1",)
    assert not topico_disponivel(a2, set())
    assert topico_disponivel(a2, {"teste/a1"})
    assert not topico_disponivel(c1, {"teste/a2"})
    assert topico_disponivel(c1, {"teste/a2", "teste/b1"})


def test_progresso_ponderado_por_horas(curriculo):
    f0 = curriculo.fase(0)
    assert progresso_fase(f0, {"teste/a1"}) == pytest.approx(0.4)
    assert progresso_fase(f0, {"teste/a1", "teste/a2", "teste/b1"}) == 1


def test_chefao_acorda_com_fase_anterior_em_80(curriculo):
    assert chefao_acordado(curriculo, 0, set())
    assert not chefao_acordado(curriculo, 1, {"teste/a1"})
    assert chefao_acordado(curriculo, 1, {"teste/a1", "teste/a2"})


def test_curriculo_rejeita_prerequisito_inexistente(tmp_path):
    (tmp_path / "rota.toml").write_text('id = "x"\n')
    (tmp_path / "fase-0.toml").write_text(
        'id=0\nnome="x"\n[[trilhas]]\nid="t"\nnome="t"\n[[trilhas.topicos]]\nid="x"\ntitulo="x"\nrequer=["nada"]\n'
        '[chefao]\nnome="c"\nrequisitos=[{id="r",titulo="r"}]\n'
    )
    with pytest.raises(ValueError):
        Curriculo.carregar(tmp_path)


def test_registro_mescla_maquinas_e_ignora_duplicados(tmp_path):
    a = Registro(tmp_path, "notebook")
    b = Registro(tmp_path, "desktop")
    a.adicionar("topico_concluido", {"topico": "a1"}, local(SEG, 10))
    b.adicionar("topico_concluido", {"topico": "a2"}, local(SEG, 9))
    linha = a.arquivo.read_text()
    (tmp_path / "copia.jsonl").write_text(linha)
    c = Registro(tmp_path, "notebook")
    assert [e.dados["topico"] for e in c.todos()] == ["a2", "a1"]


def test_registro_ignora_linha_corrompida(tmp_path):
    (tmp_path / "x.jsonl").write_text("{quebrado\n")
    assert len(Registro(tmp_path, "x")) == 0


def test_xp_de_topico_nao_duplica_ao_reabrir(tmp_path, curriculo):
    ev = [
        ("topico_concluido", {"topico": "teste/a1"}, local(SEG)),
        ("topico_reaberto", {"topico": "teste/a1"}, local(SEG, 21)),
        ("topico_concluido", {"topico": "teste/a1"}, local(SEG, 22)),
    ]
    e = estado(tmp_path, curriculo, ev)
    assert e.xp == regras.XP["topico"]


def test_exercicio_vale_mais_que_leitura_e_evidencia_da_bonus(tmp_path, curriculo):
    ev = [
        ("exercicio", {"id": "a1-ex", "fonte": "manual"}, local(SEG)),
        ("exercicio", {"id": "x2", "fonte": "manual", "evidencia": "aprendi laço for"}, local(SEG)),
    ]
    e = estado(tmp_path, curriculo, ev)
    assert e.xp == 25 + 38
    assert e.xp > regras.XP["topico"] * 2


def test_exercism_por_dificuldade(tmp_path, curriculo):
    ev = [("exercicio", {"id": "ts/two-fer", "fonte": "exercism", "dificuldade": "hard"}, local(SEG))]
    assert estado(tmp_path, curriculo, ev).xp == 50


def test_foco_em_blocos_de_25_minutos_por_dia(tmp_path, curriculo):
    ev = [
        ("foco", {"inicio": local(SEG, 19).isoformat(), "segundos": 20 * 60, "topico": "teste/a1"}, local(SEG, 19, 20)),
        ("foco", {"inicio": local(SEG, 21).isoformat(), "segundos": 31 * 60, "topico": "teste/a1"}, local(SEG, 21, 31)),
    ]
    e = estado(tmp_path, curriculo, ev)
    assert e.minutos[SEG] == 51
    assert e.xp == 2 * regras.XP["foco_bloco"]
    assert e.minutos_fase["teste/fase-0"] == 51


def test_commits_tem_teto_diario(tmp_path, curriculo):
    ev = [("commit", {"repo": "r", "sha": str(i), "data": "2027-03-08T10:00:00Z"}, local(SEG)) for i in range(10)]
    assert estado(tmp_path, curriculo, ev).xp == regras.XP["commit_teto_dia"]


def test_revisoes_zeradas_dao_bonus_uma_vez_por_dia(tmp_path, curriculo):
    ev = [
        ("cartao_criado", {"id": "c1", "frente": "f", "verso": "v"}, local(SEG, 8)),
        ("cartao_criado", {"id": "c2", "frente": "f", "verso": "v"}, local(SEG, 8)),
        ("revisao", {"cartao": "c1", "nota": "bom"}, local(SEG, 20)),
        ("revisao", {"cartao": "c2", "nota": "bom"}, local(SEG, 20, 1)),
    ]
    e = estado(tmp_path, curriculo, ev)
    assert e.revisoes_zeradas == {SEG}
    assert e.xp == regras.XP["revisoes_zeradas"]


def test_chefao_derrotado(tmp_path, curriculo):
    ev = [
        ("requisito", {"fase": "teste/fase-0", "requisito": "teste/ra"}, local(SEG)),
        ("requisito", {"fase": "teste/fase-0", "requisito": "teste/rb"}, local(SEG, 21)),
    ]
    e = estado(tmp_path, curriculo, ev)
    assert e.vida_chefao(0) == 0
    assert e.xp == 50 + 150 + regras.XP["chefao_derrotado"]


def test_fase_sem_rota_e_ignorada_sem_quebrar(tmp_path, curriculo):
    e = estado(
        tmp_path,
        curriculo,
        [
            ("requisito", {"fase": 0, "requisito": "teste/ra"}, local(SEG)),
            ("repo_vinculado", {"fase": "0", "repo": "u/r"}, local(SEG)),
        ],
    )
    assert e.requisitos.get(0, set()) == set() and e.repos == {}


def test_vida_do_chefao_diminui_por_peso(tmp_path, curriculo):
    e = estado(tmp_path, curriculo, [("requisito", {"fase": "teste/fase-0", "requisito": "teste/ra"}, local(SEG))])
    assert e.vida_chefao(0) == pytest.approx(0.75)


def test_nunca_perde_xp(tmp_path, curriculo):
    ev = [("topico_concluido", {"topico": "a1"}, local(SEG))]
    antes = estado(tmp_path / "1", curriculo, ev, hoje=SEG).xp
    depois = estado(tmp_path / "2", curriculo, ev, hoje=SEG + timedelta(days=60)).xp
    assert depois >= antes


def test_compras_descontam_moedas(tmp_path, curriculo):
    blocos = [("foco", {"inicio": local(SEG, 19).isoformat(), "segundos": 100 * 60}, local(SEG, 21))]
    compra = [("compra", {"item": "dia_livre", "data": "2027-03-13", "preco": 5}, local(SEG, 22))]
    e = estado(tmp_path, curriculo, blocos + compra)
    assert e.moedas == 4 * regras.MOEDAS["foco_bloco"] - 5
    assert e.planejador.dia(date(2027, 3, 13)).meta == 0


def test_niveis():
    assert regras.nivel_de_xp(0) == 1
    assert regras.nivel_de_xp(44) == 1
    assert regras.nivel_de_xp(45) == 2
    assert regras.nivel_de_xp(regras.xp_total_para_nivel(30)) == 30


def test_previsao_usa_ritmo_real(tmp_path, curriculo):
    ev = [
        (
            "foco",
            {"inicio": local(SEG + timedelta(days=i), 19).isoformat(), "segundos": 60 * 60},
            local(SEG + timedelta(days=i), 20),
        )
        for i in range(14)
    ]
    e = estado(tmp_path, curriculo, ev, hoje=SEG + timedelta(days=13))
    p = e.previsao()
    assert p.horas_semana == pytest.approx(7)
    assert p.horas_restantes == 10
    assert p.data == SEG + timedelta(days=13 + 10)


def test_conquistas_por_metrica():
    cs = [
        Conquista("c", "Primeiro commit", "", "comum", "commits", 1),
        Conquista("e", "100", "", "epica", "exercism", 100),
    ]
    m = {"commits": 3, "exercism": 40}
    assert desbloqueadas(cs, m) == {"c"}
    assert avaliar(cs, m)["e"] == pytest.approx(0.4)
