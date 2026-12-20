from __future__ import annotations

import gettext as _gettext
import os
from collections.abc import Iterator, Mapping
from pathlib import Path

DOMINIO = "waytempo"
_RAIZ = Path(__file__).resolve().parent.parent
_idioma = "pt-BR"


def N_(texto: str) -> str:
    return texto


def idioma() -> str:
    return _idioma


def portugues() -> bool:
    return _idioma == "pt-BR"


def pasta_locale() -> Path | None:
    pedida = os.environ.get("WAYTEMPO_LOCALE")
    candidatas = [Path(pedida)] if pedida else []
    candidatas += [_RAIZ / "locale", _RAIZ / "build" / "locale"]
    return next((p for p in candidatas if (p / "en_US" / "LC_MESSAGES" / f"{DOMINIO}.mo").is_file()), None)


def _do_sistema() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        valor = os.environ.get(var, "").split(":")[0]
        if valor and valor not in ("C", "POSIX") and not valor.startswith("C."):
            return valor
    return ""


def configurar(pedido: str | None = None) -> str:
    global _idioma
    forcado = pedido or os.environ.get("WAYTEMPO_IDIOMA", "").strip()
    codigo = forcado or _do_sistema()
    _idioma = "pt-BR" if codigo.lower().startswith("pt") else "en"
    if forcado:
        os.environ["LANGUAGE"] = "pt_BR" if _idioma == "pt-BR" else "en_US"
    elif _idioma == "en":
        # Sem catálogo no idioma do sistema (fr, en_GB...), o gettext cai no en_US em vez do português do código.
        atual = os.environ.get("LANGUAGE") or codigo
        if "en_US" not in atual.split(":"):
            os.environ["LANGUAGE"] = f"{atual}:en_US" if atual else "en_US"
    pasta = pasta_locale()
    if pasta:
        _gettext.bindtextdomain(DOMINIO, str(pasta))
    _gettext.textdomain(DOMINIO)
    return _idioma


def decimal(valor: float, casas: int = 1) -> str:
    texto = f"{valor:.{casas}f}"
    return texto.replace(".", ",") if portugues() else texto


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", " ") if portugues() else f"{n:,}"


class Textos(Mapping[str, str]):
    """Tabela de rótulos marcados com N_ que se traduz a cada leitura, não na importação do módulo."""

    def __init__(self, itens: dict[str, str]):
        self._itens = itens

    def __getitem__(self, chave: str) -> str:
        return _gettext.gettext(self._itens[chave])

    def __iter__(self) -> Iterator[str]:
        return iter(self._itens)

    def __len__(self) -> int:
        return len(self._itens)
