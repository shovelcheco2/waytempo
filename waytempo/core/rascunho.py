from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from gettext import gettext as _
from urllib.parse import urljoin, urlsplit

from .catalogo import slug

HORAS_TOPICO = 2.0
MAX_TOPICOS = 400
_TITULO_MAX = 120

_CERCA = re.compile(r"^\s*(```|~~~)")
_TITULO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
_LINHA_TABELA = re.compile(r"^\s*\|(.*)$")
_SEPARADOR_TABELA = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_IMAGEM = re.compile(r"!\[[^\]]{0,500}\]\([^)]{0,1000}\)|!\[[^\]]{0,500}\]\[[^\]]{0,500}\]")
_LINK = re.compile(r"\[([^\]]{0,500})\]\(\s*<?([^)\s>]{1,1000})>?(?:\s+\"[^\"]{0,500}\")?\s*\)")
_LINK_REF = re.compile(r"\[([^\]]{1,500})\]\[([^\]]{0,500})\]")
_DEF_REF = re.compile(r"^\s{0,3}\[([^\]]{1,500})\]:\s*<?(\S+?)>?(?:\s+.*)?$")
_AUTOLINK = re.compile(r"<(https?://[^>\s]{1,1000})>")
_URL_SOLTA = re.compile(r"(?<![(<\[])\bhttps?://[^\s)<>\]]+")
_HTML = re.compile(r"<[^<>]{1,500}>")
_LINHA_MAX = 2000
_ENFASE = re.compile(r"[*_`~]+")

_SUMARIO = {"indice", "sumario", "table-of-contents", "contents", "conteudo", "toc", "indice-de-conteudo"}
_NAO_CONTEUDO = (
    "licen",
    "contribu",
    "como-contribuir",
    "agradec",
    "acknowledg",
    "sponsor",
    "patrocin",
    "apoiadores",
    "backers",
    "code-of-conduct",
    "codigo-de-conduta",
    "changelog",
    "historico-de-versoes",
    "team",
    "equipe",
    "autores",
    "authors",
    "maintainers",
    "mantenedores",
)


@dataclass
class Rascunho:
    rota: dict
    fases: list[dict]
    ignoradas: list[str] = field(default_factory=list)
    cortado: bool = False

    @property
    def n_topicos(self) -> int:
        return sum(len(tr["topicos"]) for f in self.fases for tr in f["trilhas"])


def endereco_cru(url: str) -> tuple[str, str]:
    """Devolve o endereço do Markdown cru e a base para resolver links relativos do texto."""
    url = url.strip()
    if not re.match(r"^[a-z][a-z0-9+.-]*://", url, re.I):
        url = "https://" + url
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise ValueError(_("Use um endereço http ou https."))
    host = partes.netloc.lower().removeprefix("www.")
    caminho = [p for p in partes.path.split("/") if p]
    if host != "github.com" or len(caminho) < 2:
        return url, url
    dono, repo = caminho[0], caminho[1].removesuffix(".git")
    web = f"https://github.com/{dono}/{repo}"
    cru = f"https://raw.githubusercontent.com/{dono}/{repo}"
    if len(caminho) >= 4 and caminho[2] in ("blob", "raw"):
        resto = "/".join(caminho[3:])
        return f"{cru}/{resto}", f"{web}/blob/{resto}"
    if len(caminho) >= 4 and caminho[2] == "tree":
        resto = "/".join(caminho[3:])
        return f"{cru}/{resto}/README.md", f"{web}/blob/{resto}/"
    if len(caminho) == 2:
        return f"{cru}/HEAD/README.md", f"{web}/blob/HEAD/"
    raise ValueError(_("Este endereço do GitHub não aponta para um arquivo Markdown."))


