from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from gettext import gettext as _
from gettext import ngettext

from fsrs import Card, Rating, Scheduler

from ..i18n import N_, Textos, decimal

NOTAS = {
    "de_novo": Rating.Again,
    "dificil": Rating.Hard,
    "bom": Rating.Good,
    "facil": Rating.Easy,
}
ROTULOS = Textos({"de_novo": N_("De novo"), "dificil": N_("Difícil"), "bom": N_("Bom"), "facil": N_("Fácil")})


@dataclass
class Cartao:
    id: str
    frente: str
    verso: str
    topico: str
    criado: datetime
    fsrs: Card
    revisoes: int = 0

    @property
    def vence(self) -> datetime:
        return self.fsrs.due


def _utc(d: datetime) -> datetime:
    return d.astimezone(UTC)


class Baralho:
    def __init__(self, retencao: float = 0.9):
        self.agendador = Scheduler(desired_retention=retencao, enable_fuzzing=False)
        self.cartoes: dict[str, Cartao] = {}

    def criar(self, cid: str, frente: str, verso: str, topico: str, quando: datetime) -> Cartao:
        quando = _utc(quando)
        card = Card(due=quando)
        c = Cartao(cid, frente, verso, topico, quando, card)
        self.cartoes[cid] = c
        return c

    def editar(self, cid: str, frente: str, verso: str) -> None:
        if cid in self.cartoes:
            self.cartoes[cid].frente = frente
            self.cartoes[cid].verso = verso

    def remover(self, cid: str) -> None:
        self.cartoes.pop(cid, None)

    def revisar(self, cid: str, nota: str, quando: datetime) -> Cartao | None:
        c = self.cartoes.get(cid)
        if c is None:
            return None
        c.fsrs, _ = self.agendador.review_card(c.fsrs, NOTAS[nota], review_datetime=_utc(quando))
        c.revisoes += 1
        return c

    def pendentes(self, agora: datetime | None = None) -> list[Cartao]:
        agora = _utc(agora or datetime.now(UTC))
        return sorted((c for c in self.cartoes.values() if c.vence <= agora), key=lambda c: c.vence)

    def previsao(self, cid: str, agora: datetime) -> dict[str, datetime]:
        c = self.cartoes[cid]
        out = {}
        for nome, nota in NOTAS.items():
            novo, _ = self.agendador.review_card(c.fsrs, nota, review_datetime=_utc(agora))
            out[nome] = novo.due
        return out


def intervalo_legivel(de: datetime, ate: datetime) -> str:
    seg = max(0, (ate - de).total_seconds())
    if seg < 3600:
        return _("{n} min").format(n=max(1, round(seg / 60)))
    if seg < 86400:
        return _("{n} h").format(n=round(seg / 3600))
    dias = round(seg / 86400)
    if dias < 31:
        return _("{n} d").format(n=dias)
    if dias < 365:
        meses = round(dias / 30)
        return ngettext("{n} mês", "{n} meses", meses).format(n=meses)
    return _("{n} anos").format(n=decimal(dias / 365))
