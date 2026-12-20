from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .trilha import Curriculo

ROTA_PADRAO = {"pt": "universidade-livre", "en": "ossu-cs"}
PREFIXO_USUARIO = "meu-"
_ID_USUARIO = re.compile(r"meu-[a-z0-9]+(-[a-z0-9]+)*")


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
    do_usuario: bool = False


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
        e_do_usuario(cur.rota),
    )


def e_do_usuario(rid: str) -> bool:
    return rid.startswith(PREFIXO_USUARIO)


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def novo_id(nome: str, existentes) -> str:
    base = PREFIXO_USUARIO + (slug(nome)[:40].strip("-") or "rota")
    rid, n = base, 2
    while rid in existentes:
        rid, n = f"{base}-{n}", n + 1
    return rid


def pasta_da_rota(rid: str, embutidas: Path, usuario: Path) -> Path:
    return Path(usuario if e_do_usuario(rid) else embutidas) / rid


def _do_usuario(pasta: Path) -> list[ResumoRota]:
    rotas = []
    for p in sorted(Path(pasta).glob("*/rota.toml")):
        if not _ID_USUARIO.fullmatch(p.parent.name):
            continue
        try:
            cur = Curriculo.carregar(p.parent)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if cur.rota == p.parent.name:
            rotas.append(resumo(cur))
    return sorted(rotas, key=lambda r: r.nome.casefold())


def listar(pasta: Path, idioma: str = "", usuario: Path | None = None) -> list[ResumoRota]:
    rotas = [resumo(Curriculo.carregar(p.parent)) for p in sorted(Path(pasta).glob("*/rota.toml"))]
    alvo = lingua(idioma)
    embutidas = sorted(rotas, key=lambda r: (lingua(r.idioma) != alvo, r.nome.casefold()))
    return (_do_usuario(usuario) if usuario else []) + embutidas
