from pathlib import Path

from waytempo.core import conquistas
from waytempo.core.trilha import Curriculo

DADOS = Path(__file__).resolve().parent.parent / "data"


def test_curriculo_real_carrega_e_valida():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    assert [f.id for f in c.fases] == [0, 1, 2, 3, 4, 5]
    assert all(f.chefao.requisitos for f in c.fases)
    assert sum(t.horas for t in c.topicos()) > 400


def test_links_sao_https_e_downloads_tem_licenca():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    for t in c.topicos():
        for l in (*t.links, *t.apoio):
            assert l.url.startswith("https://"), l.url
        for d in t.downloads:
            assert d.licenca


def test_conquistas_usam_metricas_existentes():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    ids_trilhas = {f"trilha:{tr.id}" for f in c.fases for tr in f.trilhas}
    ids_req = {f"requisito:{r.id}" for f in c.fases for r in f.chefao.requisitos}
    fixas = {
        "topicos",
        "exercicios",
        "exercism",
        "commits",
        "foco_horas",
        "sequencia",
        "dias_estudados",
        "semanas_cumpridas",
        "cartoes",
        "revisoes",
        "revisoes_seguidas",
        "certificados",
        "nivel",
        "dias_livres",
        "geral",
    }
    fases = {f"fase:{f.id}" for f in c.fases} | {f"chefao:{f.id}" for f in c.fases}
    validas = fixas | fases | ids_trilhas | ids_req
    lista = conquistas.juntar(conquistas.carregar(DADOS / "conquistas.toml"), c.conquistas)
    assert len(lista) == 24
    for x in lista:
        assert x.metrica in validas, x.metrica
        assert (DADOS / "icones" / "conquistas" / f"{x.icone}.svg").exists(), x.icone


def test_roteiro_cobre_todos_os_topicos_na_ordem_dos_requisitos():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    for f in c.fases:
        assert sorted(f.roteiro) == sorted(t.id for t in f.topicos), f.id
        assert f.como_seguir


def test_roteiro_fora_de_ordem_e_recusado(tmp_path):
    import pytest

    (tmp_path / "rota.toml").write_text('id = "x"\n')
    (tmp_path / "fase-0.toml").write_text(
        'id = 0\nnome = "x"\nroteiro = ["b", "a"]\n[[trilhas]]\nid = "t"\nnome = "T"\n'
        '[[trilhas.topicos]]\nid = "a"\ntitulo = "A"\n[[trilhas.topicos]]\nid = "b"\ntitulo = "B"\n'
        '[chefao]\nnome = "c"\nrequisitos = [{ id = "r", titulo = "R" }]\n'
    )
    with pytest.raises(ValueError, match="pré-requisito"):
        Curriculo.carregar(tmp_path)


def test_proximos_seguem_o_roteiro():
    from waytempo.core.trilha import proximo_topico, proximos_topicos

    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    assert [t.id for t in proximos_topicos(c, set(), None, 3)] == [
        "sinapse-dev/cs50-s0",
        "sinapse-dev/cs50-s1",
        "sinapse-dev/cs50-s2",
    ]
    cs50 = {f"sinapse-dev/cs50-s{i}" for i in range(11)}
    assert proximo_topico(c, cs50).id == "sinapse-dev/git-1"
    fase2 = [t.id for t in c.fase(2).ordem()]
    assert fase2.index("sinapse-dev/docker-compose") < fase2.index("sinapse-dev/pg") and fase2.index(
        "sinapse-dev/nest-base"
    ) + 1 == fase2.index("sinapse-dev/bruno")


def test_toda_trilha_tem_onde_pedir_ajuda():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    for f in c.fases:
        for tr in f.trilhas:
            assert tr.ajuda and tr.ajuda.url.startswith("https://"), tr.id


def test_aulas_do_cs50_tem_video_em_ingles_e_portugues():
    c = Curriculo.carregar(DADOS / "rotas" / "sinapse-dev")
    for n in range(10):
        idiomas = {v.idioma for v in c.topico(f"sinapse-dev/cs50-s{n}").videos}
        assert idiomas == {"en", "pt"}, n
    assert len(c.topico("sinapse-dev/ms-dados").videos) == 2
