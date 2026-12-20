from __future__ import annotations

from datetime import date, timedelta


def entre(a: date, b: date) -> list[date]:
    if b < a:
        a, b = b, a
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


class Selecao:
    def __init__(self, permitidos: list[date] | set[date]):
        self.permitidos = set(permitidos)
        self.dias: set[date] = set()
        self.ancora: date | None = None
        self._base: set[date] = set()
        self._valor = True

    def __len__(self) -> int:
        return len(self.dias)

    def __contains__(self, d: date) -> bool:
        return d in self.dias

    def ordenados(self) -> list[date]:
        return sorted(self.dias)

    def comecar(self, d: date, intervalo: bool = False) -> None:
        if d not in self.permitidos:
            return
        if intervalo and self.ancora is not None:
            self.dias |= {x for x in entre(self.ancora, d) if x in self.permitidos}
            return
        self._base = set(self.dias)
        self._valor = d not in self.dias
        self.ancora = d
        self._aplicar(d)

    def estender(self, d: date) -> None:
        if self.ancora is None:
            return
        if d not in self.permitidos:
            # Arrasto rápido pode saltar de um dia do mês direto para uma célula de outro mês.
            validos = [x for x in entre(self.ancora, d) if x in self.permitidos]
            if not validos:
                return
            d = validos[-1] if d > self.ancora else validos[0]
        self.dias = set(self._base)
        self._aplicar(d)

    def alternar(self, d: date) -> None:
        self.comecar(d)

    def limpar(self) -> None:
        self.dias.clear()
        self.ancora = None

    def _aplicar(self, ate: date) -> None:
        trecho = {x for x in entre(self.ancora, ate) if x in self.permitidos}
        if self._valor:
            self.dias |= trecho
        else:
            self.dias -= trecho
