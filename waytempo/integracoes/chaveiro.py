from __future__ import annotations

from gettext import gettext as _

import gi

gi.require_version("Secret", "1")
from gi.repository import Secret

_ESQUEMA = Secret.Schema.new(
    "io.github.shovelcheco2.Waytempo",
    Secret.SchemaFlags.NONE,
    {"chave": Secret.SchemaAttributeType.STRING},
)


def rotulo(chave: str) -> str:
    if chave.startswith("ia:"):
        return _("Waytempo: chave do serviço de IA ({servico})").format(servico=chave.removeprefix("ia:"))
    rotulos = {"agenda_ics": _("Waytempo: endereço secreto da agenda"), "exercism": _("Waytempo: token do Exercism")}
    return rotulos.get(chave, f"Waytempo: {chave}")


def ler(chave: str) -> str | None:
    try:
        return Secret.password_lookup_sync(_ESQUEMA, {"chave": chave}, None)
    except Exception:
        return None


def gravar(chave: str, valor: str) -> bool:
    try:
        return Secret.password_store_sync(
            _ESQUEMA, {"chave": chave}, Secret.COLLECTION_DEFAULT, rotulo(chave), valor, None
        )
    except Exception:
        return False


def apagar(chave: str) -> None:
    try:
        Secret.password_clear_sync(_ESQUEMA, {"chave": chave}, None)
    except Exception:
        pass
