from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from gettext import gettext as _
from urllib.parse import urlsplit

CHAVEIRO = "ia"
AGENTE = "Waytempo"
TIMEOUT = 180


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


def conversar(base: str, modelo: str, chave: str, mensagens: list[dict], timeout: float = TIMEOUT) -> str:
    """Só `model` e `messages`: `response_format`, `temperature` e `top_p` são recusados por alguns serviços."""
    base = base.strip().rstrip("/")
    if urlsplit(base).scheme not in ("http", "https"):
        raise ErroIA(_("Configure um endereço base http ou https."))
    if not modelo.strip():
        raise ErroIA(_("Configure o modelo."))
    cabecalhos = {"Content-Type": "application/json", "User-Agent": AGENTE}
    if chave:
        cabecalhos["Authorization"] = f"Bearer {chave}"
    corpo = json.dumps({"model": modelo.strip(), "messages": mensagens}).encode()
    pedido = urllib.request.Request(f"{base}/chat/completions", data=corpo, headers=cabecalhos, method="POST")
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as r:
            resposta = r.read()
    except urllib.error.HTTPError as e:
        raise ErroIA(_mensagem_http(e.code, e.read() if e.fp else b"")) from None
    except TimeoutError:
        raise ErroIA(_("O serviço demorou demais para responder.")) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise ErroIA(_("O serviço demorou demais para responder.")) from None
        raise ErroIA(_("Não foi possível conectar a {host}.").format(host=urlsplit(base).netloc)) from None
    try:
        conteudo = json.loads(resposta)["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ErroIA(_("Resposta inesperada do serviço.")) from None
    if isinstance(conteudo, list):
        conteudo = "".join(p.get("text", "") for p in conteudo if isinstance(p, dict))
    if not isinstance(conteudo, str) or not conteudo.strip():
        raise ErroIA(_("O serviço respondeu vazio."))
    return conteudo


def testar(base: str, modelo: str, chave: str) -> str:
    return conversar(base, modelo, chave, [{"role": "user", "content": "Responda só: ok"}], timeout=60)


def extrair_json(texto: str) -> dict:
    cerca = re.search(r"```(?:json)?\s*\n(.*?)```", texto, re.S)
    candidatos = [cerca.group(1)] if cerca else []
    candidatos.append(texto)
    decodificador = json.JSONDecoder()
    for c in candidatos:
        for m in re.finditer(r"\{", c):
            try:
                obj, _fim = decodificador.raw_decode(c, m.start())
            except ValueError:
                continue
            if isinstance(obj, dict):
                return obj
    raise ErroIA(_("A resposta não trouxe um objeto JSON."))
