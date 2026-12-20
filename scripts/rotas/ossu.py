from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

from scripts.rotas import tabelas as md
from scripts.rotas.pacote import commit_da_fonte, gravar

ID = "ossu-cs"
FONTE_URL = "https://github.com/ossu/computer-science"
COPYRIGHT = "Copyright (c) 2015-2023 Open Source Society University"
BLOB = FONTE_URL + "/blob/master/"
VAZIAS = frozenset({"a", "an", "the", "of", "to", "from", "and", "for", "in", "with", "using", "your", "on"})

# A fonte não dá duração para o projeto final: dez semanas a dez horas.
HORAS_PROJETO_FINAL = 100.0
SEMANAS_POR_MES = 52 / 12

# Nomes da coluna Prerequisites que a comparação por palavras não resolve sozinha.
APELIDOS = {"from nand to tetris part i": "Build a Modern Computer from First Principles: From Nand to Tetris"}

ROTA = {
    "id": ID,
    "nome": "OSSU Computer Science",
    "descricao": "A complete computer science education with free online courses, equivalent to an undergraduate degree.",
    "versao": "1",
    "idioma": "en",
    "licenca": "MIT",
    "atribuicao": "Open Source Society University, Computer Science curriculum (MIT), github.com/ossu/computer-science",
    "gerada_por": "scripts/rotas/ossu.py",
}


@dataclass
class Curso:
    titulo: str
    url: str
    trilha: str
    alternativas: list[dict]
    duracao: str
    esforco: str
    horas: float | None
    prereq: str
    apoio: list[dict]
    nota: str


def url_absoluta(u: str) -> str:
    if u.startswith(("http://", "https://")):
        return u
    if u.startswith("#"):
        return FONTE_URL + u
    return urljoin(BLOB, u)


def media(celula: str, unidade: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:[-–]\s*(\d+(?:\.\d+)?))?\s*" + unidade, md.texto(celula))
    if not m:
        return None
    a = float(m.group(1))
    return (a + float(m.group(2))) / 2 if m.group(2) else a


def semanas(celula: str) -> float | None:
    s = media(celula, "weeks?")
    if s is None:
        meses = media(celula, "months?")
        s = meses * SEMANAS_POR_MES if meses is not None else None
    return s


def horas(duracao: str, esforco: str) -> float | None:
    s, h = semanas(duracao), media(esforco, "hours?/week")
    return round(s * h, 1) if s and h else None


def apoio_da_discussao(celula: str) -> list[dict]:
    out = []
    for t, u in md.links(celula):
        nome = "Discord" if t.lower() == "chat" else f"Discord ({t})"
        out.append({"titulo": nome, "url": url_absoluta(u)})
    return out


def curso(linha: dict[str, str], trilha: str) -> Curso:
    cel = linha["courses"]
    ls = md.links(cel)
    titulo, url = ls[0]
    alternativas = [{"titulo": "Alternative", "url": url_absoluta(u)} for t, u in ls[1:]]
    extra = linha.get("notes", "") or linha.get("additional text / assignments", "")
    apoio = [{"titulo": t, "url": url_absoluta(u)} for t, u in md.links(extra)]
    nota = "" if md.links(extra) or md.vazio(extra) else md.texto(extra)
    duracao, esforco = linha.get("duration", ""), linha.get("effort", "")
    return Curso(
        titulo=titulo.rstrip("*").strip(),
        url=url_absoluta(url),
        trilha=trilha,
        alternativas=alternativas,
        duracao="" if md.vazio(duracao) else md.texto(duracao),
        esforco="" if md.vazio(esforco) else md.texto(esforco).replace("–", "-"),
        horas=horas(duracao, esforco),
        prereq=linha.get("prerequisites", ""),
        apoio=apoio + apoio_da_discussao(linha.get("discussion", "")),
        nota=nota,
    )


