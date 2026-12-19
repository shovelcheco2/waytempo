from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class TipoDia(StrEnum):
    POSTO = "posto"
    FOLGA = "folga"
    PLANTAO = "plantao"
    INDISPONIVEL = "indisponivel"
    FERIAS = "ferias"

    @property
    def rotulo(self) -> str:
        return {
            "posto": "Posto",
            "folga": "Folga",
            "plantao": "Plantão",
            "indisponivel": "Indisponível",
            "ferias": "Férias",
        }[self.value]


@dataclass(frozen=True)
class Dia:
    data: date
    tipo: TipoDia
    codigo: str
    detalhe: str = ""
    origem: str = "escala"


PADRAO_SEMANA = {
    0: (TipoDia.POSTO, "POSTO", "manhã"),
    1: (TipoDia.POSTO, "POSTO", "tarde"),
    2: (TipoDia.POSTO, "POSTO", "tarde"),
    3: (TipoDia.POSTO, "POSTO", "manhã"),
    4: (TipoDia.FOLGA, "FOLGA", ""),
    5: (TipoDia.PLANTAO, "UPA", "dia"),
    6: (TipoDia.FOLGA, "FOLGA", ""),
}

_SETAS = r"(?:→|->|⟶|➔)"
_NOME = r"[A-Za-zÀ-ÿ][\wÀ-ÿ]*"
_REGRAS = [
    (re.compile(r"^\s*SSA\b", re.I), TipoDia.INDISPONIVEL, "SSA", "viagem"),
    (re.compile(rf"^\s*{_SETAS}\s*({_NOME})"), TipoDia.PLANTAO, "→{0}", "cobrindo {0}"),
    (re.compile(rf"^\s*({_NOME})\s*{_SETAS}"), TipoDia.FOLGA, "{0}→", "{0} cobre"),
    (re.compile(rf"^\s*\$\s*({_NOME})"), TipoDia.PLANTAO, "${0}", "repasse de {0}"),
    (re.compile(r"^\s*C7h\b", re.I), TipoDia.PLANTAO, "C7h", "chega depois das 7h"),
    (re.compile(r"^\s*DOM\b"), TipoDia.PLANTAO, "DOM", "plantão"),
    (re.compile(r"^\s*Plant[aã]o\b", re.I), TipoDia.PLANTAO, "PLANTÃO", "plantão"),
]
_PRIORIDADE = {TipoDia.INDISPONIVEL: 3, TipoDia.PLANTAO: 2, TipoDia.FERIAS: 1, TipoDia.FOLGA: 1, TipoDia.POSTO: 0}


def interpretar_titulo(titulo: str) -> tuple[TipoDia, str, str] | None:
    for regex, tipo, codigo, detalhe in _REGRAS:
        m = regex.search(titulo or "")
        if m:
            nome = m.group(1) if m.groups() else ""
            return tipo, codigo.format(nome), detalhe.format(nome)
    return None


def pascoa(ano: int) -> date:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


def feriados_nacionais(ano: int, incluir_facultativos: bool = True) -> dict[date, str]:
    p = pascoa(ano)
    f = {
        date(ano, 1, 1): "Confraternização Universal",
        p - timedelta(days=2): "Sexta-feira Santa",
        date(ano, 4, 21): "Tiradentes",
        date(ano, 5, 1): "Dia do Trabalho",
        date(ano, 9, 7): "Independência",
        date(ano, 10, 12): "Nossa Senhora Aparecida",
        date(ano, 11, 2): "Finados",
        date(ano, 11, 15): "Proclamação da República",
        date(ano, 11, 20): "Consciência Negra",
        date(ano, 12, 25): "Natal",
    }
    if incluir_facultativos:
        f[p - timedelta(days=48)] = "Carnaval"
        f[p - timedelta(days=47)] = "Carnaval"
        f[p + timedelta(days=60)] = "Corpus Christi"
    return f


class Escala:
    def __init__(
        self,
        padrao: dict[int, tuple[TipoDia, str, str]] | None = None,
        feriados_facultativos: bool = True,
        usar_feriados: bool = True,
    ):
        self.padrao = padrao or PADRAO_SEMANA
        self.feriados_facultativos = feriados_facultativos
        self.usar_feriados = usar_feriados
        self.agenda: dict[date, list[tuple[TipoDia, str, str]]] = {}
        self.ajustes: dict[date, TipoDia] = {}
        self._feriados: dict[int, dict[date, str]] = {}

    def definir_agenda(self, eventos: list[tuple[date, str]]) -> None:
        self.agenda = {}
        for data, titulo in eventos:
            r = interpretar_titulo(titulo)
            if r:
                self.agenda.setdefault(data, []).append(r)

    def feriado(self, d: date) -> str | None:
        if not self.usar_feriados:
            return None
        if d.year not in self._feriados:
            self._feriados[d.year] = feriados_nacionais(d.year, self.feriados_facultativos)
        return self._feriados[d.year].get(d)

    def dia(self, d: date) -> Dia:
        if d in self.ajustes:
            t = self.ajustes[d]
            return Dia(d, t, t.rotulo.upper(), "ajuste manual", "manual")
        if d in self.agenda:
            tipo, codigo, detalhe = max(self.agenda[d], key=lambda r: _PRIORIDADE[r[0]])
            return Dia(d, tipo, codigo, detalhe, "agenda")
        tipo, codigo, detalhe = self.padrao[d.weekday()]
        if tipo == TipoDia.POSTO:
            nome = self.feriado(d)
            if nome:
                return Dia(d, TipoDia.FOLGA, "FERIADO", nome, "feriado")
        return Dia(d, tipo, codigo, detalhe, "escala")

    def intervalo(self, inicio: date, fim: date) -> list[Dia]:
        return [self.dia(inicio + timedelta(days=i)) for i in range((fim - inicio).days + 1)]


def inicio_semana(d: date) -> date:
    return d - timedelta(days=d.weekday())


def semana(d: date) -> list[date]:
    s = inicio_semana(d)
    return [s + timedelta(days=i) for i in range(7)]
