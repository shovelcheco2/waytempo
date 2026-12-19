from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

RARIDADES = {"comum": "Comum", "rara": "Rara", "epica": "Épica", "lendaria": "Lendária"}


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


def carregar(caminho: Path) -> list[Conquista]:
    d = tomllib.loads(Path(caminho).read_text(encoding="utf-8"))
    out = []
    for c in d["conquista"]:
        if c["raridade"] not in RARIDADES:
            raise ValueError(f"raridade inválida em {c['id']}")
        out.append(
            Conquista(
                c["id"],
                c["nome"],
                c["descricao"],
                c["raridade"],
                c["metrica"],
                float(c["alvo"]),
                c.get("icone", "trophy"),
                bool(c.get("secreta", False)),
            )
        )
    return out


def avaliar(conquistas: list[Conquista], metricas: dict[str, float]) -> dict[str, float]:
    return {c.id: min(1.0, metricas.get(c.metrica, 0) / c.alvo) if c.alvo else 1.0 for c in conquistas}


def desbloqueadas(conquistas: list[Conquista], metricas: dict[str, float]) -> set[str]:
    return {cid for cid, p in avaliar(conquistas, metricas).items() if p >= 1.0}
