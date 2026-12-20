from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from gettext import gettext as _
from gettext import ngettext

from .trilha import Curriculo, fase_de_dict

NIVEIS = {
    "iniciante": "iniciante",
    "intermediario": "intermediário",
    "avancado": "avançado",
}
REGRA_AUTO = re.compile(r"repo|readme|ci|commits:\d{1,4}|exercism:[a-z0-9-]+:\d{1,4}")
HORAS_MAX = 500

INSTRUCOES = """Você organiza rotas de estudo. Recebe um rascunho em JSON, importado de um README, com fases, trilhas e \
tópicos (cada tópico tem id, título, horas estimadas e links). Reorganize para quem vai estudar, sem inventar conteúdo.

Regras:
- Use todos os tópicos do rascunho, cada um exatamente uma vez, citando só os ids que existem.
- Não crie tópicos nem links. Em "links" de um tópico, use só endereços que aparecem no rascunho.
- Fases vão do básico ao avançado. Cada fase tem uma ou mais trilhas; cada trilha lista ids de tópicos, na ordem de estudo.
- "requer" lista ids de tópicos que precisam vir antes. Sem ciclos; nunca exija um tópico de uma fase posterior.
- "horas" é a sua estimativa realista para o nível informado (número maior que zero).
- "roteiro" de uma fase é a ordem sugerida de todos os tópicos dela, respeitando "requer".
- "chefao" é opcional: um projeto final da fase, com requisitos verificáveis. Em requisitos, "auto" é "" (a pessoa \
marca à mão) ou uma destas regras: "repo" (repositório da fase vinculado), "readme" (repositório com README), \
"ci" (repositório com integração contínua passando), "commits:N" (N commits no repositório), \
"exercism:TRILHA:N" (N exercícios da trilha TRILHA do Exercism).
- Escreva nomes, descrições e textos no idioma da rota ({idioma}).

Responda só com um objeto JSON, sem texto fora dele, neste formato:
{{
  "resumo": "duas ou três frases sobre a rota organizada",
  "fases": [
    {{
      "nome": "...",
      "descricao": "uma frase",
      "como_seguir": "uma ou duas frases sobre como estudar a fase",
      "roteiro": ["id", "..."],
      "trilhas": [{{"nome": "...", "topicos": ["id", "..."]}}],
      "chefao": {{"nome": "...", "descricao": "...", "requisitos": [{{"titulo": "...", "peso": 1, "auto": ""}}]}}
    }}
  ],
  "topicos": {{"id": {{"horas": 3, "requer": ["id"], "links": ["https://..."]}}}}
}}"""


@dataclass
class Diferenca:
    fases_antes: list[str]
    fases_depois: list[str]
    movidos: list[tuple[str, str, str]] = field(default_factory=list)
    requisitos: list[tuple[str, list[str]]] = field(default_factory=list)
    horas: list[tuple[str, float, float]] = field(default_factory=list)
    horas_antes: float = 0
    horas_depois: float = 0
    chefoes: list[tuple[str, str, int]] = field(default_factory=list)


@dataclass
class Preparo:
    rota: dict
    fases: list[dict]
    curriculo: Curriculo
    resumo: str
    diferenca: Diferenca


def _local(cur: Curriculo, tid: str) -> str:
    return tid.removeprefix(cur.rota + "/")


def rascunho_compacto(cur: Curriculo) -> dict:
    return {
        "rota": cur.nome,
        "idioma": cur.origem.idioma,
        "fases": [
            {
                "nome": f.nome,
                "descricao": f.descricao,
                "trilhas": [
                    {
                        "nome": tr.nome,
                        "topicos": [
                            {
                                "id": _local(cur, t.id),
                                "titulo": t.titulo,
                                "horas": t.horas,
                                "links": [lk.url for lk in t.links],
                            }
                            for t in tr.topicos
                        ],
                    }
                    for tr in f.trilhas
                ],
            }
            for f in cur.fases
        ],
    }


def mensagens(cur: Curriculo, objetivo: str, nivel: str, horas_semana: float) -> list[dict]:
    pedido = (
        f"Objetivo: {objetivo.strip() or '(não informado)'}\n"
        f"Nível: {NIVEIS.get(nivel, nivel)}\n"
        f"Horas por semana: {horas_semana:g}\n\n"
        f"Rascunho:\n{json.dumps(rascunho_compacto(cur), ensure_ascii=False, separators=(',', ':'))}"
    )
    return [
        {"role": "system", "content": INSTRUCOES.format(idioma=cur.origem.idioma or "o mesmo do rascunho")},
        {"role": "user", "content": pedido},
    ]


