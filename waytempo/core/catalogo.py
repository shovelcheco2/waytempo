from __future__ import annotations

import dataclasses
import re
import unicodedata
from dataclasses import dataclass
from gettext import gettext as _
from pathlib import Path

from .pacote_rota import recuperar
from .trilha import Curriculo

ROTA_PADRAO = {"pt": "universidade-livre", "en": "ossu-cs"}
PREFIXO_USUARIO = "meu-"
ID_USUARIO = re.compile(r"meu-[a-z0-9]+(-[a-z0-9]+)*")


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
    if e_do_usuario(rid):
        if not ID_USUARIO.fullmatch(rid):
            raise ValueError(_("id de rota inválido: {id}").format(id=rid))
        return Path(usuario) / rid
    return Path(embutidas) / rid


def _tipos_ok(obj) -> bool:
    """Confere os tipos anotados: o TOML de uma rota do usuário pode trazer `nome = 5` e quebrar a interface depois."""
    if isinstance(obj, (list, tuple)):
        return all(_tipos_ok(x) for x in obj)
    if not dataclasses.is_dataclass(obj):
        return True
    for f in dataclasses.fields(obj):
        v = getattr(obj, f.name)
        tipo = str(f.type).replace(" | None", "")
        if v is None and "None" in str(f.type):
            continue
        if tipo == "str" and not isinstance(v, str):
            return False
        if tipo in ("int", "float") and (isinstance(v, bool) or not isinstance(v, (int, float))):
            return False
        if tipo.startswith("tuple[str") and not all(isinstance(x, str) for x in v):
            return False
        if not _tipos_ok(v):
            return False
    return True


def carregar_do_usuario(pasta: Path) -> Curriculo | None:
    """None quando a rota não abre: ela veio de fora e não pode derrubar o app."""
    try:
        cur = Curriculo.carregar(pasta)
        cur.validar()
    except Exception:
        return None
    if cur.rota != Path(pasta).name or not _tipos_ok(cur):
        return None
    return cur


def _do_usuario(pasta: Path) -> list[ResumoRota]:
    rotas = []
    recuperar(pasta)
    for p in sorted(Path(pasta).glob("*/rota.toml")):
        if not ID_USUARIO.fullmatch(p.parent.name):
            continue
        cur = carregar_do_usuario(p.parent)
        if cur:
            rotas.append(resumo(cur))
    return sorted(rotas, key=lambda r: r.nome.casefold())


def listar(pasta: Path, idioma: str = "", usuario: Path | None = None) -> list[ResumoRota]:
    rotas = [resumo(Curriculo.carregar(p.parent)) for p in sorted(Path(pasta).glob("*/rota.toml"))]
    alvo = lingua(idioma)
    embutidas = sorted(rotas, key=lambda r: (lingua(r.idioma) != alvo, r.nome.casefold()))
    return (_do_usuario(usuario) if usuario else []) + embutidas
