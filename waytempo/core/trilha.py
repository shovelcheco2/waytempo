from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from gettext import gettext as _
from pathlib import Path

from .conquistas import Conquista, construir


@dataclass(frozen=True)
class Link:
    titulo: str
    url: str
    nota: str = ""


@dataclass(frozen=True)
class Download:
    titulo: str
    url: str
    arquivo: str
    licenca: str = ""


@dataclass(frozen=True)
class Exercicio:
    id: str
    titulo: str
    url: str = ""


@dataclass(frozen=True)
class Video:
    yt: str
    titulo: str
    idioma: str = "en"


@dataclass(frozen=True)
class Topico:
    id: str
    titulo: str
    fase: int
    trilha: str
    horas: float
    requer: tuple[str, ...]
    links: tuple[Link, ...] = ()
    apoio: tuple[Link, ...] = ()
    exercicios: tuple[Exercicio, ...] = ()
    downloads: tuple[Download, ...] = ()
    resumo: str = ""
    videos: tuple[Video, ...] = ()


@dataclass(frozen=True)
class Requisito:
    id: str
    titulo: str
    peso: int
    auto: str = ""


@dataclass(frozen=True)
class Chefao:
    nome: str
    descricao: str
    requisitos: tuple[Requisito, ...]

    @property
    def vida_total(self) -> int:
        return sum(r.peso for r in self.requisitos)


@dataclass(frozen=True)
class Curso:
    id: str
    nome: str
    url: str
    nota: str = ""


@dataclass(frozen=True)
class Acao:
    titulo: str
    tipo: str
    alvo: str = ""
    dica: str = ""


@dataclass(frozen=True)
class Trilha:
    id: str
    nome: str
    topicos: tuple[Topico, ...]
    ajuda: Link | None = None
    ambiente: Link | None = None


@dataclass(frozen=True)
class Fase:
    id: int
    nome: str
    descricao: str
    meses: str
    trilhas: tuple[Trilha, ...]
    curto: str = ""
    chefao: Chefao | None = None
    acoes: tuple[Acao, ...] = ()
    roadmap: tuple[Link, ...] = ()
    opcionais: tuple[Link, ...] = ()
    roteiro: tuple[str, ...] = ()
    como_seguir: str = ""

    def ordem(self) -> list[Topico]:
        por_id = {t.id: t for t in self.topicos}
        lista = [por_id[i] for i in self.roteiro if i in por_id]
        vistos = {t.id for t in lista}
        return lista + [t for t in self.topicos if t.id not in vistos]

    @property
    def topicos(self) -> list[Topico]:
        return [t for tr in self.trilhas for t in tr.topicos]

    @property
    def horas(self) -> float:
        return sum(t.horas for t in self.topicos)


def qualificar(rota: str, ident: str) -> str:
    return ident if not ident or "/" in ident else f"{rota}/{ident}"


def rota_de(ident: str) -> str:
    return ident.partition("/")[0] if "/" in ident else ""


def chave_fase(rota: str, fid: int) -> str:
    return f"{rota}/fase-{fid}"


def ler_chave_fase(chave: str) -> tuple[str, int]:
    rota, _, fase = chave.partition("/")
    return rota, int(fase.removeprefix("fase-"))


def _links(itens) -> tuple[Link, ...]:
    return tuple(Link(i["titulo"], i["url"], i.get("nota", "")) for i in itens or [])


def _id_local(ident: str) -> str:
    if "/" in ident:
        raise ValueError(_("id com barra: {id}").format(id=ident))
    return ident


def carregar_fase(caminho: Path, rota: str) -> Fase:
    return fase_de_dict(tomllib.loads(Path(caminho).read_text(encoding="utf-8")), rota)


