from __future__ import annotations

import urllib.error
import urllib.request
from gettext import gettext as _
from urllib.parse import urlsplit

from . import rede

LIMITE = 2 * 1024 * 1024
AGENTE = "Waytempo"


class _RedirecionamentoRecusado(Exception):
    pass


class _Redirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        antes, depois = urlsplit(req.full_url).scheme, urlsplit(newurl).scheme
        if depois not in ("http", "https") or (antes == "https" and depois == "http"):
            raise _RedirecionamentoRecusado
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_ABRIR = urllib.request.build_opener(_Redirecionar).open


def texto(url: str, limite: int = LIMITE, timeout: float = 20) -> str:
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https"):
        raise ValueError(_("Use um endereço http ou https."))
    servidor = rede.host(url)
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "text/markdown, text/plain, */*"})
    try:
        with _ABRIR(pedido, timeout=timeout) as r:
            dados = rede.ler(r, limite)
            tipo = r.headers.get_content_charset() or "utf-8"
    except _RedirecionamentoRecusado:
        raise ValueError(_("O endereço redirecionou para um lugar inseguro ou que não é http ou https.")) from None
    except rede.RespostaGrande:
        raise ValueError(_("O arquivo passa de {mb} MB.").format(mb=limite // (1024 * 1024))) from None
    except rede.RespostaIncompleta:
        raise ValueError(_("O download veio incompleto. Tente de novo.")) from None
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            raise ValueError(_("O endereço redirecionou para um lugar inseguro ou que não é http ou https.")) from None
        if e.code == 404:
            raise ValueError(_("Arquivo não encontrado (HTTP 404). Confira o endereço.")) from None
        raise ValueError(_("O servidor recusou o pedido (HTTP {codigo}).").format(codigo=e.code)) from None
    except TimeoutError:
        raise ValueError(_("O servidor demorou demais para responder.")) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise ValueError(_("O servidor demorou demais para responder.")) from None
        raise ValueError(_("Não foi possível conectar a {host}.").format(host=servidor)) from None
    except rede.ERROS_DE_CONEXAO:
        raise ValueError(_("A conexão com {host} caiu. Tente de novo.").format(host=servidor)) from None
    try:
        conteudo = dados.decode(tipo, errors="replace")
    except LookupError:
        conteudo = dados.decode("utf-8", errors="replace")
    inicio = conteudo.lstrip()[:200].lower()
    if inicio.startswith(("<!doctype html", "<html")):
        raise ValueError(_("O endereço devolveu uma página da web, não um arquivo Markdown."))
    return conteudo