def _limpar(texto: str) -> str:
    texto = _LINK.sub(lambda m: m.group(1), texto)
    texto = _LINK_REF.sub(lambda m: m.group(1), texto)
    texto = _AUTOLINK.sub(lambda m: m.group(1), texto)
    texto = _HTML.sub("", texto)
    texto = _ENFASE.sub("", texto)
    return re.sub(r"\s+", " ", texto).strip(" :–—-|")


def _curto(texto: str, limite: int = _TITULO_MAX) -> str:
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def _links(texto: str, base: str, refs: dict[str, str]) -> list[dict]:
    achados = []
    for m in _LINK.finditer(texto):
        achados.append((_limpar(m.group(1)), m.group(2)))
    for m in _LINK_REF.finditer(texto):
        url = refs.get((m.group(2) or m.group(1)).casefold())
        if url:
            achados.append((_limpar(m.group(1)), url))
    for m in _AUTOLINK.finditer(texto):
        achados.append((m.group(1), m.group(1)))
    if not achados:
        achados = [(u, u) for u in _URL_SOLTA.findall(texto)]
    links, vistos = [], set()
    for titulo, url in achados:
        if not titulo or url.startswith("#"):
            continue
        url = urljoin(base, url)
        if urlsplit(url).scheme not in ("http", "https") or url in vistos:
            continue
        vistos.add(url)
        links.append({"titulo": _curto(titulo), "url": url})
    return links


def _nao_conteudo(titulo: str) -> bool:
    s = slug(titulo)
    return s in _SUMARIO or s.startswith(_NAO_CONTEUDO)


def _idioma(texto: str) -> str:
    palavras = Counter(re.findall(r"[a-zà-ú]+", texto.lower()))
    pt = sum(palavras[p] for p in ("de", "para", "com", "que", "uma", "os", "das", "dos", "você", "não"))
    en = sum(palavras[p] for p in ("the", "and", "for", "with", "you", "to", "of", "is", "this"))
    return "pt-BR" if pt > en else "en"


def _nome_pela_url(url: str) -> str:
    caminho = [p for p in urlsplit(url).path.split("/") if p]
    if urlsplit(url).netloc.removeprefix("www.") == "github.com" and len(caminho) >= 2:
        return caminho[1].removesuffix(".git").replace("-", " ").replace("_", " ")
    return _("Rota importada")


def _nivel_das_fases(titulos: list[int]) -> int:
    contagem = Counter(titulos)
    for nivel in (1, 2, 3):
        if contagem[nivel] > 1:
            return nivel
    return 2


def _sem_comentarios(texto: str) -> str:
    partes, i = [], 0
    while (ini := texto.find("<!--", i)) >= 0:
        partes.append(texto[i:ini])
        fim = texto.find("-->", ini + 4)
        if fim < 0:
            return "".join(partes)
        i = fim + 3
    partes.append(texto[i:])
    return "".join(partes)