def _texto(v, padrao: str = "") -> str:
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else padrao


def _lista_de_textos(v, onde: str) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError(_("{onde}: esperava uma lista de textos.").format(onde=onde))
    return v


def _ciclo(requer: dict[str, list[str]]) -> list[str] | None:
    estado: dict[str, int] = {}
    pilha: list[str] = []

    def visitar(t: str) -> list[str] | None:
        estado[t] = 1
        pilha.append(t)
        for r in requer.get(t, []):
            if estado.get(r) == 1:
                return pilha[pilha.index(r) :] + [r]
            if r not in estado:
                achado = visitar(r)
                if achado:
                    return achado
        pilha.pop()
        estado[t] = 2
        return None

    for t in requer:
        if t not in estado:
            achado = visitar(t)
            if achado:
                return achado
    return None


def montar(cur: Curriculo, rota_toml: dict, resposta: dict) -> Preparo:
    if not isinstance(resposta, dict) or not isinstance(resposta.get("fases"), list) or not resposta["fases"]:
        raise ValueError(_("A resposta não trouxe fases."))
    originais = {_local(cur, t.id): t for t in cur.topicos()}
    links_rascunho = {lk.url: lk for t in cur.topicos() for lk in t.links}
    extra = resposta.get("topicos") or {}
    if not isinstance(extra, dict):
        raise ValueError(_("“topicos” deveria ser um objeto com um item por id."))
    for tid in extra:
        if tid not in originais:
            raise ValueError(_("A resposta cita um tópico que não está no rascunho: {id}").format(id=tid))

    vistos: dict[str, int] = {}
    fases_resp = []
    for n, f in enumerate(resposta["fases"], 1):
        if not isinstance(f, dict) or not _texto(f.get("nome")):
            raise ValueError(_("A fase {n} da resposta está sem nome.").format(n=n))
        trilhas = f.get("trilhas")
        if not isinstance(trilhas, list) or not trilhas:
            raise ValueError(_("A fase {n} da resposta está sem trilhas.").format(n=n))
        for tr in trilhas:
            if not isinstance(tr, dict):
                raise ValueError(_("A fase {n} tem uma trilha inválida.").format(n=n))
            for tid in _lista_de_textos(tr.get("topicos"), _("trilha “{t}”").format(t=_texto(tr.get("nome")))):
                if tid not in originais:
                    raise ValueError(_("A resposta cita um tópico que não está no rascunho: {id}").format(id=tid))
                if tid in vistos:
                    raise ValueError(_("O tópico {id} aparece mais de uma vez.").format(id=tid))
                vistos[tid] = n
        if n not in vistos.values():
            raise ValueError(_("A fase {n} da resposta está sem tópicos.").format(n=n))
        fases_resp.append(f)
    faltando = [t for t in originais if t not in vistos]
    if faltando:
        raise ValueError(
            ngettext(
                "A resposta deixou de fora {n} tópico: {ids}",
                "A resposta deixou de fora {n} tópicos: {ids}",
                len(faltando),
            ).format(n=len(faltando), ids=", ".join(faltando[:5]))
        )

    requer: dict[str, list[str]] = {}
    for tid in originais:
        info = extra.get(tid) or {}
        if not isinstance(info, dict):
            raise ValueError(_("Dados inválidos para o tópico {id}.").format(id=tid))
        rs = _lista_de_textos(info.get("requer"), tid)
        for r in rs:
            if r not in originais:
                raise ValueError(_("{id} requer um tópico que não está no rascunho: {r}").format(id=tid, r=r))
            if vistos[r] > vistos[tid]:
                raise ValueError(_("{id} requer {r}, que ficou numa fase posterior.").format(id=tid, r=r))
        for url in _lista_de_textos(info.get("links"), tid):
            if url not in links_rascunho:
                raise ValueError(_("A resposta cita um link que não está no rascunho: {url}").format(url=url))
        h = info.get("horas")
        if h is not None and (isinstance(h, bool) or not isinstance(h, (int, float)) or not 0 < h <= HORAS_MAX):
            raise ValueError(_("Horas inválidas para {id}: {h}").format(id=tid, h=h))
        requer[tid] = list(dict.fromkeys(rs))
    ciclo = _ciclo(requer)
    if ciclo:
        raise ValueError(_("Os pré-requisitos formam um ciclo: {c}").format(c=" → ".join(ciclo)))

    def topico(tid: str) -> dict:
        t = originais[tid]
        info = extra.get(tid) or {}
        urls = info.get("links")
        links = [links_rascunho[u] for u in dict.fromkeys(urls)] if urls else list(t.links)
        return {
            "id": tid,
            "titulo": t.titulo,
            "horas": float(info.get("horas") or t.horas),
            "nota": _("Horas estimadas"),
            "requer": requer[tid],
            "links": [{"titulo": lk.titulo, "url": lk.url} for lk in links],
        }

    fases: list[dict] = []
    ids_trilha: set[str] = set()
    for n, f in enumerate(fases_resp, 1):
        trilhas = []
        for m, tr in enumerate(f["trilhas"], 1):
            ids = tr.get("topicos") or []
            if not ids:
                continue
            tid = f"f{n}-t{m}"
            ids_trilha.add(tid)
            nome_tr = _texto(tr.get("nome")) or _texto(f.get("nome"))
            trilhas.append({"id": tid, "nome": nome_tr, "topicos": [topico(i) for i in ids]})
        fase = {
            "id": n,
            "nome": _texto(f["nome"]),
            "descricao": _texto(f.get("descricao")),
            "como_seguir": _texto(f.get("como_seguir")),
            "roteiro": _lista_de_textos(f.get("roteiro"), _("roteiro da fase {n}").format(n=n)),
            "trilhas": trilhas,
        }
        c = f.get("chefao")
        if c:
            fase["chefao"] = _chefao(c, n)
        fases.append(fase)

    versao = str(int(rota_toml["versao"]) + 1) if str(rota_toml.get("versao", "")).isdigit() else "2"
    resumo = _texto(resposta.get("resumo"))
    rota = {**rota_toml, "versao": versao, "descricao": resumo or rota_toml.get("descricao", "")}
    depois = construir(cur.rota, rota, fases)
    return Preparo(rota, fases, depois, resumo, diferenca(cur, depois))


