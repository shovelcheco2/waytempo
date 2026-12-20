from __future__ import annotations

import http.client
from gettext import gettext as _
from urllib.parse import urlsplit

LOCAIS = {"localhost", "127.0.0.1", "::1"}
ERROS_DE_CONEXAO = (http.client.HTTPException, OSError)


class RespostaGrande(Exception):
    pass


class RespostaIncompleta(Exception):
    pass


def host(url: str) -> str:
    """Só hostname[:porta]: o netloc pode trazer usuário e senha."""
    partes = urlsplit(url)
    nome = partes.hostname or ""
    if ":" in nome:
        nome = f"[{nome}]"
    try:
        porta = partes.port
    except ValueError:
        porta = None
    return f"{nome}:{porta}" if porta else nome or _("o servidor")


def origem(url: str) -> str:
    partes = urlsplit(url.strip())
    esquema = partes.scheme.lower()
    try:
        porta = partes.port or {"http": 80, "https": 443}.get(esquema, 0)
    except ValueError:
        porta = 0
    nome = (partes.hostname or "").lower()
    if ":" in nome:
        nome = f"[{nome}]"
    return f"{esquema}://{nome}:{porta}"


def local(url: str) -> bool:
    return (urlsplit(url).hostname or "").lower() in LOCAIS


def ler(resposta, limite: int) -> bytes:
    dados = resposta.read(limite + 1)
    if len(dados) > limite:
        raise RespostaGrande
    esperado = (resposta.headers.get("Content-Length") or "").strip()
    if esperado.isdigit() and int(esperado) != len(dados):
        raise RespostaIncompleta
    return dados
