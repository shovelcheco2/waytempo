from __future__ import annotations

import argparse
import html
import json
import re
import time
import unicodedata
import urllib.request
from pathlib import Path

from scripts.rotas.pacote import RAIZ, commit_da_fonte, gravar

ROTA_ID = "odin-foundations-fullstack-js"
CURRICULO_URL = "https://github.com/TheOdinProject/curriculum"
APP_URL = "https://github.com/TheOdinProject/theodinproject"
SITE = "https://www.theodinproject.com/lessons/"
PAGINA_CURSO = "https://www.theodinproject.com/paths/{caminho}/courses/{curso}"
CACHE_PADRAO = RAIZ / "scripts" / "rotas" / "cache" / "odin-slugs.json"

# Os slugs do site vêm do histórico do banco (o curso de React já se chamou "React New"), então o seed não basta
# para deduzi-los: a fonte de verdade é a página de cada curso, guardada em cache. A dedução pelo seed, na ordem
# em que ele carrega os caminhos, só entra para lição que não aparece na página.
CAMINHOS = ["foundations", "full_stack_rails", "full_stack_javascript"]
ROTA_CAMINHOS = ["foundations", "full_stack_javascript"]
CURSOS_FORA = {"Getting Hired"}

# Horas estimadas: leitura da lição a 150 palavras por minuto, 15 min por link da tarefa e, em projetos,
# uma base de 4 h mais 1 h a cada 250 palavras do enunciado.
PALAVRAS_POR_MIN = 150
HORAS_POR_LINK = 0.25
PROJETO_BASE = 4.0
PROJETO_PALAVRAS_POR_HORA = 250

STR = r"'((?:\\.|[^'\\])*)'|\"((?:\\.|[^\"\\])*)\""
LICAO = re.compile(r"^\s+(?:" + STR + r")\s*=>\s*\{(.*?)^\s+\},?$", re.M | re.S)
DEF = re.compile(r"^def (\w+)", re.M)
CAMPO = re.compile(r"^\s+(\w+):\s*(?:" + STR + r"|(true|false))", re.M)
ATRIB = re.compile(r"^\s*(path|course|section)\.(title|short_title)\s*=\s*(?:" + STR + r")", re.M)
FETCH = re.compile(r"^\s*(\w+)\.fetch\((?:" + STR + r")\)", re.M)
LOAD = re.compile(r"^load '\./(db/fixtures/paths/[\w/]+\.rb)'", re.M)
LINK = re.compile(r"\[[^\]]*\]\((https?://[^)\s]+)\)")
SITE_LINK = re.compile(r"theodinproject\.com/lessons/([a-z0-9_-]+)")
LICAO_NA_PAGINA = re.compile(r'href="https://www\.theodinproject\.com/lessons/([a-z0-9_-]+)"(.*?)</a>', re.S)


def _str(m: re.Match, i: int) -> str:
    s = m.group(i) if m.group(i) is not None else m.group(i + 1)
    return re.sub(r"\\(.)", r"\1", s)


def parameterize(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9_-]+", "-", s.lower()).strip("-")


def licoes(texto_rb: str) -> tuple[str, dict[str, dict]]:
    nome = DEF.search(texto_rb).group(1)
    out = {}
    for m in LICAO.finditer(texto_rb):
        campos = {}
        for c in CAMPO.finditer(m.group(3)):
            campos[c.group(1)] = c.group(4) == "true" if c.group(4) else _str(c, 2)
        out[_str(m, 1)] = campos
    return nome, out


def estrutura(textos_rb: list[str]) -> list[dict]:
    cursos: list[dict] = []
    curto = ""
    for texto in textos_rb:
        eventos = sorted(
            [(m.start(), "atrib", m) for m in ATRIB.finditer(texto)]
            + [(m.start(), "fetch", m) for m in FETCH.finditer(texto)]
        )
        for _, tipo, m in eventos:
            if tipo == "fetch":
                cursos[-1]["secoes"][-1]["licoes"].append((m.group(1), _str(m, 2)))
            elif m.group(1) == "path" and m.group(2) == "short_title":
                curto = _str(m, 3)
            elif m.group(1) == "course":
                cursos.append({"titulo": _str(m, 3), "caminho_curto": curto, "secoes": []})
            elif m.group(1) == "section":
                cursos[-1]["secoes"].append({"titulo": _str(m, 3), "licoes": []})
    return cursos


def slugs(caminhos: dict[str, list[dict]], titulos: dict[tuple[str, str], str], conhecidos: set[str]) -> dict:
    usados: set[str] = set()
    out = {}
    for nome in CAMINHOS:
        for curso in caminhos[nome]:
            for secao in curso["secoes"]:
                for chave in secao["licoes"]:
                    titulo = titulos[chave]
                    curto = parameterize(f"{curso['titulo']} {titulo}")
                    longo = parameterize(f"{curso['caminho_curto']} {curso['titulo']} {titulo}")
                    s = longo if longo in conhecidos or curto in usados else curto
                    usados.add(s)
                    out[(nome, curso["titulo"], chave)] = s
    return out


def licoes_da_pagina(pagina: str) -> list[list[str]]:
    out = []
    for m in LICAO_NA_PAGINA.finditer(pagina):
        texto = html.unescape(re.sub(r"<title>.*?</title>|<[^>]+>", " ", m.group(2), flags=re.S))
        out.append([m.group(1), " ".join(texto.split()).lstrip("> ").strip()])
    return out


def chave_curso(caminho: str, curso: str) -> str:
    return f"{parameterize(caminho.replace('_', '-'))}/{parameterize(curso)}"