def _chefao(c, n: int) -> dict:
    if not isinstance(c, dict) or not _texto(c.get("nome")):
        raise ValueError(_("O projeto final da fase {n} está sem nome.").format(n=n))
    reqs = c.get("requisitos")
    if not isinstance(reqs, list) or not reqs:
        raise ValueError(_("O projeto final da fase {n} está sem requisitos.").format(n=n))
    saida = []
    for m, r in enumerate(reqs, 1):
        if not isinstance(r, dict) or not _texto(r.get("titulo")):
            raise ValueError(_("Requisito {m} do projeto final da fase {n} está sem título.").format(m=m, n=n))
        auto = _texto(r.get("auto"))
        if auto and not REGRA_AUTO.fullmatch(auto):
            raise ValueError(_("Regra automática desconhecida: {auto}").format(auto=auto))
        peso = r.get("peso", 1)
        peso = int(peso) if isinstance(peso, (int, float)) and not isinstance(peso, bool) else 1
        saida.append(
            {"id": f"chefao-{n}-{m}", "titulo": _texto(r["titulo"]), "peso": min(max(peso, 1), 5), "auto": auto}
        )
    return {"nome": _texto(c["nome"]), "descricao": _texto(c.get("descricao")), "requisitos": saida}


def construir(rid: str, rota: dict, fases: list[dict]) -> Curriculo:
    cur = Curriculo(
        rid,
        [fase_de_dict(f, rid) for f in fases],
        nome=rota.get("nome", rid),
        descricao=rota.get("descricao", ""),
    )
    cur.validar()
    return cur


def diferenca(antes: Curriculo, depois: Curriculo) -> Diferenca:
    fase_antes = {t.id: (t, f) for f in antes.fases for t in f.topicos}
    d = Diferenca(
        [f.nome for f in antes.fases],
        [f.nome for f in depois.fases],
        horas_antes=sum(t.horas for t in antes.topicos()),
        horas_depois=sum(t.horas for t in depois.topicos()),
    )
    titulos = {t.id: t.titulo for t in depois.topicos()}
    for f in depois.fases:
        for t in f.topicos:
            velho, fv = fase_antes[t.id]
            if fv.id != f.id:
                d.movidos.append((t.titulo, f"{fv.id} · {fv.nome}", f"{f.id} · {f.nome}"))
            novos = [r for r in t.requer if r not in velho.requer]
            if novos:
                d.requisitos.append((t.titulo, [titulos.get(r, r) for r in novos]))
            if velho.horas != t.horas:
                d.horas.append((t.titulo, velho.horas, t.horas))
        if f.chefao:
            d.chefoes.append((f.nome, f.chefao.nome, len(f.chefao.requisitos)))
    return d
