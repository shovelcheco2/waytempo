from __future__ import annotations

import re
from datetime import date, datetime


def br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def ler(texto: str) -> date:
    t = texto.strip()
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", t)
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return date.fromisoformat(t)
    raise ValueError(texto)


def dia_local(iso: str) -> date:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone().date()
