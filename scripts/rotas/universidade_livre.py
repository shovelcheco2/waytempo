from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

from scripts.rotas import tabelas as md
from scripts.rotas.pacote import RAIZ, commit_da_fonte, gravar

ID = "universidade-livre"
FONTE_URL = "https://github.com/Universidade-Livre/ciencia-da-computacao"
COPYRIGHT = "Copyright (c) 2021 Universidade Brasileira Livre"
BLOB = FONTE_URL + "/blob/main/"
OSSU_BR = "https://github.com/ossu/computer-science-br"
CACHE = RAIZ / "scripts" / "rotas" / "cache" / "universidade-livre-horas.json"
VAZIAS = frozenset({"a", "o", "e", "de", "da", "do", "das", "dos", "em", "com", "para", "sobre"})

# Disciplina sem duração conhecida: um semestre leve, perto da média das playlists medidas.
HORAS_ESTIMADAS = 30.0

ROTA = {
    "id": ID,
    "nome": "Ciência da Computação (Universidade Livre)",
    "descricao": "Graduação em Ciência da Computação com cursos gratuitos, a maioria em português.",
    "versao": "1",
    "idioma": "pt-BR",
    "licenca": "MIT",
    "atribuicao": "Universidade Brasileira Livre, currículo de Ciência da Computação (MIT), "
    "github.com/Universidade-Livre/ciencia-da-computacao, derivado do OSSU Brasil "
    "(github.com/ossu/computer-science-br) e do OSSU Computer Science",
    "gerada_por": "scripts/rotas/universidade_livre.py",
}

ETAPA = re.compile(r"^(\d+)ª Etapa$")


def url_absoluta(u: str) -> str:
    if u.startswith(("http://", "https://")):
        return u
    return urljoin(BLOB, u)


def chave_youtube(url: str) -> str | None:
    p = urlparse(url)
    if "youtube.com" not in p.netloc and "youtu.be" not in p.netloc:
        return None
    q = parse_qs(p.query)
    if "list" in q:
        return "list:" + q["list"][0]
    if p.netloc.endswith("youtu.be"):
        return "video:" + p.path.strip("/")
    if "v" in q:
        return "video:" + q["v"][0]
    return None


def url_da_chave(chave: str) -> str:
    tipo, ident = chave.split(":", 1)
    if tipo == "list":
        return f"https://www.youtube.com/playlist?list={ident}"
    return f"https://www.youtube.com/watch?v={ident}"


def limpar_titulo(s: str) -> str:
    return re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹⁰]+", "", s).strip()


def ler(texto: str) -> tuple[list[tuple[int, list[dict]]], list[dict]]:
    etapas: list[tuple[int, list[dict]]] = []
    antes: list[dict] = []
    bloco = None
    for s in md.secoes(texto):
        if s.nivel == 1:
            bloco = "antes" if s.titulo == "Antes de começar" else None
        elif s.nivel == 2 and bloco != "antes":
            bloco = "obrigatorias" if s.titulo == "Obrigatórias" else None
        if bloco == "antes":
            for tab in s.tabelas:
                for linha in tab.linhas:
                    t, u = md.links(linha["curso"])[0]
                    antes.append(
                        {"titulo": limpar_titulo(t), "url": url_absoluta(u), "nota": md.texto(linha["conteúdos"])}
                    )
        elif bloco == "obrigatorias" and s.nivel == 3:
            m = ETAPA.match(s.titulo)
            if m:
                etapas.append((int(m.group(1)), [linha for tab in s.tabelas for linha in tab.linhas]))
    return etapas, antes


def urls_de_video(texto: str) -> list[str]:
    etapas, _ = ler(texto)
    return [md.links(linha["aulas em vídeo"])[0][1] for _, linhas in etapas for linha in linhas]


def topico_id(titulo: str) -> str:
    return md.slug(titulo, VAZIAS)


