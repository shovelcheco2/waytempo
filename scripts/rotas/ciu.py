from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from scripts.rotas.pacote import RAIZ, commit_da_fonte, gravar

ROTA_ID = "coding-interview-university"
FONTE_URL = "https://github.com/jwasham/coding-interview-university"
CACHE_PADRAO = RAIZ / "scripts" / "rotas" / "cache" / "ciu-horas.json"
YT_DLP = Path.home() / ".local" / "bin" / "yt-dlp"

# Sem duração medível, cada tipo de item vale uma estimativa fixa, em horas.
ESTIMATIVA = {
    "video": 0.5,
    "video_por_aula": 0.2,
    "curso": 20.0,
    "livro": 2.0,
    "codigo": 0.25,
    "artigo": 0.25,
    "exercicio": 0.5,
}

# "sub": cada "### " vira tópico; "unico": a seção inteira é um tópico;
# "grupos": cada item de primeiro nível com subitens vira tópico, e os itens soltos formam um tópico com o nome da seção.
FASES = [
    (
        "Complexity and Data Structures",
        "Big-O and data structures",
        "Big-O notation, then arrays, linked lists, stacks, queues and hash tables, implemented by hand.",
        [
            ("Algorithmic complexity / Big-O / Asymptotic analysis", "unico"),
            ("Data Structures", "sub"),
            ("More Knowledge", "sub"),
        ],
    ),
    (
        "Trees, Sorting and Graphs",
        "Trees, sorting, graphs",
        "Binary search trees, heaps, the classic sorting algorithms and graph representations and traversals.",
        [("Trees", "sub"), ("Sorting", "unico"), ("Graphs", "unico")],
    ),
    (
        "Even More Knowledge",
        "More knowledge",
        "Recursion, dynamic programming, design patterns, probability, NP-completeness, how computers run programs, caches, processes, testing, strings, tries, numbers, Unicode and networking, closing with a short review.",
        [("Even More Knowledge", "sub"), ("Final Review", "unico")],
    ),
    (
        "System Design, Scalability, Data Handling",
        "System design",
        "Optional. The original plan recommends it for people with 4+ years of experience.",
        [("System Design, Scalability, Data Handling", "grupos")],
    ),
    (
        "Additional Learning",
        "Additional learning",
        "Optional extras: compilers, editors, Unix tools, information theory, security, advanced data structures and more detail on earlier subjects.",
        [("Additional Learning", "sub"), ("Additional Detail on Some Subjects", "grupos")],
    ),
]

SECAO_LIVROS = "Books for Data Structures and Algorithms"
NAO_FAZER = re.compile(r"\bwill not implement\b", re.I)
# Seções de assuntos independentes: sem isso o carregador encadeia cada tópico ao anterior.
SEM_ORDEM = {"Even More Knowledge", "Additional Learning", "Additional Detail on Some Subjects"}

LINK = re.compile(r"\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(((?:[^()\s]|\([^()\s]*\))+)\)")
YT_VIDEO = re.compile(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/|live/)|youtu\.be/)([\w-]{11})")
YT_LISTA = re.compile(r"[?&]list=([\w-]+)")
N_VIDEOS = re.compile(r"\((\d+)\s+videos?\)", re.I)
CHECK = re.compile(r"^- \[[ x]\]\s*")
SUB = re.compile(r"^- ### (.+)$|^### (.+)$")


