from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from waytempo.core.escala import Escala, carregar_perfil
from waytempo.core.estado import Estado
from waytempo.core.eventos import Evento, Registro
from waytempo.core.importar import converter, importar
from waytempo.core.trilha import Curriculo
from waytempo.integracoes import backup

PERFIL = carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")

TS = datetime(2027, 3, 2, 15, tzinfo=UTC)
HOJE = date(2027, 3, 10)


def ev(tipo, dados):
    return Evento(tipo, dados, TS, "x", "pc")


@pytest.mark.parametrize(
    "tipo", ["topico_concluido", "topico_reaberto", "atual", "posicao", "anotacao_bonus", "foco", "cartao_criado"]
)
def test_topico_ganha_a_rota(tipo):
    assert converter(ev(tipo, {"topico": "cs50-s0"})).dados["topico"] == "sinapse-dev/cs50-s0"


def test_requisito_e_repo_qualificam_fase_e_requisito():
    r = converter(ev("requisito", {"fase": 2, "requisito": "f2-docker", "feito": True}))
    assert r.dados == {"fase": "sinapse-dev/fase-2", "requisito": "sinapse-dev/f2-docker", "feito": True}
    assert converter(ev("repo_vinculado", {"fase": 0, "repo": "u/r"})).dados == {
        "fase": "sinapse-dev/fase-0",
        "repo": "u/r",
    }


def test_eventos_globais_e_topico_vazio_nao_mudam():
    for e in (
        ev("exercicio", {"id": "cs50-ps0", "fonte": "manual"}),
        ev("conquista", {"id": "primeiro-topico"}),
        ev("escala_ajuste", {"data": "2027-03-05", "tipo": "plantao"}),
        ev("foco", {"segundos": 60, "topico": ""}),
        ev("cartao_criado", {"id": "c1", "frente": "f", "verso": "v", "topico": ""}),
        ev("cartao_editado", {"id": "c1", "frente": "f", "verso": "v"}),
    ):
        assert converter(e) is e


def test_converter_preserva_id_data_e_maquina():
    e = converter(ev("atual", {"topico": "git-1"}))
    assert (e.id, e.ts, e.maquina) == ("x", TS, "pc")


def _sinapse(pasta):
    r = Registro(pasta, "notebook")
    r.adicionar("topico_concluido", {"topico": "cs50-s0"}, TS)
    r.adicionar("requisito", {"fase": 0, "requisito": "f0-repo", "feito": True}, TS)
    r.adicionar("foco", {"segundos": 600, "topico": "cs50-s0", "inicio": TS.isoformat()}, TS)
    Registro(pasta, "desktop").adicionar("atual", {"topico": "cs50-s1"}, TS)


def test_importar_nao_toca_na_origem_e_mantem_uma_pasta_por_maquina(tmp_path):
    _sinapse(tmp_path / "sinapse")
    antes = {p.name: p.read_bytes() for p in (tmp_path / "sinapse").iterdir()}
    assert importar(tmp_path / "sinapse", tmp_path / "v2") == 4
    assert {p.name: p.read_bytes() for p in (tmp_path / "sinapse").iterdir()} == antes
    assert sorted(p.name for p in (tmp_path / "v2").iterdir()) == [
        "importado-desktop.jsonl",
        "importado-notebook.jsonl",
    ]
    reg = Registro(tmp_path / "v2", "leitura")
    assert {e.dados.get("topico") for e in reg.todos()} >= {"sinapse-dev/cs50-s0", "sinapse-dev/cs50-s1"}
    assert {e.maquina for e in reg.todos()} == {"desktop", "notebook"}


def test_importar_de_novo_nao_duplica_nem_muda(tmp_path):
    _sinapse(tmp_path / "sinapse")
    importar(tmp_path / "sinapse", tmp_path / "v2")
    depois = {p.name: p.read_bytes() for p in (tmp_path / "v2").iterdir()}
    assert importar(tmp_path / "sinapse", tmp_path / "v2") == 0
    assert {p.name: p.read_bytes() for p in (tmp_path / "v2").iterdir()} == depois


