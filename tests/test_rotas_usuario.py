from datetime import date
from pathlib import Path

import pytest

from waytempo.config import Config
from waytempo.core import catalogo
from waytempo.core.rascunho import HORAS_TOPICO, endereco_cru, montar
from waytempo.core.trilha import Curriculo

RAIZ = Path(__file__).resolve().parent.parent
ROTAS = RAIZ / "data" / "rotas"
EXEMPLO = (Path(__file__).parent / "dados" / "rascunho" / "exemplo.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("url", "cru", "base"),
    [
        (
            "https://github.com/fulano/guia",
            "https://raw.githubusercontent.com/fulano/guia/HEAD/README.md",
            "https://github.com/fulano/guia/blob/HEAD/",
        ),
        (
            "github.com/fulano/guia.git/",
            "https://raw.githubusercontent.com/fulano/guia/HEAD/README.md",
            "https://github.com/fulano/guia/blob/HEAD/",
        ),
        (
            "https://www.github.com/fulano/guia/blob/main/docs/PT.md",
            "https://raw.githubusercontent.com/fulano/guia/main/docs/PT.md",
            "https://github.com/fulano/guia/blob/main/docs/PT.md",
        ),
        (
            "https://github.com/fulano/guia/tree/v2/trilha",
            "https://raw.githubusercontent.com/fulano/guia/v2/trilha/README.md",
            "https://github.com/fulano/guia/blob/v2/trilha/",
        ),
        ("https://exemplo.org/guia.md", "https://exemplo.org/guia.md", "https://exemplo.org/guia.md"),
    ],
)
def test_endereco_cru(url, cru, base):
    assert endereco_cru(url) == (cru, base)


@pytest.mark.parametrize(
    "url", ["ftp://exemplo.org/a.md", "file:///etc/passwd", "https://github.com/fulano/guia/issues"]
)
def test_endereco_cru_recusa(url):
    with pytest.raises(ValueError):
        endereco_cru(url)


@pytest.fixture
def rascunho():
    _cru, base = endereco_cru("https://github.com/fulano/guia/blob/main/README.md")
    return montar(EXEMPLO, "https://github.com/fulano/guia", base)


def test_rascunho_vira_fases_trilhas_e_topicos(rascunho):
    r = rascunho
    assert r.rota["nome"] == "Trilha de Exemplo"
    assert [f["nome"] for f in r.fases] == ["Fundamentos", "Prática"]
    assert r.ignoradas == ["Sumário", "Licença", "Contribuindo"]
    fund, prat = r.fases
    assert fund["descricao"] == "Primeiro passo: lógica e uma linguagem."
    assert [tr["nome"] for tr in fund["trilhas"]] == ["Fundamentos", "Ferramentas"]
    assert [tr["nome"] for tr in prat["trilhas"]] == ["Prática"]
    titulos = [t["titulo"] for f in r.fases for tr in f["trilhas"] for t in tr["topicos"]]
    assert titulos == [
        "Lógica de programação - curso curto",
        "Variáveis e tipos: aula 1 e aula 2",
        "Terminal",
        "Git básico",
        "Git de novo",
        "Calculadora",
        "Lista de tarefas",
        "Banco de dados",
        "Revisão",
    ]
    assert r.n_topicos == 9


def test_rascunho_links_e_horas(rascunho):
    topicos = {t["id"]: t for f in rascunho.fases for tr in f["trilhas"] for t in tr["topicos"]}
    assert [x["url"] for x in topicos["variaveis-e-tipos-aula-1-e-aula-2"]["links"]] == [
        "https://exemplo.org/var1",
        "https://github.com/fulano/guia/blob/main/docs/var2.md",
    ]
    assert topicos["revisao"]["links"][0]["url"] == "https://exemplo.org/revisao"
    assert topicos["lista-de-tarefas"]["links"][0]["url"] == "https://exemplo.org/tarefas"
    todas = [x["url"] for t in topicos.values() for x in t["links"]]
    assert not any(u.endswith(("/nao", "/mit", "/issue", "/ci")) for u in todas)
    assert all(t["horas"] == HORAS_TOPICO and t["nota"] == "Horas estimadas" for t in topicos.values())


def test_rascunho_grava_e_carrega_como_rota(rascunho, tmp_path):
    from waytempo.core.pacote_rota import escrever

    escrever(tmp_path / "meu-x", {**rascunho.rota, "id": "meu-x"}, rascunho.fases)
    cur = Curriculo.carregar(tmp_path / "meu-x")
    assert cur.origem.fonte_url == "https://github.com/fulano/guia" and not cur.origem.fonte_commit
    assert cur.origem.licenca and cur.origem.atribuicao
    assert all(f.chefao is None for f in cur.fases)
    assert len(cur.topicos()) == 9