@dataclass
class Item:
    tipo: str
    titulo: str
    url: str
    yt: str = ""
    lista: str = ""
    inicio: int = 0
    aulas: int = 0


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.replace("*", " star")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def secoes(texto: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    atual = None
    for linha in texto.splitlines():
        if linha.startswith("## "):
            atual = linha[3:].strip()
            out[atual] = []
        elif atual is not None:
            out[atual].append(linha.expandtabs(4).rstrip())
    return out


def _recuo(linha: str) -> int:
    return len(linha) - len(linha.lstrip(" "))


def _rotulo(texto: str) -> str:
    t = re.sub(r"^(?:- )?(?:\[[ x]\]\s*)?", "", texto.strip())
    t = LINK.sub(lambda m: m.group(1), t)
    t = t.replace("**", "").strip()
    t = re.sub(r"\s*\((?:videos?|video series)\)", "", t, flags=re.I)
    return t.rstrip(":").strip()


def _curto(titulo: str) -> str:
    return titulo.split(":")[0].strip() if len(titulo) > 60 else titulo


def blocos(nome: str, linhas: list[str], modo: str) -> list[tuple[str, list[str]]]:
    if modo == "unico":
        return [(nome, linhas)]
    if modo == "sub":
        out: list[tuple[str, list[str]]] = []
        for linha in linhas:
            m = SUB.match(linha.strip())
            if m:
                out.append((_rotulo(m.group(1) or m.group(2)), []))
            elif out:
                out[-1][1].append(linha)
        return out
    soltos: list[str] = []
    out = []
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        if linha.startswith("- "):
            j = i + 1
            while j < len(linhas) and (not linhas[j].strip() or _recuo(linhas[j]) > 0):
                j += 1
            filhos = [x for x in linhas[i + 1 : j] if x.strip()]
            proprio = LINK.sub("", linha)
            if filhos and _rotulo(proprio).strip(" -") and any(LINK.search(x) for x in filhos):
                out.append((_curto(_rotulo(linha)), linhas[i:j]))
            else:
                if not soltos:
                    out.append((nome, soltos))
                soltos.extend(linhas[i:j])
            i = j
        else:
            i += 1
    return out


def _segundos(t: str) -> int:
    if t.isdigit():
        return int(t)
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", t)
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def classificar(titulo: str, url: str) -> Item:
    v = YT_VIDEO.search(url)
    lista = YT_LISTA.search(url)
    n = N_VIDEOS.search(titulo)
    if "youtube.com/playlist" in url and lista:
        return Item("playlist", titulo, url, lista=lista.group(1))
    if v and lista and n:
        return Item("playlist", titulo, url, lista=lista.group(1), aulas=int(n.group(1)))
    if v:
        t = re.search(r"[?&#]t=([\dhms]+)", url)
        return Item("yt", titulo, url, yt=v.group(1), inicio=_segundos(t.group(1)) if t else 0)
    host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    if "coursera.org" in host and "/lecture/" in url:
        return Item("video", titulo, url)
    if "coursera.org" in host and "/learn/" in url and re.search(r"/learn/[\w-]+/?$", url):
        return Item("curso", titulo, url)
    if n:
        return Item("video_por_aula", titulo, url, aulas=int(n.group(1)))
    if "youtube.com" in host or re.search(r"\bvideos?\b", titulo, re.I) or host in ("archive.org", "vimeo.com"):
        return Item("video", titulo, url)
    if host in ("amazon.com", "geni.us", "amzn.to") or "oreilly.com/library" in url:
        return Item("livro", titulo, url)
    if host in ("github.com", "gist.github.com") and "/blob/" in url:
        return Item("codigo", titulo, url)
    return Item("artigo", titulo, url)


def _tem_subtarefa(linhas: list[str], k: int) -> bool:
    recuo = _recuo(linhas[k])
    for x in linhas[k + 1 :]:
        if not x.strip():
            continue
        if _recuo(x) <= recuo:
            return False
        if CHECK.match(x.strip()) or LINK.search(x):
            return True
    return False


def itens(linhas: list[str]) -> tuple[list[Item], int]:
    out: list[Item] = []
    exercicios = 0
    pilha: list[tuple[int, str]] = []
    for k, linha in enumerate(linhas):
        texto = CHECK.sub("- ", linha.strip())
        if not texto.startswith(("- ", "* ")) and not LINK.search(texto):
            continue
        recuo = _recuo(linha)
        while pilha and pilha[-1][0] >= recuo:
            pilha.pop()
        links = [(m.group(1).strip(), m.group(2)) for m in LINK.finditer(texto)]
        links = [(t, u) for t, u in links if u.startswith("http")]
        if not links:
            if CHECK.match(linha.strip()) and not _tem_subtarefa(linhas, k) and not NAO_FAZER.search(texto):
                exercicios += 1
            pilha.append((recuo, _rotulo(texto)))
            continue
        pai = pilha[-1][1] if pilha else ""
        for t, u in links:
            titulo = _rotulo(t) or t
            if pai and len(titulo) <= 12:
                titulo = f"{pai}: {titulo}"
            out.append(classificar(titulo, u))
    return out, exercicios


def videos_e_listas(texto: str) -> tuple[set[str], set[str]]:
    vids: set[str] = set()
    listas: set[str] = set()
    sec = secoes(texto)
    for _, _, _, partes in FASES:
        for nome, modo in partes:
            for _, linhas in blocos(nome, sec[nome], modo):
                for it in itens(linhas)[0]:
                    if it.tipo == "yt":
                        vids.add(it.yt)
                    elif it.tipo == "playlist":
                        listas.add(it.lista)
    return vids, listas


def _horas(itens_: list[Item], exercicios: int, duracoes: dict) -> tuple[float, float]:
    medidas = 0.0
    estimadas = exercicios * ESTIMATIVA["exercicio"]
    for it in itens_:
        if it.tipo == "yt" and duracoes["videos"].get(it.yt):
            d = duracoes["videos"][it.yt]
            medidas += (d - it.inicio if it.inicio < d else d) / 3600
        elif it.tipo == "playlist" and duracoes["listas"].get(it.lista):
            medidas += duracoes["listas"][it.lista] / 3600
        elif it.tipo in ("yt", "playlist"):
            estimadas += ESTIMATIVA["video_por_aula"] * it.aulas if it.aulas else ESTIMATIVA["video"]
        elif it.tipo == "video_por_aula":
            estimadas += ESTIMATIVA["video_por_aula"] * it.aulas
        else:
            estimadas += ESTIMATIVA[it.tipo]
    return medidas, estimadas


def _duracao(horas: float) -> str:
    return f"{round(horas * 60)} min" if horas < 1 else f"{horas:.1f} h"


def _nota(medidas: float, estimadas: float) -> str:
    if estimadas == 0:
        return ""
    if medidas == 0:
        return f"Horas estimadas: {_duracao(estimadas)} para artigos, livros, exercícios e vídeos fora do YouTube."
    return (
        f"Horas estimadas em parte: {_duracao(medidas)} de vídeos do YouTube medidas, "
        f"{_duracao(estimadas)} estimadas para artigos, livros, exercícios e vídeos fora do YouTube."
    )


def _lista_da_url(url: str) -> str:
    m = YT_LISTA.search(url)
    return m.group(1) if m else ""


def topico(titulo: str, linhas: list[str], duracoes: dict, usados: set[str]) -> dict:
    lista, exercicios = itens(linhas)
    unicos: list[Item] = []
    vistos: set[str] = set()
    for it in lista:
        chave = it.yt or it.lista or it.url
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(it)
    listas = {it.lista for it in unicos if it.tipo == "playlist"}
    unicos = [it for it in unicos if not (it.tipo == "yt" and _lista_da_url(it.url) in listas)]
    medidas, estimadas = _horas(unicos, exercicios, duracoes)
    base = slug(titulo)
    ident = base
    n = 2
    while ident in usados:
        ident = f"{base}-{n}"
        n += 1
    usados.add(ident)
    medido = [it for it in unicos if it.tipo == "yt" and duracoes["videos"].get(it.yt)]
    return {
        "id": ident,
        "titulo": titulo,
        "horas": max(0.5, round(medidas + estimadas, 1)),
        "nota": _nota(medidas, estimadas),
        "links": [{"titulo": it.titulo, "url": it.url} for it in unicos if it not in medido],
        "videos": [{"yt": it.yt, "titulo": it.titulo, "idioma": "en"} for it in medido],
    }


def montar(texto: str, duracoes: dict) -> list[dict]:
    sec = secoes(texto)
    usados: set[str] = set()
    fases = []
    for fid, (nome, curto, descricao, partes) in enumerate(FASES):
        trilhas = []
        for secao, modo in partes:
            topicos = [topico(t, linhas, duracoes, usados) for t, linhas in blocos(secao, sec[secao], modo)]
            if secao in SEM_ORDEM:
                for t in topicos:
                    t["requer"] = ()
            trilhas.append({"id": slug(secao), "nome": secao, "topicos": topicos})
        fase = {"id": fid, "nome": nome, "curto": curto, "descricao": descricao, "trilhas": trilhas}
        if fid == 0 and SECAO_LIVROS in sec:
            livros, _ = itens(sec[SECAO_LIVROS])
            fase["opcionais"] = [{"titulo": i.titulo, "url": i.url} for i in livros]
        fases.append(fase)
    return fases


def rota(commit: str) -> dict:
    return {
        "id": ROTA_ID,
        "nome": "Coding Interview University",
        "descricao": "A multi-month self-study plan for computer science fundamentals: data structures, algorithms, complexity and systems.",
        "versao": "1",
        "idioma": "en",
        "licenca": "CC-BY-SA-4.0",
        "atribuicao": f"Coding Interview University, by John Washam and contributors ({FONTE_URL}), CC BY-SA 4.0. Adapted: sections grouped into phases, interview preparation left out.",
        "gerada_por": "scripts/rotas/ciu.py",
        "fonte": {"url": FONTE_URL, "commit": commit},
    }


def _yt_dlp(urls: list[str]) -> list[dict]:
    r = subprocess.run(
        [str(YT_DLP), "-j", "--flat-playlist", "--skip-download", "-i", "--no-warnings", *urls],
        capture_output=True,
        text=True,
    )
    return [json.loads(x) for x in r.stdout.splitlines() if x.strip()]


def medir(cache: dict, vids: set[str], listas: set[str], lote: int = 20, pausa: float = 2.0) -> None:
    faltam = sorted(v for v in vids if v not in cache["videos"])
    for i in range(0, len(faltam), lote):
        parte = faltam[i : i + lote]
        achados = {
            d.get("id"): d.get("duration") for d in _yt_dlp([f"https://www.youtube.com/watch?v={v}" for v in parte])
        }
        for v in parte:
            cache["videos"][v] = int(achados[v]) if achados.get(v) else None
        time.sleep(pausa)
    for lista in sorted(x for x in listas if x not in cache["listas"]):
        entradas = _yt_dlp([f"https://www.youtube.com/playlist?list={lista}"])
        duracoes = [int(d["duration"]) for d in entradas if d.get("duration")]
        cache["listas"][lista] = sum(duracoes) if duracoes else None
        time.sleep(pausa)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("clone", type=Path)
    p.add_argument("--cache-horas", type=Path, default=CACHE_PADRAO)
    p.add_argument("--sem-rede", action="store_true")
    a = p.parse_args()
    texto = (a.clone / "README.md").read_text(encoding="utf-8")
    cache = {"videos": {}, "listas": {}}
    if a.cache_horas.exists():
        cache = json.loads(a.cache_horas.read_text(encoding="utf-8"))
    if not a.sem_rede:
        medir(cache, *videos_e_listas(texto))
        a.cache_horas.parent.mkdir(parents=True, exist_ok=True)
        ordenado = {k: dict(sorted(cache[k].items())) for k in ("videos", "listas")}
        a.cache_horas.write_text(json.dumps(ordenado, indent=1) + "\n", encoding="utf-8")
    pasta = gravar(rota(commit_da_fonte(a.clone)), montar(texto, cache))
    print(pasta)


if __name__ == "__main__":
    main()