def test_log_ja_importado_passa_sem_mudar(tmp_path):
    _sinapse(tmp_path / "sinapse")
    importar(tmp_path / "sinapse", tmp_path / "v2")
    importar(tmp_path / "v2", tmp_path / "v2b")
    assert Registro(tmp_path / "v2b", "l").todos() == Registro(tmp_path / "v2", "l").todos()


def test_importar_recusa_mesma_pasta_ou_destino_dentro_da_origem(tmp_path):
    _sinapse(tmp_path / "sinapse")
    with pytest.raises(ValueError):
        importar(tmp_path / "sinapse", tmp_path / "sinapse")
    with pytest.raises(ValueError):
        importar(tmp_path / "sinapse", tmp_path / "sinapse" / "v2")


def test_importar_nao_segue_link_simbolico(tmp_path):
    _sinapse(tmp_path / "sinapse")
    (tmp_path / "v2").mkdir()
    fora = tmp_path / "fora.jsonl"
    fora.write_text("")
    (tmp_path / "v2" / "importado-notebook.jsonl").symlink_to(fora)
    with pytest.raises(ValueError):
        importar(tmp_path / "sinapse", tmp_path / "v2")
    assert fora.read_text() == ""


def test_backup_do_sinapse_entra_qualificado(tmp_path):
    _sinapse(tmp_path / "estudos" / "sync")
    arq = backup.criar(tmp_path / "estudos", tmp_path / "bk")
    backup.importar(arq, tmp_path / "novo")
    reg = Registro(tmp_path / "novo" / "sync", "l")
    assert {e.dados["fase"] for e in reg.todos("requisito")} == {"sinapse-dev/fase-0"}
    assert len(reg) == 4 and all(e.dados["topico"].startswith("sinapse-dev/") for e in reg.todos("topico_concluido"))


def _rota(pasta, rid):
    pasta.mkdir()
    (pasta / "rota.toml").write_text(f'id = "{rid}"\n')
    (pasta / "fase-0.toml").write_text(
        'id = 0\nnome = "F"\n[[trilhas]]\nid = "t"\nnome = "T"\n'
        '[[trilhas.topicos]]\nid = "intro"\ntitulo = "Intro"\nhoras = 1\n'
        '[chefao]\nnome = "C"\nrequisitos = [{ id = "r1", titulo = "R", peso = 10 }]\n'
    )
    return Curriculo.carregar(pasta)


def test_mesmo_id_em_duas_rotas_nao_se_mistura(tmp_path):
    a = _rota(tmp_path / "a", "rota-a")
    b = _rota(tmp_path / "b", "rota-b")
    assert a.topicos()[0].id == "rota-a/intro" and b.topicos()[0].id == "rota-b/intro"
    reg = Registro(tmp_path / "sync", "pc")
    reg.adicionar("topico_concluido", {"topico": "rota-b/intro"}, TS)
    reg.adicionar("requisito", {"fase": "rota-b/fase-0", "requisito": "rota-b/r1", "feito": True}, TS)
    reg.adicionar("repo_vinculado", {"fase": "rota-b/fase-0", "repo": "u/b"}, TS)
    reg.adicionar("foco", {"segundos": 1800, "topico": "rota-b/intro", "inicio": TS.isoformat()}, TS)
    e = Estado(reg, a, Escala(PERFIL), HOJE, datetime(2027, 3, 10, 23, tzinfo=UTC), date(2027, 3, 1))
    assert e.progresso_fase(0) == 0
    assert e.requisitos.get(0, set()) == set() and e.repos == {}
    assert e.vida_chefao(0) == 1
    assert dict(e.minutos_fase) == {} and e.minutos_rota["rota-b"] == 30


def test_id_com_barra_no_curriculo_e_recusado(tmp_path):
    (tmp_path / "rota.toml").write_text('id = "x"\n')
    (tmp_path / "fase-0.toml").write_text(
        'id = 0\nnome = "F"\n[[trilhas]]\nid = "t"\nnome = "T"\n'
        '[[trilhas.topicos]]\nid = "y/intro"\ntitulo = "I"\n[chefao]\nnome = "C"\nrequisitos = []\n'
    )
    with pytest.raises(ValueError, match="barra"):
        Curriculo.carregar(tmp_path)
