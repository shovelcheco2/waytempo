from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
SEPARADOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
TITULO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


@dataclass
class Tabela:
    cabecalho: list[str]
    linhas: list[dict[str, str]]
    antes: str = ""


@dataclass
class Secao:
    nivel: int
    titulo: str
    texto: list[str] = field(default_factory=list)
    tabelas: list[Tabela] = field(default_factory=list)


def sem_comentarios(texto: str) -> str:
    return re.sub(r"<!--.*?-->", "", texto, flags=re.S)


def celulas(linha: str) -> list[str]:
    s = linha.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def secoes(texto: str) -> list[Secao]:
    linhas = sem_comentarios(texto).splitlines()
    out = [Secao(0, "")]
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        m = TITULO.match(linha)
        if m:
            out.append(Secao(len(m.group(1)), m.group(2)))
            i += 1
            continue
        if "|" in linha and i + 1 < len(linhas) and SEPARADOR.match(linhas[i + 1]):
            cab = [c.lower() for c in celulas(linha)]
            corpo = []
            i += 2
            while i < len(linhas) and "|" in linhas[i] and linhas[i].strip():
                cs = celulas(linhas[i])
                corpo.append({k: (cs[n] if n < len(cs) else "") for n, k in enumerate(cab)})
                i += 1
            antes = next((t for t in reversed(out[-1].texto) if t.strip()), "")
            out[-1].tabelas.append(Tabela(cab, corpo, antes))
            continue
        out[-1].texto.append(linha)
        i += 1
    return out


def links(celula: str) -> list[tuple[str, str]]:
    return [(t.strip(), u) for t, u in LINK.findall(celula)]


def texto(celula: str) -> str:
    s = LINK.sub(lambda m: m.group(1), celula)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = s.replace("\\-", "-").replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def vazio(celula: str) -> bool:
    return texto(celula).lower() in ("", "-", "–", "none")


def ascii_minusculo(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def palavras(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", ascii_minusculo(s))


def slug(s: str, vazias: frozenset[str] = frozenset(), maximo: int = 6) -> str:
    ps = [p for p in palavras(s) if p not in vazias] or palavras(s)
    return "-".join(ps[:maximo])
