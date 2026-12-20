from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import floor

from . import regras
from .datas import dia_local
from .escala import Escala
from .eventos import Evento, Registro
from .metas import Compra, Planejador
from .revisao import Baralho
from .trilha import (
    Curriculo,
    chefao_acordado,
    horas_restantes,
    ler_chave_fase,
    progresso_fase,
    progresso_geral,
    proximo_topico,
    proximos_topicos,
    rota_de,
    vida_chefao,
)


def data_local(ts: datetime) -> date:
    return ts.astimezone().date()


@dataclass(frozen=True)
class Ganho:
    data: date
    origem: str
    descricao: str
    xp: int = 0
    moedas: int = 0


@dataclass
class Previsao:
    horas_restantes: float
    horas_semana: float
    semanas: float | None
    data: date | None


@dataclass
class Exercicio:
    id: str
    fonte: str
    titulo: str
    data: date
    topico: str = ""
    dificuldade: str = ""
    evidencia: str = ""


@dataclass
class Estado:
    registro: Registro
    curriculo: Curriculo
    escala: Escala
    hoje: date
    agora: datetime
    inicio: date
    metas_tipo: dict[str, int] | None = None

    def __post_init__(self):
        self.concluidos: dict[str, date] = {}
        self.exercicios: dict[str, Exercicio] = {}
        self.minutos: dict[date, int] = defaultdict(int)
        self.focos: dict[str, tuple[date, int, str]] = {}
        self.minutos_topico: dict[str, int] = defaultdict(int)
        self.minutos_fase: dict[str, int] = defaultdict(int)
        self.minutos_rota: dict[str, int] = defaultdict(int)
        self.baralho = Baralho()
        self.revisoes_por_dia: dict[date, int] = defaultdict(int)
        self.revisoes_zeradas: set[date] = set()
        self.commits: dict[str, dict] = {}
        self.requisitos: dict[int, set[str]] = defaultdict(set)
        self.requisitos_data: dict[str, date] = {}
        self.compras: list[Compra] = []
        self.cosmeticos: list[str] = []
        self.anotacao_bonus: set[str] = set()
        self.repos: dict[int, str] = {}
        self.certificados: list[dict] = []
        self.inscricoes: dict[str, dict] = {}
        self.conquistas: dict[str, date] = {}
        self.atual: str | None = None
        self.posicoes: dict[str, dict] = {}
        self.gasto = 0
        self._ganhos_eventos: list[Ganho] = []
        self._ganhos_cache: list[Ganho] | None = None
        self._reproduzir()
        self.planejador = Planejador(self.escala, self.minutos, self.compras, self.hoje, self.inicio, self.metas_tipo)

    def _reproduzir(self) -> None:
        topicos_premiados: set[str] = set()
        for ev in self.registro.todos():
            getattr(self, f"_ev_{ev.tipo}", self._ev_ignorar)(ev, topicos_premiados)

    def _ev_ignorar(self, ev: Evento, _):
        pass

    def _ev_topico_concluido(self, ev, premiados):
        tid = ev.dados["topico"]
        if tid in self.concluidos:
            return
        self.concluidos[tid] = data_local(ev.ts)
        if tid not in premiados:
            premiados.add(tid)
            t = self.curriculo.topico(tid)
            nome = t.titulo if t else tid
            self._ganhos_eventos.append(
                Ganho(data_local(ev.ts), "topico", nome, regras.XP["topico"], regras.MOEDAS["topico"])
            )

    def _ev_topico_reaberto(self, ev, _):
        self.concluidos.pop(ev.dados["topico"], None)

    def _ev_posicao(self, ev, _):
        d = ev.dados
        p = self.posicoes.setdefault(d["topico"], {"videos": {}})
        if d.get("video"):
            p["videos"][d["video"]] = float(d.get("segundos", 0))
            p["video"] = d["video"]
        if "texto" in d:
            p["texto"] = d["texto"]
        p["quando"] = ev.ts

    def _ev_atual(self, ev, _):
        self.atual = ev.dados.get("topico")

    def _ev_anotacao_bonus(self, ev, _):
        tid = ev.dados["topico"]
        if tid not in self.anotacao_bonus:
            self.anotacao_bonus.add(tid)
            self._ganhos_eventos.append(Ganho(data_local(ev.ts), "anotacao", tid, regras.XP["anotacao"]))

    def _ev_exercicio(self, ev, _):
        d = ev.dados
        if d["id"] in self.exercicios:
            return
        self.exercicios[d["id"]] = Exercicio(
            d["id"],
            d.get("fonte", "manual"),
            d.get("titulo", d["id"]),
            data_local(ev.ts),
            d.get("topico", ""),
            d.get("dificuldade", ""),
            d.get("evidencia", ""),
        )

    def _ev_exercicio_desfeito(self, ev, _):
        self.exercicios.pop(ev.dados["id"], None)

    def _ev_foco(self, ev, _):
        d = ev.dados
        inicio = datetime.fromisoformat(d["inicio"]) if "inicio" in d else ev.ts
        minutos = int(d.get("segundos", 0)) // 60
        dia = data_local(inicio)
        tid = d.get("topico") or ""
        self.focos[ev.id] = (dia, minutos, tid)
        self._somar_foco(dia, minutos, tid)

    def _ev_foco_removido(self, ev, _):
        f = self.focos.pop(ev.dados.get("id", ""), None)
        if f:
            self._somar_foco(f[0], -f[1], f[2])

    def _somar_foco(self, dia, minutos, tid):
        self.minutos[dia] += minutos
        if tid:
            self.minutos_topico[tid] += minutos
            self.minutos_rota[rota_de(tid)] += minutos
            t = self.curriculo.topico(tid)
            if t:
                self.minutos_fase[self.curriculo.chave_fase(t.fase)] += minutos

    def _ev_cartao_criado(self, ev, _):
        d = ev.dados
        self.baralho.criar(d["id"], d["frente"], d["verso"], d.get("topico", ""), ev.ts)

    def _ev_cartao_editado(self, ev, _):
        self.baralho.editar(ev.dados["id"], ev.dados["frente"], ev.dados["verso"])

    def _ev_cartao_removido(self, ev, _):
        self.baralho.remover(ev.dados["id"])

    def _ev_revisao(self, ev, _):
        if self.baralho.revisar(ev.dados["cartao"], ev.dados["nota"], ev.ts):
            dia = data_local(ev.ts)
            self.revisoes_por_dia[dia] += 1
            if dia not in self.revisoes_zeradas and not self.baralho.pendentes(ev.ts):
                self.revisoes_zeradas.add(dia)

    def _ev_commit(self, ev, _):
        d = ev.dados
        chave = f"{d['repo']}@{d['sha']}"
        if chave not in self.commits:
            self.commits[chave] = {**d, "dia": dia_local(d["data"]) if d.get("data") else data_local(ev.ts)}

    def _fase_ativa(self, chave) -> int | None:
        if not isinstance(chave, str) or "/" not in chave:
            return None
        rota, fid = ler_chave_fase(chave)
        return fid if rota == self.curriculo.rota else None

    def _ev_requisito(self, ev, _):
        f, r = self._fase_ativa(ev.dados["fase"]), ev.dados["requisito"]
        if f is None:
            return
        if ev.dados.get("feito", True):
            if r not in self.requisitos[f]:
                self.requisitos_data[r] = data_local(ev.ts)
            self.requisitos[f].add(r)
        else:
            self.requisitos[f].discard(r)
            self.requisitos_data.pop(r, None)

    def _ev_compra(self, ev, _):
        d = ev.dados
        self.compras.append(
            Compra(
                d["item"],
                date.fromisoformat(d["data"]),
                int(d["preco"]),
                date.fromisoformat(d["para"]) if d.get("para") else None,
            )
        )
        self.gasto += int(d["preco"])

    def _ev_dia_livre(self, ev, _):
        d = date.fromisoformat(ev.dados["data"])
        self.compras[:] = [c for c in self.compras if not (c.gratis and c.data == d)]
        if ev.dados.get("livre", True):
            self.compras.append(Compra("dia_livre", d, 0, gratis=True))

    def _ev_cosmetico(self, ev, _):
        if ev.dados["item"] not in self.cosmeticos:
            self.cosmeticos.append(ev.dados["item"])
            self.gasto += int(ev.dados["preco"])

    def _ev_escala_ajuste(self, ev, _):
        d = date.fromisoformat(ev.dados["data"])
        tipo = ev.dados.get("tipo")
        if tipo:
            self.escala.ajustes[d] = tipo
        else:
            self.escala.ajustes.pop(d, None)

    def _ev_repo_vinculado(self, ev, _):
        f = self._fase_ativa(ev.dados["fase"])
        if f is not None:
            self.repos[f] = ev.dados["repo"]

    def _ev_certificado(self, ev, _):
        self.certificados.append({**ev.dados, "id": ev.id})

    def _ev_certificado_removido(self, ev, _):
        self.certificados = [c for c in self.certificados if c["id"] != ev.dados["id"]]

    def _ev_inscricao(self, ev, _):
        self.inscricoes[ev.dados["curso"]] = {**ev.dados, "data": data_local(ev.ts)}

    def _ev_conquista(self, ev, _):
        self.conquistas.setdefault(ev.dados["id"], data_local(ev.ts))

    def ganhos(self) -> list[Ganho]:
        if self._ganhos_cache is None:
            self._ganhos_cache = self._calcular_ganhos()
        return self._ganhos_cache

    def _calcular_ganhos(self) -> list[Ganho]:
        g = list(self._ganhos_eventos)
        for e in self.exercicios.values():
            if e.fonte == "exercism":
                dif = e.dificuldade if e.dificuldade in regras.XP["exercism"] else "easy"
                g.append(
                    Ganho(e.data, "exercism", e.titulo, regras.XP["exercism"][dif], regras.MOEDAS["exercism"][dif])
                )
            else:
                xp = regras.XP["exercicio_manual"]
                if e.evidencia.strip():
                    xp = round(xp * (1 + regras.BONUS_EVIDENCIA))
                g.append(Ganho(e.data, "exercicio", e.titulo, xp, regras.MOEDAS["exercicio_manual"]))
        for dia, minutos in self.minutos.items():
            blocos = floor(minutos / regras.MINUTOS_BLOCO_FOCO)
            if blocos:
                g.append(
                    Ganho(
                        dia,
                        "foco",
                        f"{minutos} min de foco",
                        blocos * regras.XP["foco_bloco"],
                        blocos * regras.MOEDAS["foco_bloco"],
                    )
                )
        for dia in self.revisoes_zeradas:
            g.append(
                Ganho(
                    dia,
                    "revisao",
                    "revisões do dia em dia",
                    regras.XP["revisoes_zeradas"],
                    regras.MOEDAS["revisoes_zeradas"],
                )
            )
        por_dia: dict[date, int] = defaultdict(int)
        for c in self.commits.values():
            por_dia[c["dia"]] += 1
        for dia, n in por_dia.items():
            xp = min(n * regras.XP["commit"], regras.XP["commit_teto_dia"])
            moedas = min(n * regras.MOEDAS["commit"], regras.MOEDAS["commit_teto_dia"])
            g.append(Ganho(dia, "commit", f"{n} commit(s)", xp, moedas))
        for fase in self.curriculo.fases:
            if fase.chefao is None:
                continue
            feitos = self.requisitos.get(fase.id, set())
            for r in fase.chefao.requisitos:
                if r.id in feitos:
                    g.append(
                        Ganho(
                            self.requisitos_data.get(r.id, self.hoje),
                            "chefao",
                            r.titulo,
                            r.peso,
                            regras.MOEDAS["requisito_chefao"],
                        )
                    )
            if fase.chefao.requisitos and vida_chefao(fase.chefao, feitos) == 0:
                quando = max(self.requisitos_data.get(r.id, self.hoje) for r in fase.chefao.requisitos)
                g.append(
                    Ganho(
                        quando,
                        "chefao",
                        f"{fase.chefao.nome} derrotado",
                        regras.XP["chefao_derrotado"],
                        regras.MOEDAS["chefao_derrotado"],
                    )
                )
        for ini in self.planejador.semanas_cumpridas():
            g.append(Ganho(ini + timedelta(days=6), "semana", "semana cumprida", 0, regras.MOEDAS["semana_cumprida"]))
        return g

    @property
    def xp(self) -> int:
        return sum(g.xp for g in self.ganhos())

    @property
    def moedas(self) -> int:
        return sum(g.moedas for g in self.ganhos()) - self.gasto

    @property
    def nivel(self) -> int:
        return regras.nivel_de_xp(self.xp)

    def faixa_nivel(self) -> tuple[int, int, int]:
        n = self.nivel
        return self.xp, regras.xp_total_para_nivel(n), regras.xp_total_para_nivel(n + 1)

    def xp_por_semana(self, semanas: int = 12) -> list[tuple[date, int]]:
        from .escala import inicio_semana

        fim = inicio_semana(self.hoje)
        inicios = [fim - timedelta(weeks=i) for i in range(semanas - 1, -1, -1)]
        tot = {i: 0 for i in inicios}
        for g in self.ganhos():
            s = inicio_semana(g.data)
            if s in tot:
                tot[s] += g.xp
        return list(tot.items())

    def concluidos_set(self) -> set[str]:
        return set(self.concluidos)

    def progresso_geral(self) -> float:
        return progresso_geral(self.curriculo, self.concluidos_set())

    def progresso_fase(self, fid: int) -> float:
        return progresso_fase(self.curriculo.fase(fid), self.concluidos_set())

    def chefao_acordado(self, fid: int) -> bool:
        return chefao_acordado(self.curriculo, fid, self.concluidos_set())

    def vida_chefao(self, fid: int) -> float:
        return vida_chefao(self.curriculo.fase(fid).chefao, self.requisitos.get(fid, set()))

    def fase_atual(self) -> int:
        for f in self.curriculo.fases:
            if self.progresso_fase(f.id) < 1 or self.vida_chefao(f.id) > 0:
                return f.id
        return self.curriculo.fases[-1].id

    def proximo(self):
        return proximo_topico(self.curriculo, self.concluidos_set(), self.atual)

    def proximos(self, n: int = 5):
        return proximos_topicos(self.curriculo, self.concluidos_set(), self.atual, n)

    def previsao(self, semanas_ritmo: int = 8) -> Previsao:
        restante = horas_restantes(self.curriculo, self.concluidos_set())
        janela_ini = self.hoje - timedelta(weeks=semanas_ritmo)
        ini = max(self.inicio, janela_ini)
        dias = max(1, (self.hoje - ini).days + 1)
        minutos = sum(m for d, m in self.minutos.items() if ini <= d <= self.hoje)
        if minutos <= 0 or dias < 7:
            planejado = self.planejador.semana(self.hoje).meta / 60
            horas_semana = planejado
        else:
            horas_semana = minutos / 60 / dias * 7
        if horas_semana <= 0:
            return Previsao(restante, 0, None, None)
        semanas = restante / horas_semana
        return Previsao(restante, horas_semana, semanas, self.hoje + timedelta(days=round(semanas * 7)))

    def metricas(self) -> dict[str, float]:
        seq = self.planejador.sequencia()
        m: dict[str, float] = {
            "topicos": len(self.concluidos),
            "exercicios": len(self.exercicios),
            "exercism": sum(1 for e in self.exercicios.values() if e.fonte == "exercism"),
            "commits": len(self.commits),
            "foco_horas": sum(self.minutos.values()) / 60,
            "sequencia": seq.melhor,
            "dias_estudados": sum(1 for v in self.minutos.values() if v > 0),
            "semanas_cumpridas": len(self.planejador.semanas_cumpridas()),
            "cartoes": len(self.baralho.cartoes),
            "revisoes": sum(self.revisoes_por_dia.values()),
            "revisoes_seguidas": _maior_sequencia(self.revisoes_zeradas),
            "certificados": len(self.certificados),
            "nivel": self.nivel,
            "dias_livres": sum(1 for c in self.compras if c.item == "dia_livre" and not c.gratis),
            "geral": self.progresso_geral(),
        }
        for f in self.curriculo.fases:
            m[f"fase:{f.id}"] = self.progresso_fase(f.id)
            for tr in f.trilhas:
                ids = [t.id for t in tr.topicos]
                m[f"trilha:{tr.id}"] = sum(1 for i in ids if i in self.concluidos) / len(ids) if ids else 0
            if f.chefao is None:
                continue
            m[f"chefao:{f.id}"] = 1.0 if f.chefao.requisitos and self.vida_chefao(f.id) == 0 else 0.0
            for r in f.chefao.requisitos:
                m[f"requisito:{r.id}"] = 1.0 if r.id in self.requisitos.get(f.id, set()) else 0.0
        return m


def _maior_sequencia(dias: set[date]) -> int:
    melhor = atual = 0
    anterior = None
    for d in sorted(dias):
        atual = atual + 1 if anterior and (d - anterior).days == 1 else 1
        melhor = max(melhor, atual)
        anterior = d
    return melhor