def ler(texto: str) -> dict:
    blocos: dict[str, list] = {"intro": [], "core": [], "avancado": [], "projeto": []}
    secao = None
    for s in md.secoes(texto):
        if s.nivel == 1:
            secao = None
        if s.nivel == 2:
            secao = {"Intro CS": "intro", "Core CS": "core", "Advanced CS": "avancado", "Final project": "projeto"}.get(
                s.titulo
            )
        if secao is None:
            continue
        trilha = s.titulo
        for tab in s.tabelas:
            cursos = [curso(linha, trilha) for linha in tab.linhas]
            escolha = "choose **one**" in tab.antes.lower() or "choose one" in tab.antes.lower()
            blocos[secao].append((trilha, cursos, escolha))
    return blocos


def resolver(prereq: str, proprio: str, cursos: list[Curso], trilhas: dict[str, list[str]]) -> tuple[list[str], str]:
    if md.vazio(prereq):
        return [], ""
    requer: list[str] = []
    resto = []
    for pedaco in md.texto(prereq).split(","):
        p = re.sub(r"^(and|or)\s+", "", pedaco.strip(), flags=re.I)
        alvo = APELIDOS.get(" ".join(md.palavras(p)), p)
        ps = set(md.palavras(alvo))
        secao = [n for n, ids in trilhas.items() if set(md.palavras(n)) == ps]
        achados = [c for c in cursos if c.titulo != proprio and ps and ps <= set(md.palavras(c.titulo))]
        if secao:
            requer += [i for i in trilhas[secao[0]] if i not in requer]
        elif len(achados) == 1:
            i = topico_id(achados[0].titulo)
            if i not in requer:
                requer.append(i)
        else:
            resto.append(p)
    return requer, ", ".join(resto)


def topico_id(titulo: str) -> str:
    if ":" in titulo:
        antes, depois = titulo.split(":", 1)
        return md.slug(" ".join(md.palavras(antes)[:2]) + " " + depois, VAZIAS)
    return md.slug(titulo, VAZIAS)


def resumo(partes: list[str]) -> str:
    return " ".join(p if p.endswith(".") else p + "." for p in partes if p)


def topico(c: Curso, cursos: list[Curso], trilhas: dict[str, list[str]]) -> dict:
    requer, resto = resolver(c.prereq, c.titulo, cursos, trilhas)
    ritmo = ", ".join(x for x in (c.duracao, c.esforco) if x)
    return {
        "id": topico_id(c.titulo),
        "titulo": c.titulo,
        "horas": c.horas,
        # Tupla porque o gravador omite lista vazia, e sem `requer` o carregador encadeia com o tópico anterior.
        "requer": tuple(requer),
        "resumo": resumo([ritmo, f"Also assumes: {resto}" if resto else "", c.nota]),
        "links": [{"titulo": c.titulo, "url": c.url}, *c.alternativas],
        "apoio": c.apoio,
    }


def topico_de_escolha(opcoes: list[Curso], cursos: list[Curso], trilhas: dict[str, list[str]]) -> dict:
    ts = [topico(c, cursos, trilhas) for c in opcoes]
    return {
        "id": ts[0]["id"],
        "titulo": " or ".join(c.titulo for c in opcoes),
        "horas": max(t["horas"] for t in ts),
        "requer": tuple(r for t in ts for r in t["requer"]),
        "resumo": resumo(["Choose one of these courses", *(f"{c.titulo}: {c.duracao}, {c.esforco}" for c in opcoes)]),
        "links": [l for t in ts for l in t["links"]],
        "apoio": [a for t in ts for a in t["apoio"]],
    }


def trilha_id(nome: str) -> str:
    return md.slug(nome)


def opcional(c: Curso) -> dict:
    partes = [", ".join(x for x in (c.duracao, c.esforco) if x)]
    if not md.vazio(c.prereq):
        partes.append(f"Prerequisites: {md.texto(c.prereq)}")
    return {"titulo": f"{c.trilha} · {c.titulo}", "url": c.url, "nota": resumo(partes)}


