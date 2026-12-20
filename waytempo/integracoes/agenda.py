from __future__ import annotations

import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from gettext import gettext as _
from pathlib import Path

import icalendar
import recurring_ical_events


def eventos_do_ics(texto: bytes | str, inicio: date, fim: date) -> list[tuple[date, str]]:
    cal = icalendar.Calendar.from_ical(texto)
    out: list[tuple[date, str]] = []
    for ev in recurring_ical_events.of(cal).between(inicio, fim + timedelta(days=1)):
        titulo = str(ev.get("SUMMARY", "")).strip()
        ini = ev.get("DTSTART").dt
        fim_ev = ev.get("DTEND").dt if ev.get("DTEND") else None
        if isinstance(ini, datetime):
            dias = [ini.astimezone().date()]
        else:
            ultimo = (fim_ev - timedelta(days=1)) if isinstance(fim_ev, date) and fim_ev > ini else ini
            dias = [ini + timedelta(days=i) for i in range((ultimo - ini).days + 1)]
        out.extend((d, titulo) for d in dias if inicio <= d <= fim)
    return out


def baixar(url: str, cache: Path, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url.replace("webcal://", "https://"), headers={"User-Agent": "Waytempo"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dados = r.read()
    icalendar.Calendar.from_ical(dados)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(dados)
    return dados


def problema_url(url: str) -> str | None:
    if "/public/" in url and "calendar.google.com" in url:
        return _("Esse é o endereço público. Use o “Endereço secreto no formato iCal”, logo abaixo dele.")
    if not (url.startswith("https://") or url.startswith("webcal://")) or ".ics" not in url:
        return _("Isso não parece um endereço iCal (.ics).")
    return None


def atualizada() -> str:
    return _("atualizada")


def carregar(url: str | None, cache: Path, inicio: date, fim: date) -> tuple[list[tuple[date, str]], str]:
    motivo = ""
    if url:
        try:
            return eventos_do_ics(baixar(url, cache), inicio, fim), atualizada()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                motivo = problema_url(url) or _("endereço não encontrado (404)")
            else:
                motivo = problema_url(url) or _("erro {codigo}").format(codigo=e.code)
        except Exception:
            motivo = _("sem conexão")
    if cache.exists():
        try:
            eventos = eventos_do_ics(cache.read_bytes(), inicio, fim)
            return eventos, _("cópia local ({motivo})").format(motivo=motivo) if motivo else _("cópia local")
        except Exception:
            pass
    return [], motivo or _("sem agenda")
