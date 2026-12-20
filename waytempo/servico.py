from __future__ import annotations

import re
import shutil
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from gettext import gettext as _
from gettext import ngettext
from pathlib import Path

from .config import ARQ_ESCALA, DIR_DADOS, DIR_RECURSOS, Config
from .core import conquistas as mod_conquistas
from .core import datas, pacote_rota
from .core.catalogo import (
    ID_USUARIO,
    ResumoRota,
    carregar_do_usuario,
    e_do_usuario,
    novo_id,
    pasta_da_rota,
    rota_padrao,
)
from .core.catalogo import listar as listar_catalogo
from .core.escala import Escala, Perfil, carregar_perfil
from .core.estado import Estado
from .core.eventos import Registro, nome_maquina
from .core.trilha import Curriculo, Topico


def nome_de_nota(texto: str) -> str:
    return re.sub(r'[\\/:*?"<>|#^\[\]]+', "-", texto).strip(" .-") or "nota"


def slug(texto: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "nota"


class Servico:
    def __init__(
        self,
        config: Config | None = None,
        hoje: Callable[[], date] | None = None,
        agora: Callable[[], datetime] | None = None,
    ):
        self.config = config or Config()
        self._hoje = hoje or date.today
        self._agora = agora or (lambda: datetime.now().astimezone())
        self._carregar_rota()
        maquina = self.config["geral"].get("maquina") or nome_maquina()
        self.registro = Registro(self.pasta_sync, maquina)
        self.erro_escala: str | None = None
        self.perfil = self._carregar_perfil()
        self.agenda: list[tuple[date, str]] = []
        self.agenda_status = _("sem agenda")
        self._ouvintes: list[Callable[[], None]] = []
        self._estado: Estado | None = None
        self.garantir_pastas()

    @property
    def rota_id(self) -> str:
        return self.config["geral"].get("rota") or rota_padrao(self.config.idioma)

    @property
    def rota_escolhida(self) -> bool:
        return bool(self.config["geral"].get("rota"))

    @property
    def pasta_rotas_usuario(self) -> Path:
        return DIR_DADOS / "rotas"

    def pasta_rota(self, rid: str) -> Path:
        return pasta_da_rota(rid, DIR_RECURSOS / "rotas", self.pasta_rotas_usuario)

    def _carregar_rota(self) -> None:
        rid = self.rota_id
        curriculo = None
        if e_do_usuario(rid):
            if ID_USUARIO.fullmatch(rid):
                pacote_rota.recuperar(self.pasta_rotas_usuario)
                curriculo = carregar_do_usuario(self.pasta_rota(rid))
        elif (DIR_RECURSOS / "rotas" / rid / "rota.toml").is_file():
            curriculo = Curriculo.carregar(DIR_RECURSOS / "rotas" / rid)
        self.curriculo = curriculo or Curriculo.carregar(DIR_RECURSOS / "rotas" / rota_padrao(self.config.idioma))
        self.conquistas = mod_conquistas.juntar(
            mod_conquistas.carregar(DIR_RECURSOS / "conquistas.toml", traduzir=True), self.curriculo.conquistas
        )

    def catalogo(self, idioma: str | None = None) -> list[ResumoRota]:
        return listar_catalogo(DIR_RECURSOS / "rotas", idioma or self.config.idioma, self.pasta_rotas_usuario)

    def trocar_rota(self, rid: str) -> None:
        if not (self.pasta_rota(rid) / "rota.toml").is_file():
            raise ValueError(_("Rota desconhecida: {id}").format(id=rid))
        self.config.definir("geral", "rota", rid)
        self._carregar_rota()
        self.mudou()

    def gravar_rota_usuario(self, rota: dict, fases: list[dict]) -> str:
        existentes = {r.id for r in self.catalogo()} | {p.name for p in self.pasta_rotas_usuario.glob("*")}
        rid = novo_id(rota.get("nome", ""), existentes)
        pacote_rota.escrever(self.pasta_rota(rid), {**rota, "id": rid}, fases)
        return rid

    def remover_rota(self, rid: str) -> None:
        if not e_do_usuario(rid):
            raise ValueError(_("Só rotas importadas podem ser removidas."))
        if rid == self.curriculo.rota:
            raise ValueError(_("Esta é a rota atual. Troque de rota antes de removê-la."))
        shutil.rmtree(self.pasta_rota(rid))

    def tem_versao_anterior(self, rid: str) -> bool:
        return e_do_usuario(rid) and pacote_rota.tem_anterior(self.pasta_rota(rid))

    def nova_versao_rota(self, rid: str, rota: dict, fases: list[dict]) -> None:
        if not e_do_usuario(rid):
            raise ValueError(_("Só rotas importadas podem ser preparadas."))
        pacote_rota.nova_versao(self.pasta_rota(rid), {**rota, "id": rid}, fases, manter=frozenset({"requer"}))
        self._recarregar_se_atual(rid)

    def desfazer_versao_rota(self, rid: str) -> None:
        pacote_rota.desfazer(self.pasta_rota(rid))
        self._recarregar_se_atual(rid)

    def _recarregar_se_atual(self, rid: str) -> None:
        if rid == self.curriculo.rota:
            self._carregar_rota()
            self.mudou()

    def recarregar_escala(self) -> None:
        self.erro_escala = None
        self.perfil = self._carregar_perfil()
        self.mudou()

    def _carregar_perfil(self) -> Perfil:
        if ARQ_ESCALA.exists():
            try:
                return carregar_perfil(ARQ_ESCALA)
            except ValueError as e:
                self.erro_escala = str(e)
        return carregar_perfil(DIR_RECURSOS / "escala-padrao.toml", traduzir=True)

    @property
    def pasta_estudos(self) -> Path:
        return self.config.pasta("estudos")

    @property
    def pasta_sync(self) -> Path:
        return self.pasta_estudos / "sync"

    def garantir_pastas(self) -> None:
        for p in ("estudos", "anotacoes", "materiais", "certificados", "backups", "projetos"):
            self.config.pasta(p).mkdir(parents=True, exist_ok=True)
        DIR_DADOS.mkdir(parents=True, exist_ok=True)

    def ouvir(self, f: Callable[[], None]) -> None:
        self._ouvintes.append(f)

    def mudou(self) -> None:
        self._estado = None
        for f in list(self._ouvintes):
            f()

    def hoje(self) -> date:
        return self._hoje()

    def escala(self) -> Escala:
        e = Escala(
            self.perfil,
            feriados_facultativos=self.config["escala"]["facultativos"],
            usar_feriados=self.config["escala"]["feriados"],
        )
        e.definir_agenda(self.agenda)
        return e

    def metas_tipo(self) -> dict[str, int]:
        ids = {t.id for t in self.perfil.tipos}
        return {k: int(v) for k, v in self.config["metas"].items() if k in ids}

    @property
    def estado(self) -> Estado:
        if self._estado is None:
            hoje = self.hoje()
            self._estado = Estado(
                self.registro,
                self.curriculo,
                self.escala(),
                hoje,
                self._agora(),
                self.config.inicio,
                self.metas_tipo(),
            )
        return self._estado

    def evento(self, tipo: str, dados: dict | None = None, ts: datetime | None = None) -> None:
        self.registro.adicionar(tipo, dados or {}, ts)
        self.mudou()

    def concluir_topico(self, tid: str, feito: bool = True) -> None:
        self.evento("topico_concluido" if feito else "topico_reaberto", {"topico": tid})

    def definir_atual(self, tid: str) -> None:
        self.evento("atual", {"topico": tid})

    def registrar_exercicio(self, eid: str, titulo: str, topico: str = "", evidencia: str = "") -> None:
        self.evento(
            "exercicio", {"id": eid, "fonte": "manual", "titulo": titulo, "topico": topico, "evidencia": evidencia}
        )

    def desfazer_exercicio(self, eid: str) -> None:
        self.evento("exercicio_desfeito", {"id": eid})

    def registrar_foco(self, inicio: datetime, segundos: int, topico: str = "", tipo: str = "foco") -> None:
        self.evento(
            "foco",
            {
                "inicio": inicio.astimezone(UTC).isoformat(),
                "segundos": int(segundos),
                "topico": topico,
                "tipo": tipo,
            },
        )

    def remover_foco(self, ev_id: str) -> None:
        self.evento("foco_removido", {"id": ev_id})

    def focos_do_dia(self, dia: date) -> list:
        removidos = {e.dados.get("id") for e in self.registro.todos("foco_removido")}
        return [
            e
            for e in self.registro.todos("foco")
            if e.id not in removidos and datetime.fromisoformat(e.dados["inicio"]).astimezone().date() == dia
        ]

    def salvar_posicao(self, tid: str, video: str = "", segundos: float = 0, texto: str | None = None) -> None:
        d: dict = {"topico": tid}
        if video:
            d["video"] = video
            d["segundos"] = round(float(segundos), 1)
        if texto is not None:
            d["texto"] = texto.strip()
        self.evento("posicao", d)

    def garantir_nota(self, t: Topico) -> Path:
        p = self.caminho_anotacao(t)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(self.modelo_anotacao(t), encoding="utf-8")
        return p

    def anexar_resumo(self, t: Topico, texto: str) -> None:
        texto = texto.strip()
        if not texto:
            return
        p = self.garantir_nota(t)
        atual = p.read_text(encoding="utf-8").rstrip()
        titulo = _("Resumo de {data}").format(data=datas.br(self.hoje()))
        self.salvar_anotacao(t, f"{atual}\n\n## {titulo}\n\n{texto}\n")

    def criar_cartao(self, frente: str, verso: str, topico: str = "") -> str:
        cid = uuid.uuid4().hex[:12]
        self.evento("cartao_criado", {"id": cid, "frente": frente, "verso": verso, "topico": topico})
        return cid

    def editar_cartao(self, cid: str, frente: str, verso: str) -> None:
        self.evento("cartao_editado", {"id": cid, "frente": frente, "verso": verso})

    def remover_cartao(self, cid: str) -> None:
        self.evento("cartao_removido", {"id": cid})

    def revisar(self, cid: str, nota: str) -> None:
        self.evento("revisao", {"cartao": cid, "nota": nota})

    def marcar_requisito(self, fase: int, req: str, feito: bool = True) -> None:
        self.evento("requisito", {"fase": self.curriculo.chave_fase(fase), "requisito": req, "feito": feito})

    def comprar(self, item: str, dia: date, para: date | None = None) -> str | None:
        p = self.estado.planejador
        erro = p.pode_comprar(item, dia, para)
        if erro:
            return erro
        preco = p.preco(item, dia)
        if preco > self.estado.moedas:
            return self._faltam_moedas(preco)
        dados = {"item": item, "data": dia.isoformat(), "preco": preco}
        if para:
            dados["para"] = para.isoformat()
        self.evento("compra", dados)
        return None

    def _faltam_moedas(self, preco: int) -> str:
        n = preco - self.estado.moedas
        return ngettext("Falta {n} moeda.", "Faltam {n} moedas.", n).format(n=n)

    def comprar_cosmetico(self, item: str, preco: int) -> str | None:
        if item in self.estado.cosmeticos:
            return _("Você já tem esse item.")
        if preco > self.estado.moedas:
            return self._faltam_moedas(preco)
        self.evento("cosmetico", {"item": item, "preco": preco})
        return None

    def liberar_dia(self, dia: date, livre: bool = True) -> str | None:
        if dia < self.hoje():
            return _("Só dá para mudar hoje ou dias futuros.")
        dm = self.estado.planejador.dia(dia)
        if livre and (dm.meta <= 0 or "dia_livre" in dm.itens):
            return _("Esse dia já não tem meta.")
        self.evento("dia_livre", {"data": dia.isoformat(), "livre": livre})
        return None

    def ajustar_dia(self, dia: date, tipo: str | None) -> None:
        self.evento("escala_ajuste", {"data": dia.isoformat(), "tipo": tipo})

    def ajustar_dias(self, dias, tipo: str | None) -> int:
        ajustes = self.estado.escala.ajustes
        novos = [d for d in sorted(set(dias)) if ajustes.get(d) != tipo]
        for d in novos:
            self.registro.adicionar("escala_ajuste", {"data": d.isoformat(), "tipo": tipo})
        if novos:
            self.mudou()
        return len(novos)

    def vincular_repo(self, fase: int, repo: str, pasta: str = "") -> None:
        if pasta:
            self.config["projetos"][self.curriculo.chave_fase(fase)] = pasta
            self.config.salvar()
        self.evento("repo_vinculado", {"fase": self.curriculo.chave_fase(fase), "repo": repo})

    def pasta_projeto(self, fase: int | None = None) -> Path | None:
        fase = self.estado.fase_atual() if fase is None else fase
        p = self.config["projetos"].get(self.curriculo.chave_fase(fase))
        if p and Path(p).expanduser().is_dir():
            return Path(p).expanduser()
        return None

    def caminho_anotacao(self, t: Topico) -> Path:
        fase = self.curriculo.fase(t.fase)
        pasta = self.config.pasta("anotacoes") / self.curriculo.pasta / f"Fase {fase.id} - {fase.nome}"
        novo = pasta / f"{nome_de_nota(t.titulo)}.md"
        antigo = pasta / f"{slug(t.titulo)}.md"
        if antigo.exists() and not novo.exists():
            texto = antigo.read_text(encoding="utf-8")
            linhas = texto.splitlines(keepends=True)
            if linhas and linhas[0].strip() == f"# {t.titulo}":
                linhas = linhas[1:]
                while linhas and not linhas[0].strip():
                    linhas = linhas[1:]
            novo.write_text("".join(linhas), encoding="utf-8")
            antigo.unlink()
        return novo

    def ler_anotacao(self, t: Topico) -> str:
        p = self.caminho_anotacao(t)
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def salvar_anotacao(self, t: Topico, texto: str) -> None:
        p = self.caminho_anotacao(t)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not texto.strip() and not p.exists():
            return
        p.write_text(texto, encoding="utf-8")
        self.checar_nota(t, texto)

    def checar_nota(self, t: Topico, texto: str | None = None) -> bool:
        if t.id in self.estado.anotacao_bonus:
            return False
        if texto is None:
            texto = self.ler_anotacao(t)
        # Os títulos do modelo nos dois idiomas: a nota pode ter sido criada antes de trocar o idioma.
        modelo = {l.strip() for l in self.modelo_anotacao(t).splitlines()} | {
            f"# {t.titulo}",
            "## O que aprendi",
            "## Dúvidas",
        }
        linhas = [l for l in texto.splitlines() if l.strip() and l.strip() not in modelo]
        if len(linhas) >= 5:
            self.evento("anotacao_bonus", {"topico": t.id})
            return True
        return False

    def modelo_anotacao(self, t: Topico) -> str:
        links = "\n".join(f"- [{l.titulo}]({l.url})" for l in t.links)
        return f"{links}\n\n## {_('O que aprendi')}\n\n\n## {_('Dúvidas')}\n\n"

    def metricas_conquistas(self) -> tuple[dict[str, float], set[str]]:
        m = self.estado.metricas()
        return mod_conquistas.avaliar(self.conquistas, m), mod_conquistas.desbloqueadas(self.conquistas, m)

    def novas_conquistas(self) -> list[mod_conquistas.Conquista]:
        _, ganhas = self.metricas_conquistas()
        novas = [c for c in self.conquistas if c.id in ganhas and c.id not in self.estado.conquistas]
        for c in novas:
            self.registro.adicionar("conquista", {"id": c.id})
        if novas:
            self._estado = None
        return novas

    def material(self, t: Topico, arquivo: str) -> Path:
        return self.config.pasta("materiais") / self.curriculo.pasta / f"Fase {t.fase}" / arquivo

    def agenda_janela(self) -> tuple[date, date]:
        h = self.hoje()
        return h - timedelta(days=400), h + timedelta(days=120)

    def aplicar(self, r) -> list[str]:
        novidades = []
        if r.agenda is not None:
            self.agenda = r.agenda
            self.agenda_status = r.agenda_status
        e = self.estado
        n_commits = 0
        for c in r.commits:
            if f"{c['repo']}@{c['sha']}" not in e.commits:
                self.registro.adicionar("commit", {k: c[k] for k in ("repo", "sha", "data", "mensagem")})
                n_commits += 1
        if n_commits:
            novidades.append(ngettext("{n} commit novo", "{n} commits novos", n_commits).format(n=n_commits))
        n_ex = 0
        for x in r.exercicios:
            if x["id"] not in e.exercicios:
                self.registro.adicionar("exercicio", x)
                n_ex += 1
        if n_ex:
            novidades.append(ngettext("{n} exercício do Exercism", "{n} exercícios do Exercism", n_ex).format(n=n_ex))
        self._estado = None
        e = self.estado
        for f in self.curriculo.fases:
            if f.chefao is None or not e.chefao_acordado(f.id):
                continue
            repo = e.repos.get(f.id)
            feitos = e.requisitos.get(f.id, set())
            for req in f.chefao.requisitos:
                if not req.auto or req.id in feitos:
                    continue
                if self._auto_ok(req.auto, repo, e, r):
                    self.registro.adicionar(
                        "requisito",
                        {"fase": self.curriculo.chave_fase(f.id), "requisito": req.id, "feito": True, "auto": True},
                    )
                    novidades.append(_("requisito do projeto: {titulo}").format(titulo=req.titulo))
        self.mudou()
        return novidades

    @staticmethod
    def _auto_ok(regra: str, repo, e, r) -> bool:
        partes = regra.split(":")
        if partes[0] == "exercism" and len(partes) == 3:
            pref = f"exercism:{partes[1]}/"
            return sum(1 for x in e.exercicios if x.startswith(pref)) >= int(partes[2])
        if not repo:
            return False
        if partes[0] == "repo":
            return True
        if partes[0] == "readme":
            return r.readme.get(repo, False)
        if partes[0] == "ci":
            return r.ci.get(repo, False)
        if partes[0] == "commits" and len(partes) == 2:
            return sum(1 for c in e.commits.values() if c["repo"] == repo) >= int(partes[1])
        return False