def test_markdown_sem_titulos_vira_uma_fase():
    r = montar("Lista solta\n\n- [A](https://a.org)\n- [B](https://b.org)\n", "https://exemplo.org/x.md")
    assert len(r.fases) == 1 and r.n_topicos == 2
    assert r.rota["nome"] == "Rota importada"


def test_markdown_sem_links_nao_tem_topicos():
    assert montar("# T\n\n## A\n\ntexto\n", "https://exemplo.org/x.md").n_topicos == 0


def test_rascunho_corta_no_limite(monkeypatch):
    monkeypatch.setattr("waytempo.core.rascunho.MAX_TOPICOS", 3)
    texto = "## A\n" + "".join(f"- [T{i}](https://a.org/{i})\n" for i in range(5))
    r = montar(texto, "https://a.org")
    assert r.n_topicos == 3 and r.cortado


def test_embutidas_nao_usam_o_prefixo_do_usuario():
    assert not any(catalogo.e_do_usuario(p.parent.name) for p in ROTAS.glob("*/rota.toml"))


def test_novo_id_prefixa_e_desvia_de_colisao():
    assert catalogo.novo_id("Guia de C++!", set()) == "meu-guia-de-c"
    assert catalogo.novo_id("Guia", {"meu-guia", "meu-guia-2"}) == "meu-guia-3"
    assert catalogo.novo_id("", set()) == "meu-rota"


def _gravar(pasta: Path, rid: str, nome: str) -> None:
    from waytempo.core.pacote_rota import escrever

    r = montar("## F\n- [A](https://a.org)\n", "https://a.org")
    escrever(pasta / rid, {**r.rota, "id": rid, "nome": nome}, r.fases)


def test_listar_inclui_rotas_do_usuario_primeiro(tmp_path):
    _gravar(tmp_path, "meu-b", "Beta")
    _gravar(tmp_path, "meu-a", "Alfa")
    (tmp_path / "meu-quebrada").mkdir()
    (tmp_path / "meu-quebrada" / "rota.toml").write_text("isto não é toml [")
    _gravar(tmp_path, "sem-prefixo", "Ignorada")
    rotas = catalogo.listar(ROTAS, "pt-BR", tmp_path)
    assert [r.id for r in rotas[:2]] == ["meu-a", "meu-b"]
    assert all(r.do_usuario for r in rotas[:2]) and not any(r.do_usuario for r in rotas[2:])
    assert {r.id for r in rotas[2:]} == {r.id for r in catalogo.listar(ROTAS)}
    assert catalogo.listar(ROTAS, "pt-BR") == rotas[2:]


@pytest.fixture
def servico(tmp_path, monkeypatch):
    monkeypatch.setattr("waytempo.servico.DIR_DADOS", tmp_path / "dados")
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", tmp_path / "escala.toml")
    est = tmp_path / "Estudos"
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        '[geral]\ninicio = "2027-03-01"\nmaquina = "teste"\nidioma = "pt-BR"\n[pastas]\n'
        + "".join(
            f'{k} = "{est / k}"\n' for k in ("estudos", "anotacoes", "materiais", "certificados", "backups", "projetos")
        )
    )
    from waytempo.servico import Servico

    return Servico(Config(cfg), hoje=lambda: date(2027, 3, 16))


def test_servico_grava_troca_e_remove_rota_do_usuario(servico, rascunho):
    rid = servico.gravar_rota_usuario(rascunho.rota, rascunho.fases)
    assert rid == "meu-trilha-de-exemplo"
    assert servico.gravar_rota_usuario(rascunho.rota, rascunho.fases) == "meu-trilha-de-exemplo-2"
    assert servico.catalogo()[0].id == rid
    servico.trocar_rota(rid)
    assert servico.curriculo.rota == rid
    with pytest.raises(ValueError, match="rota atual"):
        servico.remover_rota(rid)
    with pytest.raises(ValueError):
        servico.remover_rota("ossu-cs")
    servico.remover_rota("meu-trilha-de-exemplo-2")
    assert "meu-trilha-de-exemplo-2" not in {r.id for r in servico.catalogo()}


def test_rota_do_usuario_quebrada_volta_para_a_padrao(servico, rascunho):
    rid = servico.gravar_rota_usuario(rascunho.rota, rascunho.fases)
    servico.trocar_rota(rid)
    (servico.pasta_rota(rid) / "fase-1.toml").write_text("quebrado [")
    servico._carregar_rota()
    assert servico.curriculo.rota == catalogo.rota_padrao("pt-BR")


