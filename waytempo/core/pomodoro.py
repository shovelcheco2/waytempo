from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from gettext import gettext as _

from ..i18n import N_


class Fase(StrEnum):
    PARADO = "parado"
    FOCO = "foco"
    PAUSA_CURTA = "pausa_curta"
    PAUSA_LONGA = "pausa_longa"
    LIVRE = "livre"

    @property
    def rotulo(self) -> str:
        return _(
            {
                "parado": N_("Pronto"),
                "foco": N_("Foco"),
                "pausa_curta": N_("Pausa curta"),
                "pausa_longa": N_("Pausa longa"),
                "livre": N_("Foco livre"),
            }[self.value]
        )


@dataclass
class Config:
    foco: int = 25 * 60
    pausa_curta: int = 5 * 60
    pausa_longa: int = 15 * 60
    ciclos_ate_longa: int = 4
    pausa_livre_divisor: int = 5


@dataclass
class Bloco:
    inicio: float
    segundos: int


@dataclass
class Timer:
    config: Config = field(default_factory=Config)
    fase: Fase = Fase.PARADO
    ciclos: int = 0
    pausado: bool = False
    livre: bool = False
    _pausa_livre: int = 0
    _inicio_trecho: float = 0.0
    _acumulado: float = 0.0
    _inicio_fase: float = 0.0
    concluidos: list[Bloco] = field(default_factory=list)

    def duracao(self) -> int | None:
        return {
            Fase.FOCO: self.config.foco,
            Fase.PAUSA_CURTA: self._pausa_livre if self.livre else self.config.pausa_curta,
            Fase.PAUSA_LONGA: self.config.pausa_longa,
        }.get(self.fase)

    def decorrido(self, agora: float) -> float:
        if self.fase == Fase.PARADO:
            return 0.0
        if self.pausado:
            return self._acumulado
        return self._acumulado + (agora - self._inicio_trecho)

    def restante(self, agora: float) -> float | None:
        d = self.duracao()
        return None if d is None else max(0.0, d - self.decorrido(agora))

    def _entrar(self, fase: Fase, agora: float) -> None:
        self.fase = fase
        self.pausado = False
        self._acumulado = 0.0
        self._inicio_trecho = agora
        self._inicio_fase = agora

    def iniciar(self, agora: float, livre: bool = False) -> None:
        self.livre = livre
        self._entrar(Fase.LIVRE if livre else Fase.FOCO, agora)

    def pausar(self, agora: float) -> None:
        if self.fase != Fase.PARADO and not self.pausado:
            self._acumulado += agora - self._inicio_trecho
            self.pausado = True

    def retomar(self, agora: float) -> None:
        if self.pausado:
            self._inicio_trecho = agora
            self.pausado = False

    def _registrar_foco(self, agora: float) -> Bloco | None:
        seg = int(self.decorrido(agora))
        if self.fase in (Fase.FOCO, Fase.LIVRE) and seg >= 60:
            b = Bloco(self._inicio_fase, seg)
            self.concluidos.append(b)
            return b
        return None

    def tick(self, agora: float) -> Bloco | None:
        r = self.restante(agora)
        if r is None or r > 0 or self.pausado:
            return None
        return self.avancar(agora)

    def avancar(self, agora: float) -> Bloco | None:
        bloco = self._registrar_foco(agora)
        if self.fase == Fase.FOCO:
            self.ciclos += 1
            longa = self.ciclos % self.config.ciclos_ate_longa == 0
            self._entrar(Fase.PAUSA_LONGA if longa else Fase.PAUSA_CURTA, agora)
        elif self.fase == Fase.LIVRE:
            self._pausa_livre = max(60, int((bloco.segundos if bloco else 0) / self.config.pausa_livre_divisor))
            self._entrar(Fase.PAUSA_CURTA, agora)
        elif self.fase in (Fase.PAUSA_CURTA, Fase.PAUSA_LONGA):
            self._entrar(Fase.LIVRE if self.livre else Fase.FOCO, agora)
        return bloco

    def parar(self, agora: float) -> Bloco | None:
        bloco = self._registrar_foco(agora)
        self.fase = Fase.PARADO
        self.pausado = False
        self._acumulado = 0.0
        return bloco
