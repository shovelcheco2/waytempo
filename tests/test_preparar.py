import copy
import json
import tomllib
from pathlib import Path

import pytest

from waytempo.core import preparar
from waytempo.core.pacote_rota import escrever
from waytempo.core.rascunho import montar as montar_rascunho
from waytempo.core.trilha import Curriculo

EXEMPLO = (Path(__file__).parent / "dados" / "rascunho" / "exemplo.md").read_text(encoding="utf-8")

RESPOSTA = {
    "resumo": "Primeiro o terminal e o Git, depois lógica, depois projetos.",
    "fases": [
        {
            "nome": "Ferramentas",
            "descricao": "O básico do ambiente.",
            "como_seguir": "Faça na ordem.",
            "roteiro": ["terminal", "git-basico", "git-de-novo"],
            "trilhas": [{"nome": "Terminal e Git", "topicos": ["terminal", "git-basico", "git-de-novo"]}],
        },
        {
            "nome": "Lógica",
            "descricao": "Pensar como programa.",
            "trilhas": [
                {
                    "nome": "Lógica",
                    "topicos": ["logica-de-programacao-curso-curto", "variaveis-e-tipos-aula-1-e-aula-2"],
                }
            ],
        },
        {
            "nome": "Projetos",
            "trilhas": [
                {"nome": "Projetos", "topicos": ["calculadora", "lista-de-tarefas", "banco-de-dados", "revisao"]}
            ],
            "chefao": {
                "nome": "Aplicativo de tarefas",
                "descricao": "Um app publicado.",
                "requisitos": [
                    {"titulo": "Repositório vinculado", "auto": "repo"},
                    {"titulo": "Vinte commits", "auto": "commits:20", "peso": 2},
                    {"titulo": "Mostrar para alguém", "auto": ""},
                ],
            },
        },
    ],
    "topicos": {
        "git-basico": {"horas": 3, "requer": ["terminal"]},
        "git-de-novo": {"requer": ["git-basico"], "links": ["https://exemplo.org/git-2"]},
        "terminal": {"requer": []},
        "calculadora": {"horas": 6, "requer": ["logica-de-programacao-curso-curto"]},
        "variaveis-e-tipos-aula-1-e-aula-2": {"links": ["https://exemplo.org/var1"]},
    },
}


@pytest.fixture
def rota(tmp_path):
    r = montar_rascunho(EXEMPLO, "https://github.com/fulano/guia", "https://github.com/fulano/guia/blob/main/")
    pasta = escrever(tmp_path / "meu-guia", {**r.rota, "id": "meu-guia"}, r.fases)
    return Curriculo.carregar(pasta), tomllib.loads((pasta / "rota.toml").read_text(encoding="utf-8"))


def test_mensagens_levam_o_rascunho_compacto(rota):
    cur, _toml = rota
    msgs = preparar.mensagens(cur, "Arrumar emprego", "iniciante", 6)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert "pt-BR" in msgs[0]["content"] and '"auto"' in msgs[0]["content"]
    usuario = msgs[1]["content"]
    assert "Arrumar emprego" in usuario and "Horas por semana: 6" in usuario
    dados = json.loads(usuario.split("Rascunho:\n", 1)[1])
    ids = [t["id"] for f in dados["fases"] for tr in f["trilhas"] for t in tr["topicos"]]
    assert "git-basico" in ids and not any("/" in i for i in ids)
    assert dados["fases"][0]["trilhas"][0]["topicos"][0]["links"] == ["https://exemplo.org/logica"]


def test_resposta_valida_monta_rota_e_diferenca(rota, tmp_path):
    cur, toml = rota
    p = preparar.montar(cur, toml, RESPOSTA)
    assert p.rota["versao"] == "2" and p.rota["descricao"] == RESPOSTA["resumo"]
    assert [f.nome for f in p.curriculo.fases] == ["Ferramentas", "Lógica", "Projetos"]
    topicos = {t.id: t for t in p.curriculo.topicos()}
    assert topicos["meu-guia/terminal"].requer == ()
    assert topicos["meu-guia/git-basico"].horas == 3
    assert [lk.url for lk in topicos["meu-guia/variaveis-e-tipos-aula-1-e-aula-2"].links] == [
        "https://exemplo.org/var1"
    ]
    chefao = p.curriculo.fases[2].chefao
    assert [r.auto for r in chefao.requisitos] == ["repo", "commits:20", ""]
    d = p.diferenca
    assert d.fases_antes == ["Fundamentos", "Prática"] and len(d.fases_depois) == 3
    assert ("Lógica de programação - curso curto", "1 · Fundamentos", "2 · Lógica") in d.movidos
    assert not any(m[0] == "Terminal" for m in d.movidos)
    assert ("Calculadora", ["Lógica de programação - curso curto"]) in d.requisitos
    assert ("Calculadora", 2.0, 6.0) in d.horas
    assert d.horas_antes == 18 and d.horas_depois == 23
    assert d.chefoes == [("Projetos", "Aplicativo de tarefas", 3)]