def test_nova_versao_recarrega_a_atual_e_desfaz(servico, rascunho):
    rid = servico.gravar_rota_usuario(rascunho.rota, rascunho.fases)
    servico.trocar_rota(rid)
    assert not servico.tem_versao_anterior(rid)
    rota = {**rascunho.rota, "nome": "Arrumada", "versao": "2"}
    servico.nova_versao_rota(rid, rota, rascunho.fases)
    assert servico.curriculo.nome == "Arrumada" and servico.tem_versao_anterior(rid)
    servico.desfazer_versao_rota(rid)
    assert servico.curriculo.nome == "Trilha de Exemplo" and not servico.tem_versao_anterior(rid)


@pytest.mark.parametrize("pedaco", ["[", "[a](", "<", "![", "<!--", "*_"])
def test_rascunho_linear_em_linhas_patologicas(pedaco):
    import time

    t = time.monotonic()
    montar("# T\n## Fase\n- " + pedaco * 200_000 + "\n- [Ok](https://a.org)\n", "https://a.org")
    assert time.monotonic() - t < 1


def test_comentario_sem_fim_descarta_o_resto():
    r = montar("## F\n- [A](https://a.org)\n<!-- \n- [B](https://b.org)\n", "https://a.org")
    assert r.n_topicos == 1


def test_pasta_da_rota_recusa_id_de_usuario_invalido(tmp_path):
    assert catalogo.pasta_da_rota("meu-ok-2", tmp_path / "e", tmp_path / "u") == tmp_path / "u" / "meu-ok-2"
    for rid in ("meu-../x", "meu-a/b", "meu-", "meu-A"):
        with pytest.raises(ValueError):
            catalogo.pasta_da_rota(rid, tmp_path / "e", tmp_path / "u")


ROTA_BOA = 'id = "meu-a"\nnome = "a"\nversao = "1"\nidioma = "pt-BR"\n'
FASE_BOA = (
    'id = 1\nnome = "f"\n[[trilhas]]\nid = "t"\nnome = "t"\n[[trilhas.topicos]]\nid = "a"\ntitulo = "a"\nhoras = 2\n'
)


@pytest.mark.parametrize(
    ("rota", "fase"),
    [
        ('nome = 5\nid = "meu-a"\n', FASE_BOA),
        ('id = "meu-a"\nfonte = "x"\n', FASE_BOA),
        ('id = "meu-a"\nnome = ["a"]\n', FASE_BOA),
        ('id = "meu-a"\nnome = "a"\nfonte = { url = 3 }\n', FASE_BOA),
        ('id = "meu-a"\nnome = "a"\n[[conquista]]\nid = 1\n', FASE_BOA),
        (ROTA_BOA, 'id = 1\nnome = "f"\ntrilhas = "x"\n'),
        (ROTA_BOA, 'id = "x"\nnome = "f"\n'),
        (ROTA_BOA, FASE_BOA.replace('titulo = "a"', "titulo = 3")),
        (ROTA_BOA, FASE_BOA + 'links = ["http://x"]\n'),
        (ROTA_BOA, 'id = 1\nnome = "f"\nroteiro = [1]\n'),
    ],
)
def test_rota_do_usuario_malformada_nao_quebra(tmp_path, monkeypatch, rota, fase):
    pasta = tmp_path / "dados" / "rotas" / "meu-a"
    pasta.mkdir(parents=True)
    (pasta / "rota.toml").write_text(rota)
    (pasta / "fase-1.toml").write_text(fase)
    assert catalogo.carregar_do_usuario(pasta) is None
    assert not any(r.do_usuario for r in catalogo.listar(ROTAS, "pt-BR", pasta.parent))
    monkeypatch.setattr("waytempo.servico.DIR_DADOS", tmp_path / "dados")
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", tmp_path / "escala.toml")
    cfg = Config(tmp_path / "config.toml")
    cfg.definir("geral", "idioma", "pt-BR")
    cfg.definir("geral", "rota", "meu-a")
    for k in ("estudos", "anotacoes", "materiais", "certificados", "backups", "projetos"):
        cfg.definir("pastas", k, str(tmp_path / "Estudos" / k))
    from waytempo.servico import Servico

    assert Servico(cfg).curriculo.rota == catalogo.rota_padrao("pt-BR")


def test_rota_do_usuario_boa_carrega(tmp_path):
    pasta = tmp_path / "meu-a"
    pasta.mkdir()
    (pasta / "rota.toml").write_text(ROTA_BOA)
    (pasta / "fase-1.toml").write_text(FASE_BOA)
    assert catalogo.carregar_do_usuario(pasta).nome == "a"