def fase_de_dict(d: dict, rota: str) -> Fase:
    fid = int(d["id"])

    def q(ident: str) -> str:
        return qualificar(rota, _id_local(ident))

    trilhas = []
    for tr in d.get("trilhas", []):
        topicos = []
        anterior = None
        for t in tr.get("topicos", []):
            requer = tuple(q(r) for r in t["requer"]) if "requer" in t else ((anterior,) if anterior else ())
            topicos.append(
                Topico(
                    id=q(t["id"]),
                    titulo=t["titulo"],
                    fase=fid,
                    trilha=tr["id"],
                    horas=float(t.get("horas", 1)),
                    requer=requer,
                    links=_links(t.get("links")),
                    apoio=_links(t.get("apoio")),
                    exercicios=tuple(
                        Exercicio(e["id"], e["titulo"], e.get("url", "")) for e in t.get("exercicios", [])
                    ),
                    downloads=tuple(
                        Download(x["titulo"], x["url"], x["arquivo"], x.get("licenca", ""))
                        for x in t.get("downloads", [])
                    ),
                    resumo=t.get("resumo", ""),
                    videos=tuple(Video(v["yt"], v["titulo"], v.get("idioma", "en")) for v in t.get("videos", [])),
                )
            )
            anterior = q(t["id"])
        aj = tr.get("ajuda")
        am = tr.get("ambiente")
        trilhas.append(
            Trilha(
                tr["id"],
                tr["nome"],
                tuple(topicos),
                Link(aj["titulo"], aj["url"]) if aj else None,
                Link(am["titulo"], am["url"], am.get("nota", "")) if am else None,
            )
        )
    c = d.get("chefao")
    chefao = (
        Chefao(
            c["nome"],
            c.get("descricao", ""),
            tuple(
                Requisito(q(r["id"]), r["titulo"], int(r.get("peso", 1)), r.get("auto", "")) for r in c["requisitos"]
            ),
        )
        if c
        else None
    )
    return Fase(
        id=fid,
        nome=d["nome"],
        curto=d.get("curto", d["nome"]),
        descricao=d.get("descricao", ""),
        meses=d.get("meses", ""),
        trilhas=tuple(trilhas),
        chefao=chefao,
        acoes=tuple(Acao(a["titulo"], a["tipo"], a.get("alvo", ""), a.get("dica", "")) for a in d.get("acoes", [])),
        roadmap=_links(d.get("roadmap")),
        opcionais=_links(d.get("opcionais")),
        roteiro=tuple(q(i) for i in d.get("roteiro", [])),
        como_seguir=d.get("como_seguir", ""),
    )


@dataclass(frozen=True)
class Origem:
    versao: str = ""
    idioma: str = ""
    licenca: str = ""
    atribuicao: str = ""
    fonte_url: str = ""
    fonte_commit: str = ""
    gerada_por: str = ""


@dataclass
class Curriculo:
    rota: str
    fases: list[Fase] = field(default_factory=list)
    nome: str = ""
    pasta: str = ""
    descricao: str = ""
    banco_desde_fase: int | None = None
    repositorios: dict[int, str] = field(default_factory=dict)
    cursos: tuple[Curso, ...] = ()
    conquistas: list[Conquista] = field(default_factory=list)
    origem: Origem = Origem()

    @classmethod
    def carregar(cls, pasta: Path) -> Curriculo:
        pasta = Path(pasta)
        d = tomllib.loads((pasta / "rota.toml").read_text(encoding="utf-8"))
        rota = _id_local(d["id"])
        fases = sorted((carregar_fase(p, rota) for p in pasta.glob("fase-*.toml")), key=lambda f: f.id)
        banco = d.get("banco_desde_fase")
        cur = cls(
            rota,
            fases,
            nome=d.get("nome", rota),
            pasta=d.get("pasta", rota),
            descricao=d.get("descricao", ""),
            banco_desde_fase=int(banco) if banco is not None else None,
            repositorios={int(k): v for k, v in d.get("repositorios", {}).items()},
            cursos=tuple(Curso(c["id"], c["nome"], c["url"], c.get("nota", "")) for c in d.get("cursos", [])),
            conquistas=construir(d.get("conquista", []), lambda i: qualificar(rota, _id_local(i))),
            origem=Origem(
                versao=str(d.get("versao", "")),
                idioma=d.get("idioma", ""),
                licenca=d.get("licenca", ""),
                atribuicao=d.get("atribuicao", ""),
                fonte_url=d.get("fonte", {}).get("url", ""),
                fonte_commit=d.get("fonte", {}).get("commit", ""),
                gerada_por=d.get("gerada_por", ""),
            ),
        )
        cur.validar()
        return cur

    def validar(self) -> None:
        if not self.fases:
            raise ValueError(_("rota sem fases"))
        fids = {f.id for f in self.fases}
        if self.banco_desde_fase is not None and self.banco_desde_fase not in fids:
            raise ValueError(_("banco_desde_fase cita fase inexistente: {fase}").format(fase=self.banco_desde_fase))
        for fid in self.repositorios:
            if fid not in fids:
                raise ValueError(_("repositório para fase inexistente: {fase}").format(fase=fid))
        if len({c.id for c in self.cursos}) != len(self.cursos):
            raise ValueError(_("curso com id duplicado"))
        if len({c.id for c in self.conquistas}) != len(self.conquistas):
            raise ValueError(_("conquista da rota com id duplicado"))
        ids: set[str] = set()
        for t in self.topicos():
            if t.id in ids:
                raise ValueError(_("tópico duplicado: {id}").format(id=t.id))
            ids.add(t.id)
        for t in self.topicos():
            for r in t.requer:
                if r not in ids:
                    raise ValueError(_("{id} requer tópico inexistente: {r}").format(id=t.id, r=r))
        ex: set[str] = set()
        for t in self.topicos():
            for e in t.exercicios:
                if e.id in ex:
                    raise ValueError(_("exercício duplicado: {id}").format(id=e.id))
                ex.add(e.id)
        posicao: dict[str, int] = {}
        for f in self.fases:
            ids_fase = {t.id for t in f.topicos}
            if len(set(f.roteiro)) != len(f.roteiro):
                raise ValueError(_("roteiro da fase {fase} repete tópico").format(fase=f.id))
            for i in f.roteiro:
                if i not in ids_fase:
                    raise ValueError(_("roteiro da fase {fase} cita tópico de fora: {id}").format(fase=f.id, id=i))
            for t in f.ordem():
                posicao[t.id] = len(posicao)
        for t in self.topicos():
            for r in t.requer:
                if posicao[r] > posicao[t.id]:
                    raise ValueError(_("no roteiro, {id} vem antes de {r}, que é pré-requisito").format(id=t.id, r=r))

    def topicos(self) -> list[Topico]:
        return [t for f in self.fases for t in f.topicos]

    def topico(self, tid: str) -> Topico | None:
        return next((t for t in self.topicos() if t.id == tid), None)

    def fase(self, fid: int) -> Fase:
        return next(f for f in self.fases if f.id == fid)

    def chave_fase(self, fid: int) -> str:
        return chave_fase(self.rota, fid)

    def exercicio(self, eid: str) -> tuple[Topico, Exercicio] | None:
        for t in self.topicos():
            for e in t.exercicios:
                if e.id == eid:
                    return t, e
        return None


