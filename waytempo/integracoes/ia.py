from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from gettext import gettext as _
from urllib.parse import urlsplit

from . import rede

CHAVEIRO = "ia"
AGENTE = "Waytempo"
TIMEOUT = 180
LIMITE = 1024 * 1024
LIMITE_ERRO = 64 * 1024


@dataclass(frozen=True)
class Predefinicao:
    nome: str
    base: str
    modelo: str = ""
    precisa_chave: bool = True


PREDEFINICOES = {
    "openai": Predefinicao("OpenAI", "https://api.openai.com/v1"),
    "openrouter": Predefinicao("OpenRouter", "https://openrouter.ai/api/v1"),
    "ollama": Predefinicao(_("Ollama (local)"), "http://localhost:11434/v1", precisa_chave=False),
    "lmstudio": Predefinicao(_("LM Studio (local)"), "http://localhost:1234/v1", precisa_chave=False),
    "anthropic": Predefinicao("Anthropic", "https://api.anthropic.com/v1", "claude-opus-5-5"),
    "outro": Predefinicao(_("Outro"), ""),
}


class ErroIA(Exception):
    pass


def _mensagem_http(codigo: int, corpo: bytes) -> str:
    detalhe = ""
    try:
        erro = json.loads(corpo.decode("utf-8", "replace")).get("error")
        detalhe = erro.get("message", "") if isinstance(erro, dict) else str(erro or "")
    except (ValueError, AttributeError):
        pass
    detalhe = re.sub(r"\s+", " ", detalhe).strip()[:160]
    if codigo in (401, 403):
        texto = _("A chave foi recusada (HTTP {codigo}).")
    elif codigo == 404:
        texto = _("Endereço ou modelo não encontrado (HTTP {codigo}).")
    elif codigo == 429:
        texto = _("Limite de uso atingido. Tente mais tarde (HTTP {codigo}).")
    elif codigo >= 500:
        texto = _("O serviço falhou (HTTP {codigo}). Tente mais tarde.")
    else:
        texto = _("O serviço recusou o pedido (HTTP {codigo}).")
    texto = texto.format(codigo=codigo)
    return f"{texto} {detalhe}" if detalhe and codigo not in (401, 403) else texto


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Seguir redirecionamento levaria o cabeçalho Authorization para outro endereço.
_ABRIR = urllib.request.build_opener(_SemRedirecionar).open


def chave_do_chaveiro(base: str) -> str:
    return f"{CHAVEIRO}:{rede.origem(base)}"


def conversar(base: str, modelo: str, chave: str, mensagens: list[dict], timeout: float = TIMEOUT) -> str:
    """Só `model` e `messages`: `response_format`, `temperature` e `top_p` são recusados por alguns serviços."""
    base = base.strip().rstrip("/")
    partes = urlsplit(base)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ErroIA(_("Configure um endereço base http ou https."))
    if chave and partes.scheme == "http" and not rede.local(base):
        raise ErroIA(_("A chave só é enviada por https, ou por http para um serviço local."))
    if not modelo.strip():
        raise ErroIA(_("Configure o modelo."))
    servidor = rede.host(base)
    cabecalhos = {"Content-Type": "application/json", "User-Agent": AGENTE}
    if chave:
        cabecalhos["Authorization"] = f"Bearer {chave}"
    corpo = json.dumps({"model": modelo.strip(), "messages": mensagens}).encode()
    pedido = urllib.request.Request(f"{base}/chat/completions", data=corpo, headers=cabecalhos, method="POST")
    try:
        with _ABRIR(pedido, timeout=timeout) as r:
            resposta = rede.ler(r, LIMITE)
    except rede.RespostaGrande:
        raise ErroIA(_("A resposta do serviço é grande demais.")) from None
    except rede.RespostaIncompleta:
        raise ErroIA(_("A resposta do serviço veio incompleta. Tente de novo.")) from None
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            raise ErroIA(_("O serviço respondeu com redirecionamento; confira o endereço base.")) from None
        raise ErroIA(_mensagem_http(e.code, _corpo_do_erro(e))) from None
    except TimeoutError:
        raise ErroIA(_("O serviço demorou demais para responder.")) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise ErroIA(_("O serviço demorou demais para responder.")) from None
        raise ErroIA(_("Não foi possível conectar a {host}.").format(host=servidor)) from None
    except rede.ERROS_DE_CONEXAO:
        raise ErroIA(_("A conexão com {host} caiu. Tente de novo.").format(host=servidor)) from None
    try:
        conteudo = json.loads(resposta)["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        raise ErroIA(_("Resposta inesperada do serviço.")) from None
    if isinstance(conteudo, list):
        conteudo = "".join(
            p.get("text", "") for p in conteudo if isinstance(p, dict) and isinstance(p.get("text"), str)
        )
    if not isinstance(conteudo, str) or not conteudo.strip():
        raise ErroIA(_("O serviço respondeu vazio."))
    return conteudo


def _corpo_do_erro(e: urllib.error.HTTPError) -> bytes:
    try:
        return e.read(LIMITE_ERRO) if e.fp else b""
    except rede.ERROS_DE_CONEXAO:
        return b""


def testar(base: str, modelo: str, chave: str) -> str:
    return conversar(base, modelo, chave, [{"role": "user", "content": "Responda só: ok"}], timeout=60)


def extrair_json(texto: str) -> dict:
    """Uma tentativa por candidato, sem varrer cada `{`: a resposta vem de fora e pode ser enorme."""
    candidatos = []
    cerca = re.search(r"```(?:json)?[ \t]*\n(.*?)```", texto, re.S)
    if cerca:
        candidatos.append(cerca.group(1))
    candidatos.append(texto)
    inicio, fim = texto.find("{"), texto.rfind("}")
    if 0 <= inicio < fim:
        candidatos.append(texto[inicio : fim + 1])
    for c in candidatos:
        try:
            obj = json.loads(c)
        except (ValueError, RecursionError):
            continue
        if isinstance(obj, dict):
            return obj
    raise ErroIA(_("A resposta não trouxe um objeto JSON válido."))
