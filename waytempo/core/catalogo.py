from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .trilha import Curriculo

ROTA_PADRAO = {"pt": "universidade-livre", "en": "ossu-cs"}


def lingua(idioma: str) -> str:
    return (idioma or "").split("-")[0].lower()


def rota_padrao(idioma: str) -> str:
    return ROTA_PADRAO.get(lingua(idioma), ROTA_PADRAO["en"])


@dataclass(frozen=True)
class ResumoRota:
    id: str
    nome: str
    idioma: str
    horas: float
    fases: int
    licenca: str
    atribuicao: str
    descricao: str
    fonte_url: str


def resumo(cur: Curriculo) -> ResumoRota:
    o = cur.origem
    return ResumoRota(
        cur.rota,
        cur.nome,
        o.idioma,
        sum(t.horas for t in cur.topicos()),
        len(cur.fases),
        o.licenca,
        o.atribuicao,
        cur.descricao,
        o.fonte_url,
    )


def listar(pasta: Path, idioma: str = "") -> list[ResumoRota]:
    rotas = [resumo(Curriculo.carregar(p.parent)) for p in sorted(Path(pasta).glob("*/rota.toml"))]
    alvo = lingua(idioma)
    return sorted(rotas, key=lambda r: (lingua(r.idioma) != alvo, r.nome.casefold()))