def topico_disponivel(t: Topico, concluidos: set[str]) -> bool:
    return all(r in concluidos for r in t.requer)


def progresso_fase(fase: Fase, concluidos: set[str]) -> float:
    total = fase.horas
    if total <= 0:
        return 0.0
    return sum(t.horas for t in fase.topicos if t.id in concluidos) / total


def progresso_geral(cur: Curriculo, concluidos: set[str]) -> float:
    total = sum(f.horas for f in cur.fases)
    if total <= 0:
        return 0.0
    return sum(t.horas for t in cur.topicos() if t.id in concluidos) / total


def horas_restantes(cur: Curriculo, concluidos: set[str]) -> float:
    return sum(t.horas for t in cur.topicos() if t.id not in concluidos)


def chefao_acordado(cur: Curriculo, fase_id: int, concluidos: set[str], limiar: float = 0.8) -> bool:
    anteriores = [f for f in cur.fases if f.id < fase_id]
    if not anteriores:
        return True
    return progresso_fase(anteriores[-1], concluidos) >= limiar


def vida_chefao(chefao: Chefao | None, feitos: set[str]) -> float:
    if chefao is None:
        return 0.0
    total = chefao.vida_total
    if total <= 0:
        return 0.0
    dano = sum(r.peso for r in chefao.requisitos if r.id in feitos)
    return max(0.0, 1 - dano / total)


def proximos_topicos(cur: Curriculo, concluidos: set[str], atual: str | None = None, n: int = 5) -> list[Topico]:
    out: list[Topico] = []
    if atual:
        t = cur.topico(atual)
        if t and t.id not in concluidos:
            out.append(t)
    for f in cur.fases:
        for t in f.ordem():
            if len(out) >= n:
                return out
            if t.id not in concluidos and t not in out:
                out.append(t)
    return out


def proximo_topico(cur: Curriculo, concluidos: set[str], atual: str | None = None) -> Topico | None:
    if atual:
        t = cur.topico(atual)
        if t and t.id not in concluidos:
            return t
    for f in cur.fases:
        for t in f.ordem():
            if t.id not in concluidos and topico_disponivel(t, concluidos):
                return t
    for t in cur.topicos():
        if t.id not in concluidos:
            return t
    return None
