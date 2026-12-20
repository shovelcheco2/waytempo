from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from gettext import gettext as _
from math import ceil

from . import regras
from .escala import Dia, Escala, inicio_semana


@dataclass(frozen=True)
class Compra:
    item: str
    data: date
    preco: int
    para: date | None = None
    gratis: bool = False


@dataclass
class DiaMeta:
    data: date
    dia: Dia
    meta_base: int
    meta: int
    feito: int
    status: str = ""
    itens: list[str] = field(default_factory=list)
    hachurado: bool = False

    @property
    def cumprido(self) -> bool:
        return self.meta > 0 and self.feito >= self.meta

    @property
    def fracao(self) -> float:
        if self.meta <= 0:
            return 1.0 if self.feito > 0 else 0.0
        return min(1.0, self.feito / self.meta)


@dataclass
class Semana:
    inicio: date
    dias: list[DiaMeta]

    @property
    def meta(self) -> int:
        return sum(d.meta for d in self.dias)

    @property
    def feito(self) -> int:
        return sum(d.feito for d in self.dias)

    @property
    def cumprida(self) -> bool:
        return self.meta > 0 and self.feito >= self.meta

    @property
    def dias_hachurados(self) -> int:
        return sum(1 for d in self.dias if d.hachurado)


@dataclass
class Sequencia:
    atual: int = 0
    melhor: int = 0
    congelamentos: int = 0
    dias_cumpridos: int = 0
    congelados: list[date] = field(default_factory=list)


class Planejador:
    def __init__(
        self,
        escala: Escala,
        minutos: dict[date, int],
        compras: list[Compra],
        hoje: date,
        inicio: date,
        metas_tipo: dict[str, int] | None = None,
    ):
        self.escala = escala
        self.minutos = minutos
        self.compras = compras
        self.hoje = hoje
        self.inicio = inicio
        self.metas_tipo = {**escala.perfil.metas(), **(metas_tipo or {})}
        self._cache: dict[date, DiaMeta] = {}

    def meta_base(self, d: date) -> int:
        if d < self.inicio:
            return 0
        return self.metas_tipo.get(self.escala.dia(d).tipo, 0)

    def _semana_bruta(self, ini: date) -> dict[date, DiaMeta]:
        dias = {}
        hachurados = self.escala.perfil.hachurados()
        for i in range(7):
            d = ini + timedelta(days=i)
            base = self.meta_base(d)
            dia = self.escala.dia(d)
            dias[d] = DiaMeta(d, dia, base, base, self.minutos.get(d, 0), hachurado=dia.tipo in hachurados)
        for c in self.compras:
            if c.item == "trocar_dia" and c.data in dias and c.para in dias:
                origem = dias[c.data]
                dias[c.para].meta += origem.meta
                dias[c.para].itens.append("recebeu troca")
                origem.meta = 0
                origem.itens.append("trocar_dia")
        for c in self.compras:
            if c.data not in dias:
                continue
            alvo = dias[c.data]
            if c.item == "meia_meta":
                alvo.meta = ceil(alvo.meta / 2)
                alvo.itens.append("meia_meta")
            elif c.item == "dia_livre":
                alvo.meta = 0
                alvo.itens.append("dia_livre")
        return dias

    def dia(self, d: date) -> DiaMeta:
        if d not in self._cache:
            self._cache.update(self._semana_bruta(inicio_semana(d)))
            self._classificar(inicio_semana(d))
        return self._cache[d]

    def semana(self, d: date) -> Semana:
        ini = inicio_semana(d)
        return Semana(ini, [self.dia(ini + timedelta(days=i)) for i in range(7)])

    def _classificar(self, ini: date) -> None:
        dias = [self._cache[ini + timedelta(days=i)] for i in range(7)]
        sem = Semana(ini, dias)
        semana_encerrada = ini + timedelta(days=6) < self.hoje
        for dm in dias:
            if dm.data > self.hoje:
                dm.status = "futuro"
            elif dm.meta <= 0:
                dm.status = "livre" if "dia_livre" in dm.itens else "neutro"
            elif dm.cumprido:
                dm.status = "cumprido"
            elif dm.data == self.hoje:
                dm.status = "hoje"
            elif sem.cumprida:
                dm.status = "compensado"
            elif not semana_encerrada:
                dm.status = "pendente"
            else:
                dm.status = "perdido"

    def sequencia(self) -> Sequencia:
        s = Sequencia()
        d = self.inicio
        while d <= self.hoje:
            dm = self.dia(d)
            if dm.status == "cumprido":
                s.atual += 1
                s.dias_cumpridos += 1
                if s.dias_cumpridos % regras.DIAS_POR_CONGELAMENTO == 0 and s.congelamentos < regras.MAX_CONGELAMENTOS:
                    s.congelamentos += 1
            elif dm.status == "perdido":
                if s.congelamentos > 0:
                    s.congelamentos -= 1
                    s.congelados.append(d)
                    dm.status = "congelado"
                else:
                    s.atual = 0
            s.melhor = max(s.melhor, s.atual)
            d += timedelta(days=1)
        return s

    def semanas_cumpridas(self) -> list[date]:
        out = []
        ini = inicio_semana(self.inicio)
        while ini <= self.hoje:
            if self.semana(ini).cumprida:
                out.append(ini)
            ini += timedelta(days=7)
        return out

    def dias_livres_na_semana(self, d: date) -> int:
        ini = inicio_semana(d)
        return sum(1 for c in self.compras if c.item == "dia_livre" and not c.gratis and inicio_semana(c.data) == ini)

    def preco(self, item: str, d: date) -> int:
        if item == "trocar_dia":
            return regras.PRECO_TROCAR_DIA
        base = regras.preco_dia_livre(self.meta_base(d))
        if item == "dia_livre":
            if self.dias_livres_na_semana(d) >= regras.DIAS_LIVRES_SEM_ACRESCIMO:
                return ceil(base * (1 + regras.ACRESCIMO_DIA_LIVRE))
            return base
        if item == "meia_meta":
            return ceil(base / 2)
        raise ValueError(f"item desconhecido: {item}")

    def pode_comprar(self, item: str, d: date, para: date | None = None) -> str | None:
        if d < self.hoje:
            return _("Só dá para comprar para hoje ou dias futuros.")
        dm = self.dia(d)
        if dm.meta <= 0:
            return _("Esse dia já não tem meta.")
        if item == "dia_livre" and "dia_livre" in dm.itens:
            return _("Esse dia já é livre.")
        if item == "meia_meta" and "meia_meta" in dm.itens:
            return _("Esse dia já está com meia meta.")
        if item == "trocar_dia":
            if para is None or inicio_semana(para) != inicio_semana(d) or para == d:
                return _("A troca precisa ser para outro dia da mesma semana.")
            if para < self.hoje:
                return _("Não dá para mandar meta para um dia que já passou.")
        return None
