from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .escala import Perfil

LIMITE_DIAS = 365 * 30


@dataclass(frozen=True)
class Plano:
    dias_com_meta: int
    minutos_por_dia: int
    minutos_do_perfil: int


def _meta(perfil: Perfil, metas: dict[str, int], d: date) -> int:
    tid = perfil.entrada(d).tipo
    return metas.get(tid, perfil.tipo(tid).meta)


def plano_ate(perfil: Perfil, metas: dict[str, int], horas: float, hoje: date, prazo: date) -> Plano:
    dias = []
    d = hoje
    while d <= prazo:
        m = _meta(perfil, metas, d)
        if m > 0:
            dias.append(m)
        d += timedelta(days=1)
    if not dias:
        return Plano(0, 0, 0)
    return Plano(len(dias), -(-round(horas * 60) // len(dias)), sum(dias))


def termino_no_ritmo(perfil: Perfil, metas: dict[str, int], horas: float, hoje: date) -> date | None:
    falta = horas * 60
    d = hoje
    for _ in range(LIMITE_DIAS):
        falta -= _meta(perfil, metas, d)
        if falta <= 0:
            return d
        d += timedelta(days=1)
    return None