def fases(texto: str, duracoes: dict[str, dict]) -> list[dict]:
    etapas, antes = ler(texto)
    por_titulo: dict[str, str] = {}
    usadas: dict[str, str] = {}
    horas_de: dict[str, float] = {}
    titulo_de: dict[str, str] = {}
    out = []
    for n, linhas in etapas:
        topicos = []
        for linha in linhas:
            titulo, url = md.links(linha["aulas em vídeo"])[0]
            tid = topico_id(titulo)
            if tid in titulo_de:
                raise ValueError(f"id de tópico repetido: {tid}")
            requer, resto = [], []
            cel = linha.get("pré-requisitos", "")
            if not md.vazio(cel):
                for t, _ in md.links(cel) or [(md.texto(cel), "")]:
                    alvo = por_titulo.get(" ".join(md.palavras(t)))
                    if alvo:
                        requer.append(alvo)
                    else:
                        resto.append(t)
            chave = chave_youtube(url)
            medida = duracoes.get(chave, {}) if chave else {}
            segundos = medida.get("segundos")
            notas = []
            if chave in usadas:
                anterior = usadas[chave]
                horas = horas_de[anterior]
                notas.append(f"Horas estimadas: a fonte aponta a mesma playlist de {titulo_de[anterior]}.")
            elif segundos:
                horas = round(segundos / 3600, 1)
                if medida.get("estimado"):
                    notas.append(
                        "Horas estimadas: parte dos vídeos da playlist não informa duração e conta pela média dos outros."
                    )
            else:
                horas = HORAS_ESTIMADAS
                notas.append("Horas estimadas: a duração das aulas não estava disponível.")
            if chave and chave not in usadas:
                usadas[chave] = tid
            if resto:
                notas.insert(0, f"Pede também: {', '.join(resto)}.")
            livros = md.links(linha.get("leitura recomendada", ""))
            topicos.append(
                {
                    "id": tid,
                    "titulo": titulo,
                    "horas": horas,
                    # Tupla porque o gravador omite lista vazia, e sem `requer` o carregador encadeia com o tópico anterior.
                    "requer": tuple(requer),
                    "resumo": " ".join(notas),
                    "links": [{"titulo": "Aulas em vídeo", "url": url}],
                    "apoio": [{"titulo": t, "url": url_absoluta(u)} for t, u in livros],
                }
            )
            por_titulo[" ".join(md.palavras(titulo))] = tid
            horas_de[tid] = horas
            titulo_de[tid] = titulo
        fase = {
            "id": n,
            "nome": f"{n}ª etapa",
            "curto": f"{n}ª etapa",
            "descricao": f"Disciplinas obrigatórias da {n}ª etapa, com aulas em vídeo e leitura recomendada.",
            "como_seguir": "As disciplinas da etapa podem correr juntas; cada uma só espera "
            "os pré-requisitos que a grade indica.",
            "roteiro": [t["id"] for t in topicos],
            "trilhas": [{"id": f"etapa-{n}", "nome": "Disciplinas", "topicos": topicos}],
        }
        out.append(fase)
    out[0]["opcionais"] = antes
    return out


def duracao_youtube(chave: str) -> dict:
    r = subprocess.run(
        [str(Path.home() / ".local/bin/yt-dlp"), "--flat-playlist", "-J", url_da_chave(chave)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if r.returncode != 0:
        return {"segundos": None, "info": r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "erro"}
    d = json.loads(r.stdout)
    if "entries" not in d:
        return {"segundos": float(d["duration"]) if d.get("duration") else None, "info": d.get("title", "")}
    ds = [e.get("duration") for e in d["entries"] or []]
    conhecidos = [x for x in ds if x is not None]
    if not conhecidos:
        return {"segundos": None, "info": d.get("title", "")}
    if len(conhecidos) == len(ds):
        return {"segundos": float(sum(ds)), "info": d.get("title", "")}
    # Vídeos privados ou removidos vêm sem duração: conta cada um pela média dos que têm.
    return {
        "segundos": round(sum(conhecidos) * len(ds) / len(conhecidos)),
        "estimado": True,
        "info": f"{d.get('title', '')}; {len(ds) - len(conhecidos)} de {len(ds)} vídeos sem duração",
    }


def atualizar_cache(texto: str, arquivo: Path, rede: bool) -> dict[str, dict]:
    cache = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
    for url in urls_de_video(texto):
        chave = chave_youtube(url)
        if not chave or not rede or cache.get(chave, {}).get("segundos") is not None:
            continue
        try:
            cache[chave] = duracao_youtube(chave)
        except subprocess.TimeoutExpired:
            cache[chave] = {"segundos": None, "info": "tempo esgotado"}
        print(f"{chave}: {cache[chave]}")
        gravar_cache(cache, arquivo)
        time.sleep(2)
    gravar_cache(cache, arquivo)
    return cache


def gravar_cache(cache: dict[str, dict], arquivo: Path) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("fonte", type=Path)
    ap.add_argument("--cache-horas", type=Path, default=CACHE)
    ap.add_argument("--sem-rede", action="store_true")
    ap.add_argument("--destino", type=Path)
    a = ap.parse_args(argv)
    texto = (a.fonte / "README.md").read_text(encoding="utf-8")
    duracoes = atualizar_cache(texto, a.cache_horas, not a.sem_rede)
    rota = {**ROTA, "fonte": {"url": FONTE_URL, "commit": commit_da_fonte(a.fonte)}}
    print(gravar(rota, fases(texto, duracoes), a.destino, copyright=COPYRIGHT))


if __name__ == "__main__":
    main()