def baixar_paginas(cache: dict, caminhos: dict[str, list[dict]], pausa: float = 1.0) -> None:
    for nome in ROTA_CAMINHOS:
        for curso in caminhos[nome]:
            chave = chave_curso(nome, curso["titulo"])
            if chave in cache:
                continue
            cam, cur = chave.split("/")
            req = urllib.request.Request(
                PAGINA_CURSO.format(caminho=cam, curso=cur), headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                cache[chave] = licoes_da_pagina(r.read().decode("utf-8"))
            time.sleep(pausa)


def horas(md: str, projeto: bool) -> float:
    palavras = len(re.sub(r"```.*?```", " ", md, flags=re.S).split())
    tarefa = re.search(r"^### Assignment\s*$(.*?)(?=^### |\Z)", md, re.M | re.S)
    links = len(LINK.findall(tarefa.group(1))) if tarefa else 0
    h = palavras / PALAVRAS_POR_MIN / 60 + links * HORAS_POR_LINK
    if projeto:
        h += PROJETO_BASE + palavras / PROJETO_PALAVRAS_POR_HORA
    return max(0.5, round(h * 2) / 2)


def montar(
    caminhos: dict[str, list[dict]],
    dicts: dict[str, dict],
    markdown: dict[str, str],
    conhecidos: set[str],
    paginas: dict[str, list[list[str]]],
) -> list[dict]:
    titulos = {(d, k): v.get("title", k) for d, ls in dicts.items() for k, v in ls.items()}
    mapa = slugs(caminhos, titulos, conhecidos)
    deduzidos = []
    fases = []
    for nome in ROTA_CAMINHOS:
        for curso in caminhos[nome]:
            if curso["titulo"] in CURSOS_FORA:
                continue
            na_pagina = {t: sl for sl, t in paginas.get(chave_curso(nome, curso["titulo"]), [])}
            trilhas = []
            for secao in curso["secoes"]:
                topicos = []
                for chave in secao["licoes"]:
                    lic = dicts[chave[0]][chave[1]]
                    projeto = bool(lic.get("is_project"))
                    titulo = titulos[chave]
                    exibido = f"Project: {titulo}" if projeto else titulo
                    s = na_pagina.get(exibido)
                    if not s:
                        s = mapa[(nome, curso["titulo"], chave)]
                        deduzidos.append(s)
                    topicos.append(
                        {
                            "id": s,
                            "titulo": exibido,
                            "horas": horas(markdown.get(lic["github_path"], ""), projeto),
                            "nota": "Horas estimadas pelo tamanho da lição, pelos links da tarefa e, em projetos, por uma base fixa.",
                            "links": [{"titulo": titulo, "url": SITE + s}],
                        }
                    )
                trilhas.append({"id": parameterize(secao["titulo"]), "nome": secao["titulo"], "topicos": topicos})
            fases.append({"id": len(fases), "nome": curso["titulo"], "trilhas": trilhas})
    return fases, deduzidos


def rota(commit: str, commit_app: str) -> dict:
    return {
        "id": ROTA_ID,
        "nome": "The Odin Project: Foundations and Full Stack JavaScript",
        "descricao": "Web development from zero: HTML, CSS, JavaScript, Node.js and React, built around projects.",
        "versao": "1",
        "idioma": "en",
        "licenca": "CC-BY-NC-SA-4.0",
        "atribuicao": (
            f"The Odin Project curriculum ({CURRICULO_URL}), CC BY-NC-SA 4.0. "
            f"Course, section and lesson order from the seed files of {APP_URL} (MIT) at commit {commit_app}. "
            "Adapted: Getting Hired course left out; hours are estimates."
        ),
        "gerada_por": "scripts/rotas/odin.py",
        "fonte": {"url": CURRICULO_URL, "commit": commit},
    }


def ler(curriculo: Path, app: Path) -> tuple[dict, dict, dict, set]:
    dicts = {}
    for arq in sorted((app / "db" / "fixtures" / "lessons").glob("*.rb")):
        nome, ls = licoes(arq.read_text(encoding="utf-8"))
        dicts[nome] = ls
    caminhos = {}
    for nome in CAMINHOS:
        seed = app / "db" / "fixtures" / "paths" / nome / "seed.rb"
        texto = seed.read_text(encoding="utf-8")
        partes = [texto] + [(app / p).read_text(encoding="utf-8") for p in LOAD.findall(texto)]
        caminhos[nome] = estrutura(partes)
    markdown = {}
    conhecidos: set[str] = set()
    for md in curriculo.rglob("*.md"):
        texto = md.read_text(encoding="utf-8")
        markdown["/" + md.relative_to(curriculo).as_posix()] = texto
        conhecidos.update(SITE_LINK.findall(texto))
    return caminhos, dicts, markdown, conhecidos


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("curriculo", type=Path)
    p.add_argument("app", type=Path)
    p.add_argument("--cache-slugs", type=Path, default=CACHE_PADRAO)
    p.add_argument("--sem-rede", action="store_true")
    a = p.parse_args()
    caminhos, dicts, markdown, conhecidos = ler(a.curriculo, a.app)
    paginas = json.loads(a.cache_slugs.read_text(encoding="utf-8")) if a.cache_slugs.exists() else {}
    if not a.sem_rede:
        baixar_paginas(paginas, caminhos)
        a.cache_slugs.parent.mkdir(parents=True, exist_ok=True)
        a.cache_slugs.write_text(json.dumps(dict(sorted(paginas.items())), indent=1) + "\n", encoding="utf-8")
    fases, deduzidos = montar(caminhos, dicts, markdown, conhecidos, paginas)
    for s in deduzidos:
        print(f"slug deduzido do seed, fora da página do curso: {s}")
    print(gravar(rota(commit_da_fonte(a.curriculo), commit_da_fonte(a.app)), fases))


if __name__ == "__main__":
    main()
