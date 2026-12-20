from __future__ import annotations

import urllib.error
import urllib.request
from gettext import gettext as _
from urllib.parse import urlsplit

LIMITE = 2 * 1024 * 1024
AGENTE = "Waytempo"


def texto(url: str, limite: int = LIMITE, timeout: float = 20) -> str:
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https"):
        raise ValueError(_("Use um endereço http ou https."))
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "text/markdown, text/plain, */*"})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as r:
            if urlsplit(r.geturl()).scheme not in ("http", "https"):
                raise ValueError(_("O endereço redirecionou para um lugar que não é http ou https."))
            dados = r.read(limite + 1)
            tipo = r.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(_("Arquivo não encontrado (HTTP 404). Confira o endereço.")) from None
        raise ValueError(_("O servidor recusou o pedido (HTTP {codigo}).").format(codigo=e.code)) from None
    except TimeoutError:
        raise ValueError(_("O servidor demorou demais para responder.")) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise ValueError(_("O servidor demorou demais para responder.")) from None
        raise ValueError(_("Não foi possível conectar a {host}.").format(host=partes.hostname or url)) from None
    if len(dados) > limite:
        raise ValueError(_("O arquivo passa de {mb} MB.").format(mb=limite // (1024 * 1024)))
    try:
        conteudo = dados.decode(tipo, errors="replace")
    except LookupError:
        conteudo = dados.decode("utf-8", errors="replace")
    inicio = conteudo.lstrip()[:200].lower()
    if inicio.startswith(("<!doctype html", "<html")):
        raise ValueError(_("O endereço devolveu uma página da web, não um arquivo Markdown."))
    return conteudo
