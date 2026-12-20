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
    pasta = gravar(ROTA, [FASE], tmp_path / "exemplo", "Copyright (c) 2020 Fonte")
    assert sorted(p.name for p in pasta.iterdir()) == ["LICENSE", "fase-0.toml", "rota.toml"]


def test_pasta_da_rota_leva_a_licenca_da_fonte(tmp_path):
    texto = (gravar(ROTA, [FASE], tmp_path / "mit", "Copyright (c) 2020 Fonte") / "LICENSE").read_text()
    assert "Copyright (c) 2020 Fonte" in texto and ROTA["fonte"]["url"] in texto
    with pytest.raises(ValueError):
        gravar(ROTA, [FASE], tmp_path / "sem")
    cc = {**ROTA, "licenca": "CC-BY-SA-4.0"}
    texto = (gravar(cc, [FASE], tmp_path / "cc") / "LICENSE").read_text()
    assert "by-sa/4.0" in texto and cc["atribuicao"] in texto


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


def _estado(tmp_path, etapa: str):
    """Monta no disco o que sobra de uma gravação interrompida em `etapa`."""
    import shutil

    from waytempo.core import pacote_rota

    pasta = tmp_path / "meu-x"
    pacote_rota.escrever(pasta, *_rota_minima("V1"))
    pacote_rota.nova_versao(pasta, *_rota_minima("V2"))
    irma = lambda s: tmp_path / ("meu-x" + s)  # noqa: E731
    if etapa == "escrever-trocando":
        pacote_rota.escrever(irma(".tmp"), *_rota_minima("V3"))
        irma(".tmp").rename(irma(".novo"))
        pasta.rename(irma(".velho"))
    elif etapa == "nova-versao-trocando":
        shutil.copytree(pasta, irma(".anterior"), ignore=shutil.ignore_patterns(".anterior"))
        pacote_rota.escrever(irma(".tmp"), *_rota_minima("V3"))
        irma(".tmp").rename(irma(".novo"))
        pasta.rename(irma(".velho"))
    elif etapa == "nova-versao-sem-guardar":
        shutil.copytree(pasta, irma(".anterior"), ignore=shutil.ignore_patterns(".anterior"))
        shutil.rmtree(pasta / ".anterior")
    elif etapa == "desfazer-trocando":
        (pasta / ".anterior").rename(irma(".anterior"))
        pasta.rename(irma(".velho"))
    elif etapa == "copiando":
        (irma(".anterior.copiando")).mkdir()
    elif etapa == "primeira-gravacao":
        shutil.rmtree(pasta)
        pacote_rota.escrever(irma(".tmp"), *_rota_minima("V0"))
        irma(".tmp").rename(irma(".novo"))
    return pasta


@pytest.mark.parametrize(
    ("etapa", "nome", "anterior"),
    [
        ("escrever-trocando", "V3", False),
        ("nova-versao-trocando", "V3", True),
        ("nova-versao-sem-guardar", "V2", True),
        ("desfazer-trocando", "V1", False),
        ("copiando", "V2", True),
        ("primeira-gravacao", None, False),
    ],
)
def test_recuperar_gravacao_interrompida(tmp_path, etapa, nome, anterior):
    from waytempo.core import pacote_rota
    from waytempo.core.trilha import Curriculo

    pasta = _estado(tmp_path, etapa)
    pacote_rota.recuperar(tmp_path)
    if nome is None:
        assert list(tmp_path.iterdir()) == []
        return
    assert sorted(p.name for p in tmp_path.iterdir()) == ["meu-x"]
    assert Curriculo.carregar(pasta).nome == nome
    assert pacote_rota.tem_anterior(pasta) == anterior


def test_toml_escapa_controles():
    for c in [*map(chr, range(32)), "\x7f"]:
        d = {"a": f"x{c}y"}
        assert tomllib.loads(toml(d)) == d


def test_surrogate_solto_nao_quebra_a_gravacao(tmp_path):
    from waytempo.core.pacote_rota import escrever
    from waytempo.core.trilha import Curriculo

    escrever(tmp_path / "meu-x", *_rota_minima("A\ud800B"))
    assert Curriculo.carregar(tmp_path / "meu-x").nome == "A?B"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["meu-x"]
