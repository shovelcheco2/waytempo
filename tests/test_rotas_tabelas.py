from pathlib import Path

import pytest

from scripts.rotas import ossu
from scripts.rotas import tabelas as md
from scripts.rotas import universidade_livre as ul
from scripts.rotas.pacote import gravar
from waytempo.core.trilha import Curriculo

DADOS = Path(__file__).parent / "dados" / "rotas"
OSSU = (DADOS / "ossu.md").read_text(encoding="utf-8")
UL = (DADOS / "universidade-livre.md").read_text(encoding="utf-8")


def topicos(fases):
    return {t["id"]: t for f in fases for tr in f["trilhas"] for t in tr["topicos"]}


def test_secoes_le_tabela_com_e_sem_barras_nas_pontas():
    texto = "## A\n\nx | y\n:-- | :--:\n1 | 2\n\n## B\n| p | q |\n|---|---|\n| 3 | 4 |\n"
    _, a, b = md.secoes(texto)
    assert a.tabelas[0].linhas == [{"x": "1", "y": "2"}]
    assert b.tabelas[0].linhas == [{"p": "3", "q": "4"}]


def test_secoes_ignora_comentarios_html():
    texto = "## A\n<!--\n## B\n| p |\n|---|\n| 1 |\n-->\n"
    assert [s.titulo for s in md.secoes(texto)] == ["", "A"]


@pytest.mark.parametrize(
    ("duracao", "esforco", "esperado"),
    [
        ("14 weeks", "6-10 hours/week", 112.0),
        ("10-12 weeks", "6-10 hours/week", 88.0),
        ("8 weeks", "4–12 hours/week", 64.0),
        ("6 months", "5 hours/week", 130.0),
        ("14 weeks", "-", None),
    ],
)
def test_ossu_horas_usa_a_media_das_faixas(duracao, esforco, esperado):
    assert ossu.horas(duracao, esforco) == esperado


def test_ossu_fases_e_trilhas():
    fases = ossu.fases(OSSU)
    assert [f["id"] for f in fases] == [0, 1, 2]
    assert [tr["nome"] for tr in fases[1]["trilhas"]] == [
        "Core programming",
        "Core systems",
        "Core security",
        "Core applications",
    ]
    assert fases[2]["roteiro"] == ["final-project"]
    assert fases[2]["chefao"]["requisitos"]


def test_ossu_prerequisitos_so_entre_cursos_da_tabela():
    ts = topicos(ossu.fases(OSSU))
    spd = ts["class-based-program-design"]
    assert spd["requer"] == ("systematic-program-design",)
    assert "High School Math" in spd["resumo"]
    assert ts["build-nand-tetris-part-ii"]["requer"] == ("build-nand-tetris",)
    assert ts["operating-systems-three-easy-pieces"]["requer"] == ("build-nand-tetris-part-ii",)
    intro = ts["introduction-computer-science-programming-python"]
    assert intro["requer"] == ()
    assert "high school algebra" in intro["resumo"]


def test_ossu_secao_como_prerequisito_vira_todos_os_cursos_dela():
    ts = topicos(ossu.fases(OSSU))
    assert ts["software-engineering-introduction"]["requer"] == (
        "systematic-program-design",
        "class-based-program-design",
        "programming-languages",
    )
    assert ts["databases-modeling-theory"]["requer"] == ts["software-engineering-introduction"]["requer"]


def test_ossu_escolha_de_um_vira_um_topico():
    ts = topicos(ossu.fases(OSSU))
    t = ts["identifying-security-vulnerabilities-c-c-programming"]
    assert " or " in t["titulo"]
    assert len(t["links"]) == 2
    assert t["horas"] == 20.0


def test_ossu_avancado_e_projeto_viram_opcionais():
    fase = ossu.fases(OSSU)[2]
    titulos = [o["titulo"] for o in fase["opcionais"]]
    assert "Advanced programming · Compilers" in titulos
    assert "Project-oriented · Fullstack Open" in titulos


def test_ossu_grava_e_carrega(tmp_path):
    rota = {**ossu.ROTA, "fonte": {"url": ossu.FONTE_URL, "commit": "0" * 40}}
    pasta = gravar(rota, ossu.fases(OSSU), tmp_path / "ossu-cs", ossu.COPYRIGHT)
    c = Curriculo.carregar(pasta)
    assert c.fase(2).chefao is not None
    assert all(t.horas > 0 for t in c.topicos())


def test_ul_chave_youtube():
    assert ul.chave_youtube("https://www.youtube.com/watch?v=abc&list=PLx") == "list:PLx"
    assert ul.chave_youtube("https://youtube.com/playlist?list=PLy&si=z") == "list:PLy"
    assert ul.chave_youtube("https://youtu.be/abc") == "video:abc"
    assert ul.chave_youtube("https://pt.coursera.org/learn/aprender") is None


def test_ul_etapas_prerequisitos_e_horas():
    duracoes = {
        "list:PLXyWBo_coJnMYO9Na3t-oYsc2X4kPJBWf": {"segundos": 36000.0},
        "list:PLcoJJSvnDgcKpOi_UeneTNTIVOigRQwcn": {"segundos": 43200.0},
        "list:PLndfcZyvAqbofQl2kLLdeWWjCcPlOPnrW": {"segundos": 7200, "estimado": True},
    }
    fases = ul.fases(UL, duracoes)
    assert [f["nome"] for f in fases] == ["1ª etapa", "2ª etapa"]
    ts = topicos(fases)
    assert ts["circuitos-digitais"]["horas"] == 10.0
    assert ts["introducao-ciencia-computacao-python-i"]["horas"] == 12.0
    py2 = ts["introducao-ciencia-computacao-python-ii"]
    assert py2["requer"] == ("introducao-ciencia-computacao-python-i",)
    assert py2["horas"] == 12.0
    assert "Horas estimadas" in py2["resumo"]
    ed = ts["estruturas-dados"]
    assert ed["horas"] == 2.0
    assert "Horas estimadas" in ed["resumo"]
    assert ed["requer"] == ("matematica-discreta", "introducao-ciencia-computacao-python-i")
    lp = ts["linguagens-programacao"]
    assert lp["horas"] == ul.HORAS_ESTIMADAS
    assert "Horas estimadas" in lp["resumo"]


def test_ul_antes_de_comecar_vira_opcional_da_primeira_etapa():
    fases = ul.fases(UL, {})
    assert [o["titulo"] for o in fases[0]["opcionais"]] == ["Aprendendo a aprender"]
    assert "opcionais" not in fases[1]


def test_ul_eletivas_comentadas_ficam_fora():
    assert all("Eletiva" not in t["titulo"] for t in topicos(ul.fases(UL, {})).values())


def test_ul_grava_e_carrega(tmp_path):
    rota = {**ul.ROTA, "fonte": {"url": ul.FONTE_URL, "commit": "0" * 40}}
    pasta = gravar(rota, ul.fases(UL, {}), tmp_path / "ul", ul.COPYRIGHT)
    assert len(Curriculo.carregar(pasta).fases) == 2


def test_parsers_sao_estaveis():
    assert ossu.fases(OSSU) == ossu.fases(OSSU)
    assert ul.fases(UL, {}) == ul.fases(UL, {})
