import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.rotas.pacote import gravar, toml  # noqa: E402

ROTA = {
    "id": "exemplo",
    "nome": 'Rota de "exemplo"',
    "versao": "1",
    "idioma": "pt-BR",
    "licenca": "MIT",
    "atribuicao": "Fonte X",
    "gerada_por": "scripts/rotas/pacote.py",
    "fonte": {"url": "https://exemplo.org/x", "commit": "abc"},
}
FASE = {
    "id": 0,
    "nome": "Começo",
    "roteiro": ["a", "b"],
    "roadmap": [{"titulo": "R", "url": "https://r"}],
    "trilhas": [
        {
            "id": "t",
            "nome": "T",
            "ajuda": {"titulo": "Ajuda", "url": "https://a"},
            "topicos": [
                {"id": "a", "titulo": "A", "horas": 2.5, "links": [{"titulo": "L", "url": "https://l"}]},
                {"id": "b", "titulo": "B\nlinha", "horas": 3, "requer": ["a"]},
            ],
        }
    ],
}


def test_toml_volta_igual():
    assert tomllib.loads(toml(ROTA)) == ROTA
    assert tomllib.loads(toml(FASE)) == FASE


def test_gravar_valida_com_o_carregador(tmp_path):
    pasta = gravar(ROTA, [FASE], tmp_path / "exemplo")
    assert sorted(p.name for p in pasta.iterdir()) == ["fase-0.toml", "rota.toml"]


def _rota_minima(nome: str, requer: list[str] | None = None) -> tuple[dict, list[dict]]:
    topicos = [{"id": "a", "titulo": "A", "horas": 1}, {"id": "b", "titulo": "B", "horas": 1}]
    if requer is not None:
        topicos[1]["requer"] = requer
    return {"id": "meu-x", "nome": nome}, [
        {"id": 1, "nome": "F", "trilhas": [{"id": "t", "nome": "T", "topicos": topicos}]}
    ]


def test_manter_grava_requer_vazio_e_desliga_a_dependencia_implicita(tmp_path):
    from waytempo.core.pacote_rota import escrever
    from waytempo.core.trilha import Curriculo

    rota, fases = _rota_minima("X", requer=[])
    assert "requer" not in toml(fases[0]["trilhas"][0]["topicos"][1])
    escrever(tmp_path / "meu-x", rota, fases, manter=frozenset({"requer"}))
    b = {t.id: t for t in Curriculo.carregar(tmp_path / "meu-x").topicos()}["meu-x/b"]
    assert b.requer == ()


def test_nova_versao_guarda_a_anterior_e_desfaz(tmp_path):
    from waytempo.core import pacote_rota
    from waytempo.core.trilha import Curriculo

    pasta = tmp_path / "meu-x"
    pacote_rota.escrever(pasta, *_rota_minima("Versão 1"))
    assert not pacote_rota.tem_anterior(pasta)
    pacote_rota.nova_versao(pasta, *_rota_minima("Versão 2"))
    assert Curriculo.carregar(pasta).nome == "Versão 2"
    assert pacote_rota.tem_anterior(pasta)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["meu-x"]
    pacote_rota.desfazer(pasta)
    assert Curriculo.carregar(pasta).nome == "Versão 1"
    assert not pacote_rota.tem_anterior(pasta)


def test_escrever_invalido_nao_estraga_a_rota(tmp_path):
    from waytempo.core import pacote_rota
    from waytempo.core.trilha import Curriculo

    pasta = tmp_path / "meu-x"
    pacote_rota.escrever(pasta, *_rota_minima("Boa"))
    with pytest.raises(ValueError):
        pacote_rota.nova_versao(pasta, *_rota_minima("Ruim", requer=["fantasma"]))
    assert Curriculo.carregar(pasta).nome == "Boa"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["meu-x"]
