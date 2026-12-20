from __future__ import annotations

import re
from datetime import date, datetime

from ..i18n import portugues

# Tabela por idioma em vez de strftime("%A"): depende do locale do processo, que pode não ter pt_BR gerado.
_DIAS = {
    True: ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"),
    False: ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}
_DIAS_CURTOS = {
    True: ("seg", "ter", "qua", "qui", "sex", "sáb", "dom"),
    False: ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
}
_MESES = {
    True: (
        "janeiro",
        "fevereiro",
        "março",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ),
    False: (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
}
_MESES_CURTOS = {
    True: ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"),
    False: ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
}


def dias() -> tuple[str, ...]:
    return _DIAS[portugues()]


def dias_curtos() -> tuple[str, ...]:
    return _DIAS_CURTOS[portugues()]


def meses() -> tuple[str, ...]:
    return _MESES[portugues()]


def meses_curtos() -> tuple[str, ...]:
    return _MESES_CURTOS[portugues()]


def dia_semana(d: date, curto: bool = False) -> str:
    return (dias_curtos() if curto else dias())[d.weekday()]


def data_longa(d: date) -> str:
    if portugues():
        return f"{dia_semana(d).capitalize()}, {d.day} de {meses()[d.month - 1]}"
    return f"{dia_semana(d)}, {meses()[d.month - 1]} {d.day}"


def data_curta(d: date) -> str:
    if portugues():
        return f"{d.day} {meses_curtos()[d.month - 1]}"
    return f"{meses_curtos()[d.month - 1]} {d.day}"


def mes_ano(d: date) -> str:
    if portugues():
        return f"{meses()[d.month - 1]} de {d.year}"
    return f"{meses()[d.month - 1]} {d.year}"


def mes_ano_curto(d: date) -> str:
    if portugues():
        return f"{meses_curtos()[d.month - 1]}/{d.year}"
    return f"{meses_curtos()[d.month - 1]} {d.year}"


def formato() -> str:
    return "dd/mm/aaaa" if portugues() else "mm/dd/yyyy"


def br(d: date) -> str:
    return d.strftime("%d/%m/%Y" if portugues() else "%m/%d/%Y")


def ler(texto: str) -> date:
    t = texto.strip()
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", t)
    if m:
        dia, mes = (m[1], m[2]) if portugues() else (m[2], m[1])
        return date(int(m[3]), int(mes), int(dia))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return date.fromisoformat(t)
    raise ValueError(texto)


def dia_local(iso: str) -> date:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone().date()
