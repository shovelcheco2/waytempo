from __future__ import annotations

import locale
from collections import defaultdict
from datetime import date, timedelta
from gettext import gettext as _
from gettext import ngettext

from gi.repository import Gtk

from ..core import datas
from ..core.escala import inicio_semana
from ..i18n import N_
from .comum import (
    duracao,
    hbox,
    limpar,
    milhar,
    modo_jogo,
    painel,
    rolavel,
    rotulo,
    titulo_secao,
    vbox,
)
from .desenho import Barras, BarrasHorizontais, MapaCalor, Previsao


def minutos_por_semana(minutos: dict[date, int], hoje: date, semanas: int = 12) -> list[tuple[date, int]]:
    fim = inicio_semana(hoje)
    tot = {fim - timedelta(weeks=i): 0 for i in range(semanas - 1, -1, -1)}
    for d, m in minutos.items():
        s = inicio_semana(d)
        if s in tot:
            tot[s] += m
    return list(tot.items())


class PaginaEstatisticas(Gtk.Box):
    titulo = N_("Estatísticas")
    icone = "power-profile-performance-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.corpo = vbox(16)
        self.append(rolavel(self.corpo, 1100))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        hoje = s.hoje()
        self.corpo.append(rotulo(_("Estatísticas"), "titulo-dia"))

        tiles = hbox(12, homogeneous=True)
        total_min = sum(e.minutos.values())
        seq = e.planejador.sequencia()
        jogo = modo_jogo(s)
        dias = sum(1 for v in e.minutos.values() if v)
        n_topicos = len(e.concluidos)
        cartoes = ([(_("XP total"), milhar(e.xp), _("nível {n}").format(n=e.nivel), "atencao")] if jogo else []) + [
            (
                _("Tempo de foco"),
                duracao(total_min),
                ngettext("{n} dia com estudo", "{n} dias com estudo", dias).format(n=dias),
                "",
            ),
            (
                _("Melhor sequência"),
                f"{seq.melhor}",
                ngettext("atual {n} dia", "atual {n} dias", seq.atual).format(n=seq.atual),
                "",
            ),
            (
                _("Trilha"),
                f"{round(e.progresso_geral() * 100)}%",
                ngettext("{n} tópico", "{n} tópicos", n_topicos).format(n=n_topicos),
                "sucesso",
            ),
        ]
        for titulo, valor, extra, cor in cartoes:
            t = painel(4)
            t.append(rotulo(titulo, "minusculo", "sutil"))
            t.append(rotulo(valor, "numero-grande", cor))
            t.append(rotulo(extra, "minusculo", "sutil"))
            tiles.append(t)
        self.corpo.append(tiles)

        if jogo:
            semanas = e.xp_por_semana(12)
            titulo, unidade, casas = _("XP por semana"), _("XP"), 0
        else:
            semanas = [(d, m / 60) for d, m in minutos_por_semana(e.minutos, hoje, 12)]
            titulo, unidade, casas = _("Horas por semana"), _("h"), 1
        p = painel(8)
        valores = [v for _, v in semanas]
        media = sum(valores[:-1]) / max(1, len(valores) - 1)
        p.append(titulo_secao(titulo, rotulo(_("últimas 12 semanas"), "minusculo", "sutil")))
        b = Barras(190, "destaque")
        b.formato = lambda v: f"{v:.{casas}f} {unidade}"
        b.definir(
            [
                (
                    _("{dia}/{mes}").format(dia=d.day, mes=d.month),
                    v,
                    _("semana de {data}").format(data=datas.data_curta(d)),
                )
                for d, v in semanas
            ],
            referencia=media if media > 0 else None,
            rotulo_ref=_("média {n}").format(n=f"{media:.0f}") if jogo else _("média {n} h").format(n=f"{media:.1f}"),
            destaque=len(semanas) - 1,
        )
        p.append(b)
        self.corpo.append(p)

        p = painel(8)
        hachurado = next((t for t in e.escala.perfil.tipos if t.hachura), None)
        legenda = None
        if hachurado:
            legenda = rotulo(_("hachurado = {tipo}").format(tipo=hachurado.nome.lower()), "minusculo", "atencao")
        p.append(titulo_secao(_("Minutos estudados"), legenda))
        mapa = MapaCalor()
        mapa.nome_hachura = hachurado.nome.lower() if hachurado else ""
        ini = hoje - timedelta(weeks=53)
        metas, plantao = {}, set()
        d = ini
        while d <= hoje:
            dm = e.planejador.dia(d)
            metas[d] = dm.meta or dm.meta_base or 60
            if dm.hachurado and d >= e.inicio:
                plantao.add(d)
            d += timedelta(days=1)
        mapa.definir(dict(e.minutos), metas, plantao, hoje)
        sw = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        sw.set_child(mapa)
        p.append(sw)
        p.append(rotulo(_("Cor mais forte = mais perto da meta do dia (ou além dela)."), "minusculo", "sutil"))
        self.corpo.append(p)

        dupla = hbox(12, homogeneous=True)
        p = painel(8)
        p.append(titulo_secao(_("Tempo por fase")))
        hb = BarrasHorizontais()
        dados = []
        outras = sum(m for rota, m in e.minutos_rota.items() if rota not in ("", s.curriculo.rota))
        sem_topico = sum(e.minutos.values()) - sum(e.minutos_fase.values()) - outras
        for f in s.curriculo.fases:
            m = e.minutos_fase.get(s.curriculo.chave_fase(f.id), 0)
            dados.append((f"{f.id} · {f.nome}", m, duracao(m)))
        if outras > 0:
            dados.append((_("Outras rotas"), outras, duracao(outras)))
        if sem_topico > 0:
            dados.append((_("Sem tópico"), sem_topico, duracao(sem_topico)))
        hb.definir(dados)
        p.append(hb)
        dupla.append(p)

        prev = e.previsao()
        p = painel(8)
        p.append(titulo_secao(_("Previsão de conclusão")))
        if prev.data:
            txt = _("No ritmo atual ({ritmo} h/semana), faltam {restantes} h: termina por volta de {quando}.").format(
                ritmo=locale.format_string("%.1f", prev.horas_semana),
                restantes=f"{prev.horas_restantes:.0f}",
                quando=datas.mes_ano_curto(prev.data),
            )
        else:
            txt = _("Ainda sem ritmo para calcular. Estude alguns dias e a previsão aparece.")
        p.append(rotulo(txt, "sutil", wrap=True))
        pontos = self._acumulado(e, hoje)
        g = Previsao()
        g.definir(pontos, prev.data, s.config.prazo)
        p.append(g)
        if prev.data and s.config.prazo and prev.data > s.config.prazo:
            p.append(
                rotulo(
                    _("Passa do seu prazo. Nada de culpa: ajuste metas ou corte opcionais quando fizer sentido."),
                    "minusculo",
                    "atencao",
                    wrap=True,
                )
            )
        dupla.append(p)
        self.corpo.append(dupla)

    def _acumulado(self, e, hoje: date) -> list[tuple[date, float]]:
        total = sum(t.horas for t in self.servico.curriculo.topicos()) or 1
        horas = {t.id: t.horas for t in self.servico.curriculo.topicos()}
        por_dia = defaultdict(float)
        for tid, d in e.concluidos.items():
            por_dia[d] += horas.get(tid, 0)
        ini = min([e.inicio] + list(por_dia))
        pontos, acc, d = [], 0.0, ini
        while d <= hoje:
            acc += por_dia.get(d, 0)
            if d == ini or d.weekday() == 0 or d == hoje:
                pontos.append((d, acc / total))
            d += timedelta(days=1)
        return pontos
