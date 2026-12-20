from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from gettext import gettext as _
from pathlib import Path

from ..i18n import N_, Textos

RARIDADES = Textos({"comum": N_("Comum"), "rara": N_("Rara"), "epica": N_("Épica"), "lendaria": N_("Lendária")})


@dataclass(frozen=True)
class Conquista:
    id: str
    nome: str
    descricao: str
    raridade: str
    metrica: str
    alvo: float
    icone: str = "trophy"
    secreta: bool = False


def construir(itens: list[dict], qualificar: Callable[[str], str] | None = None) -> list[Conquista]:
    out = []
    for c in itens:
        if c["raridade"] not in RARIDADES:
            raise ValueError(_("raridade inválida em {id}").format(id=c["id"]))
        metrica = c["metrica"]
        if qualificar and metrica.startswith("requisito:"):
            metrica = "requisito:" + qualificar(metrica.removeprefix("requisito:"))
        out.append(
            Conquista(
                c["id"],
                c["nome"],
                c["descricao"],
                c["raridade"],
                metrica,
                float(c["alvo"]),
                c.get("icone", "trophy"),
                bool(c.get("secreta", False)),
            )
        )
    return out


def carregar(caminho: Path, traduzir: bool = False) -> list[Conquista]:
    itens = tomllib.loads(Path(caminho).read_text(encoding="utf-8"))["conquista"]
    if traduzir:
        # As conquistas do app têm o texto no catálogo (scripts/po.py extrai do TOML); as das rotas, não.
        itens = [{**c, "nome": _(c["nome"]), "descricao": _(c["descricao"])} for c in itens]
    return construir(itens)


def juntar(*listas: list[Conquista]) -> list[Conquista]:
    out: list[Conquista] = []
    vistos: set[str] = set()
    for c in (c for lista in listas for c in lista):
        if c.id in vistos:
            raise ValueError(_("conquista repetida: {id}").format(id=c.id))
        vistos.add(c.id)
        out.append(c)
    return out


def avaliar(conquistas: list[Conquista], metricas: dict[str, float]) -> dict[str, float]:
    return {c.id: min(1.0, metricas.get(c.metrica, 0) / c.alvo) if c.alvo else 1.0 for c in conquistas}


def desbloqueadas(conquistas: list[Conquista], metricas: dict[str, float]) -> set[str]:
    return {cid for cid, p in avaliar(conquistas, metricas).items() if p >= 1.0}