def montar(texto: str, url: str, base: str | None = None) -> Rascunho:
    base = base or url
    texto = _sem_comentarios(texto)
    linhas = []
    na_cerca = False
    for linha in texto.splitlines():
        # Linha longa demais não é item de lista de estudo, e cortá-la mantém as regex em tempo linear.
        linha = linha[:_LINHA_MAX]
        if _CERCA.match(linha):
            na_cerca = not na_cerca
            continue
        if not na_cerca:
            linhas.append(linha)
    refs = {}
    for linha in linhas:
        m = _DEF_REF.match(linha)
        if m:
            refs[m.group(1).casefold()] = m.group(2)
    titulos = [(len(m.group(1)), _limpar(m.group(2))) for m in map(_TITULO.match, linhas) if m]
    nivel_fase = _nivel_das_fases([n for n, _t in titulos])
    nome = next((t for n, t in titulos if n < nivel_fase and t), "") or _nome_pela_url(url)

    ids_topico: set[str] = set()
    ids_trilha: set[str] = set()
    fases: list[dict] = []
    antes = {"nome": nome, "descricao": "", "trilhas": []}
    fase = antes
    trilha: dict | None = None
    ignorando = 0
    ignoradas: list[str] = []
    cortado = False
    aguardando_descricao = False
    em_tabela = False

    def unico(base_id: str, usados: set[str], padrao: str) -> str:
        b = base_id[:50].strip("-") or padrao
        i, n = b, 2
        while i in usados:
            i, n = f"{b}-{n}", n + 1
        usados.add(i)
        return i

    def nova_trilha(nome_trilha: str) -> dict:
        tr = {"id": unico(slug(nome_trilha), ids_trilha, "trilha"), "nome": nome_trilha, "topicos": []}
        fase["trilhas"].append(tr)
        return tr

    for linha in linhas:
        m = _TITULO.match(linha)
        if m:
            em_tabela = False
            nivel, titulo = len(m.group(1)), _limpar(m.group(2))
            if ignorando and nivel > ignorando:
                continue
            ignorando = 0
            if nivel > nivel_fase + 1 or nivel < nivel_fase:
                continue
            if _nao_conteudo(titulo):
                ignorando = nivel
                ignoradas.append(titulo)
                continue
            if nivel == nivel_fase:
                fase = {"nome": titulo or _("Fase"), "descricao": "", "trilhas": []}
                fases.append(fase)
                trilha = None
                aguardando_descricao = True
            else:
                trilha = nova_trilha(titulo or fase["nome"])
                aguardando_descricao = False
            continue
        if ignorando or _DEF_REF.match(linha):
            continue
        if "|" in linha and _SEPARADOR_TABELA.match(linha):
            em_tabela = True
            continue
        if not linha.strip():
            em_tabela = False
        item = _ITEM.match(linha)
        # Tabelas GFM aceitam linhas sem a barra inicial, e alguns READMEs grandes só usam essa forma.
        com_barra = _LINHA_TABELA.match(linha)
        tabela = com_barra.group(1) if com_barra else (linha if em_tabela and "|" in linha else None)
        if not item and tabela is None:
            corrido = _limpar(_IMAGEM.sub("", linha))
            if aguardando_descricao and corrido:
                fase["descricao"] = _curto(" ".join(filter(None, [fase["descricao"], corrido])), 300)
            elif not corrido and fase["descricao"]:
                aguardando_descricao = False
            continue
        aguardando_descricao = False
        conteudo = _IMAGEM.sub("", item.group(1) if item else tabela)
        links = _links(conteudo, base, refs)
        if not links:
            continue
        if item:
            titulo = _limpar(conteudo)
        else:
            celulas = [_limpar(c) for c in conteudo.split("|")]
            titulo = next((c for c in celulas if c), "")
        titulo = _curto(titulo or links[0]["titulo"])
        if len(ids_topico) >= MAX_TOPICOS:
            cortado = True
            continue
        if trilha is None:
            trilha = nova_trilha(fase["nome"])
        trilha["topicos"].append(
            {
                "id": unico(slug(titulo), ids_topico, "topico"),
                "titulo": titulo,
                "horas": HORAS_TOPICO,
                "nota": _("Horas estimadas"),
                "links": links,
            }
        )

    if not any(tr["topicos"] for f in fases for tr in f["trilhas"]):
        fases = [antes]
    saida = []
    for f in fases:
        trilhas = [tr for tr in f["trilhas"] if tr["topicos"]]
        if trilhas:
            saida.append({"id": len(saida) + 1, "nome": f["nome"], "descricao": f["descricao"], "trilhas": trilhas})
    rota = {
        "id": "",
        "nome": nome,
        "versao": "1",
        "idioma": _idioma(texto),
        "descricao": _("Rascunho importado de um link. As horas são estimadas."),
        "licenca": _("fonte importada: confira a licença"),
        "atribuicao": _("Importada de {url}").format(url=url),
        "fonte": {"url": url},
    }
    return Rascunho(rota, saida, ignoradas, cortado)