def test_gravada_e_recarregada_mantem_requer_vazio(rota, tmp_path):
    cur, toml = rota
    p = preparar.montar(cur, toml, RESPOSTA)
    escrever(tmp_path / "meu-guia", p.rota, p.fases, manter=frozenset({"requer"}))
    recarregada = {t.id: t for t in Curriculo.carregar(tmp_path / "meu-guia").topicos()}
    assert recarregada["meu-guia/terminal"].requer == ()
    assert recarregada["meu-guia/revisao"].requer == ()


def _alterada(f):
    r = copy.deepcopy(RESPOSTA)
    f(r)
    return r


@pytest.mark.parametrize(
    ("mudar", "erro"),
    [
        (lambda r: r["fases"][0]["trilhas"][0]["topicos"].append("inventado"), "não está no rascunho: inventado"),
        (lambda r: r["topicos"].update({"inventado": {"horas": 1}}), "não está no rascunho: inventado"),
        (lambda r: r["topicos"]["terminal"].update({"links": ["https://exemplo.org/falso"]}), "link que não está"),
        (lambda r: r["fases"][2]["trilhas"][0]["topicos"].remove("revisao"), "deixou de fora 1 tópico"),
        (lambda r: r["fases"][1]["trilhas"][0]["topicos"].append("terminal"), "mais de uma vez"),
        (lambda r: r["fases"][2]["chefao"]["requisitos"][0].update({"auto": "estrelas:10"}), "desconhecida"),
        (lambda r: r["topicos"]["terminal"].update({"requer": ["git-de-novo"]}), "ciclo"),
        (lambda r: r["topicos"]["terminal"].update({"requer": ["revisao"]}), "fase posterior"),
        (lambda r: r["topicos"]["terminal"].update({"horas": -1}), "Horas inválidas"),
        (lambda r: r.update({"fases": []}), "sem fases|não trouxe fases"),
        (lambda r: r["fases"][0]["roteiro"].reverse(), "pré-requisito"),
    ],
)
def test_resposta_recusada(rota, mudar, erro):
    cur, toml = rota
    with pytest.raises(ValueError, match=erro):
        preparar.montar(cur, toml, _alterada(mudar))


def test_regras_auto_iguais_as_do_servico():
    from types import SimpleNamespace

    from waytempo.servico import Servico

    e = SimpleNamespace(
        exercicios={"exercism:python/a", "exercism:python/b"}, commits={i: {"repo": "x"} for i in range(3)}
    )
    r = SimpleNamespace(readme={"x": True}, ci={"x": True})
    for regra in ("repo", "readme", "ci", "commits:3", "exercism:python:2"):
        assert preparar.REGRA_AUTO.fullmatch(regra)
        assert Servico._auto_ok(regra, "x", e, r) is True
    for regra in ("estrelas:3", "commits", "exercism:python", "repo:x"):
        assert not preparar.REGRA_AUTO.fullmatch(regra) or not Servico._auto_ok(regra, "x", e, r)


def test_fase_sem_topicos_recusada(rota):
    cur, toml = rota
    r = _alterada(lambda r: r["fases"].insert(1, {"nome": "Vazia", "trilhas": [{"nome": "Nada", "topicos": []}]}))
    with pytest.raises(ValueError, match="fase 2 da resposta está sem tópicos"):
        preparar.montar(cur, toml, r)


def test_trilha_vazia_nao_cria_trilha(rota):
    cur, toml = rota
    r = _alterada(lambda r: r["fases"][0]["trilhas"].append({"nome": "Vazia", "topicos": []}))
    p = preparar.montar(cur, toml, r)
    assert [len(f["trilhas"]) for f in p.fases] == [1, 1, 1]