def fases(texto: str) -> list[dict]:
    blocos = ler(texto)
    todos = [c for _, cs, _ in blocos["intro"] + blocos["core"] for c in cs]
    trilhas_ids: dict[str, list[str]] = {}
    for nome, cs, _ in blocos["core"]:
        trilhas_ids.setdefault(nome, []).extend(topico_id(c.titulo) for c in cs)

    def montar(grupo):
        trilhas: dict[str, dict] = {}
        for nome, cs, escolha in grupo:
            tr = trilhas.setdefault(nome, {"id": trilha_id(nome), "nome": nome, "topicos": []})
            if escolha:
                tr["topicos"].append(topico_de_escolha(cs, todos, trilhas_ids))
            else:
                tr["topicos"] += [topico(c, todos, trilhas_ids) for c in cs]
        lista = list(trilhas.values())
        return lista, [t["id"] for tr in lista for t in tr["topicos"]]

    intro, roteiro_intro = montar(blocos["intro"])
    core, roteiro_core = montar(blocos["core"])
    ids = roteiro_intro + roteiro_core
    if len(set(ids)) != len(ids):
        raise ValueError("id de tópico repetido")
    sem_horas = [t["titulo"] for tr in intro + core for t in tr["topicos"] if not t["horas"]]
    if sem_horas:
        raise ValueError(f"curso sem duração ou esforço: {sem_horas}")

    projeto = {
        "id": "final-project",
        "titulo": "Final project",
        "horas": HORAS_PROJETO_FINAL,
        "requer": (),
        "resumo": "Identify a problem you can solve with what you learned and build the solution, "
        "either something new or an improvement to a tool you use. Estimated hours: the source gives no duration.",
        "links": [{"titulo": "Final project (OSSU)", "url": FONTE_URL + "#final-project"}],
    }
    opcionais = [opcional(c) for _, cs, _ in blocos["avancado"] for c in cs]
    opcionais += [
        {**opcional(c), "titulo": f"Project-oriented · {c.titulo}"} for _, cs, _ in blocos["projeto"] for c in cs
    ]
    return [
        {
            "id": 0,
            "nome": "Intro CS",
            "curto": "Intro CS",
            "descricao": "A first course to try out computer science and programming and see if it is right for you.",
            "como_seguir": "One course, about 14 weeks. If you finish it wanting more, move on to Core CS.",
            "roteiro": roteiro_intro,
            "trilhas": intro,
        },
        {
            "id": 1,
            "nome": "Core CS",
            "curto": "Core CS",
            "descricao": "Required coursework, roughly the first three years of a computer science degree. "
            "Assumes high school math: algebra, geometry and pre-calculus.",
            "como_seguir": "Every course here is required. The tracks can run side by side; "
            "a course only waits for the prerequisites listed in the source.",
            "roteiro": roteiro_core,
            "trilhas": core,
        },
        {
            "id": 2,
            "nome": "Advanced CS and final project",
            "curto": "Final project",
            "descricao": "Electives from Advanced CS chosen by interest, then a project that solves "
            "a real problem with what you learned.",
            "como_seguir": "Advanced CS is listed as extras: take the courses relevant to the field you intend "
            "to go into, not all of them. Then build the final project.",
            "roteiro": ["final-project"],
            "trilhas": [{"id": "final-project", "nome": "Final project", "topicos": [projeto]}],
            "opcionais": opcionais,
            "chefao": {
                "nome": "OSSU final project",
                "descricao": "A project of your own that validates, consolidates and displays your knowledge.",
                "requisitos": [
                    {"id": "final-problem", "titulo": "Problem chosen and scope written", "peso": 50},
                    {"id": "final-repo", "titulo": "Repository linked to the phase", "peso": 50, "auto": "repo"},
                    {"id": "final-readme", "titulo": "README explaining the project", "peso": 75, "auto": "readme"},
                    {"id": "final-done", "titulo": "Project working and finished", "peso": 150},
                    {"id": "final-peers", "titulo": "Shared with the community for feedback", "peso": 75},
                ],
            },
        },
    ]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("fonte", type=Path)
    ap.add_argument("--destino", type=Path)
    a = ap.parse_args(argv)
    texto = (a.fonte / "README.md").read_text(encoding="utf-8")
    rota = {**ROTA, "fonte": {"url": FONTE_URL, "commit": commit_da_fonte(a.fonte)}}
    print(gravar(rota, fases(texto), a.destino, copyright=COPYRIGHT))


if __name__ == "__main__":
    main()
