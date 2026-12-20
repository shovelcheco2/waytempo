import sys
import tomllib
from pathlib import Path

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
