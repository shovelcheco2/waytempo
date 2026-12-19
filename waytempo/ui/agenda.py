from __future__ import annotations

from datetime import date, timedelta

from gi.repository import Adw, Gtk

from ..core.escala import TipoDia, inicio_semana
from .comum import (
    DIAS,
    DIAS_CURTOS,
    botao,
    confirmar,
    data_longa,
    duracao,
    hbox,
    limpar,
    mes_ano,
    painel,
    rolavel,
    rotulo,
    titulo_secao,
    vbox,
)
from .desenho import BarraProgresso
from .inicio import CLASSE_CODIGO

STATUS = {
    "cumprido": "meta feita",
    "hoje": "hoje",
    "pendente": "dá para compensar na semana",
    "compensado": "a semana compensou",
    "perdido": "ficou para trás",
    "congelado": "congelamento usado",
    "livre": "dia livre",
    "neutro": "sem meta",
    "futuro": "",
}


class PaginaAgenda(Gtk.Box):
    titulo = "Agenda"
    icone = "x-office-calendar-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.mes = self.servico.hoje().replace(day=1)
        self.corpo = vbox(16)
        self.append(rolavel(self.corpo, 1100))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        hoje = s.hoje()

        cab = hbox(8)
        cab.append(
            botao(
                "",
                "flat",
                "circular",
                icone="go-previous-symbolic",
                ao_clicar=lambda: self._mudar(-1),
                dica="Mês anterior",
            )
        )
        cab.append(rotulo(mes_ano(self.mes).capitalize(), "titulo-dia"))
        cab.append(
            botao(
                "", "flat", "circular", icone="go-next-symbolic", ao_clicar=lambda: self._mudar(1), dica="Próximo mês"
            )
        )
        cab.append(botao("Hoje", "flat", ao_clicar=self._hoje))
        esp = Gtk.Box(hexpand=True)
        cab.append(esp)
        cab.append(rotulo(f"Agenda: {s.agenda_status}", "minusculo", "sutil", valign=Gtk.Align.CENTER))
        cab.append(botao("Atualizar", "flat", icone="view-refresh-symbolic", ao_clicar=self.janela.sincronizar))
        cab.append(botao("Configurar agenda", "flat", ao_clicar=self.janela.configurar_agenda))
        self.corpo.append(cab)

        grade = Gtk.Grid(column_homogeneous=True, row_spacing=6, column_spacing=6)
        for i, n in enumerate(DIAS_CURTOS):
            grade.attach(rotulo(n, "minusculo", "sutil", xalign=0.5), i, 0, 1, 1)
        ini = inicio_semana(self.mes)
        linhas = 6 if (self.mes.replace(day=28) + timedelta(days=4)).replace(day=1) > ini + timedelta(weeks=5) else 5
        for k in range(linhas * 7):
            d = ini + timedelta(days=k)
            grade.attach(self._celula(d, hoje), k % 7, 1 + k // 7, 1, 1)
        self.corpo.append(grade)

        sem = e.planejador.semana(hoje)
        p = painel(10)
        p.append(
            titulo_secao("Semana atual", rotulo(f"{duracao(sem.feito)} de {duracao(sem.meta)}", "numero", "sutil"))
        )
        p.append(BarraProgresso(min(1, sem.feito / sem.meta) if sem.meta else 0, "sucesso", altura=10))
        p.append(
            rotulo(
                "Se a semana fechar a meta, os dias que ficaram para trás são compensados e a sequência não quebra.",
                "minusculo",
                "sutil",
                wrap=True,
            )
        )
        self.corpo.append(p)

        leg = painel(8)
        leg.append(rotulo("Códigos da agenda", "secao"))
        leg.append(
            rotulo(
                "Plantão ou DOM: plantão seu · →Nome: você cobre (ocupado) · Nome→: cobrem você (livre) · $Nome: repasse pago · "
                "C7h: começo coberto, ainda é plantão · SSA: viagem. Clique num dia para comprar folga ou corrigir a escala.",
                "minusculo",
                "sutil",
                wrap=True,
            )
        )
        self.corpo.append(leg)

    def _celula(self, d: date, hoje: date) -> Gtk.Widget:
        e = self.servico.estado
        dm = e.planejador.dia(d)
        b = Gtk.Button()
        b.add_css_class("flat")
        b.add_css_class("dia-coluna")
        b.add_css_class("painel")
        if dm.dia.tipo == TipoDia.PLANTAO:
            b.add_css_class("plantao")
        if d == hoje:
            b.add_css_class("hoje")
        c = vbox(3)
        topo = hbox(4)
        topo.append(
            rotulo(str(d.day), "numero", "minusculo", "sutil" if d.month != self.mes.month else "", hexpand=True)
        )
        if "dia_livre" in dm.itens:
            topo.append(rotulo("livre", "minusculo", "sucesso"))
        elif "meia_meta" in dm.itens:
            topo.append(rotulo("½", "minusculo", "sucesso"))
        c.append(topo)
        cod = rotulo(dm.dia.codigo, "codigo-dia", "codigo-celula")
        cod.set_halign(Gtk.Align.START)
        if dm.status == "cumprido":
            cod.add_css_class("risco")
        elif dm.dia.tipo in CLASSE_CODIGO:
            cod.add_css_class(CLASSE_CODIGO[dm.dia.tipo])
        c.append(cod)
        if d <= hoje and (dm.meta or dm.feito):
            c.append(rotulo(f"{dm.feito}/{dm.meta}" if dm.meta else f"{dm.feito} min", "numero", "minusculo", "sutil"))
        elif dm.meta:
            c.append(rotulo(f"meta {dm.meta}", "numero", "minusculo", "sutil"))
        else:
            c.append(rotulo(" ", "minusculo"))
        b.set_child(c)
        if d.month != self.mes.month:
            b.set_opacity(0.45)
        b.set_tooltip_text(f"{dm.dia.tipo.rotulo}{' · ' + dm.dia.detalhe if dm.dia.detalhe else ''}")
        b.connect("clicked", lambda *_: DialogoDia(self.janela, d).present(self.janela))
        return b

    def _mudar(self, n: int) -> None:
        m = self.mes.month - 1 + n
        self.mes = date(self.mes.year + m // 12, m % 12 + 1, 1)
        self.atualizar()

    def _hoje(self) -> None:
        self.mes = self.servico.hoje().replace(day=1)
        self.atualizar()


class DialogoDia(Adw.Dialog):
    def __init__(self, janela, d: date):
        super().__init__(title=data_longa(d), content_width=520)
        self.janela, self.d = janela, d
        self.servico = janela.servico
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        self.corpo = vbox(14, margin_top=6, margin_bottom=20, margin_start=18, margin_end=18)
        tv.set_content(self.corpo)
        self.set_child(tv)
        self.montar()

    def montar(self) -> None:
        limpar(self.corpo)
        s, d = self.servico, self.d
        e = s.estado
        p = e.planejador
        dm = p.dia(d)
        origem = {"agenda": "pela agenda", "manual": "ajuste manual", "feriado": "feriado", "escala": "escala fixa"}[
            dm.dia.origem
        ]
        info = Adw.PreferencesGroup()
        info.add(
            Adw.ActionRow(title=dm.dia.tipo.rotulo, subtitle=f"{dm.dia.codigo} · {dm.dia.detalhe or '—'} · {origem}")
        )
        r = Adw.ActionRow(title="Meta", subtitle=STATUS.get(dm.status, ""))
        r.add_suffix(rotulo(f"{dm.feito} / {dm.meta} min" if dm.meta else f"{dm.feito} min · sem meta", "numero"))
        info.add(r)
        self.corpo.append(info)

        if d >= s.hoje():
            loja = Adw.PreferencesGroup(title="Loja", description=f"Você tem {e.moedas} moedas.")
            for item, titulo, sub in (
                (
                    "dia_livre",
                    "Comprar dia livre",
                    "Zera a meta do dia. Do 4º na mesma semana em diante custa 50% a mais.",
                ),
                ("meia_meta", "Meia meta", "Corta a meta do dia pela metade."),
            ):
                row = Adw.ActionRow(title=titulo, subtitle=sub)
                erro = p.pode_comprar(item, d)
                preco = p.preco(item, d) if dm.meta_base else 0
                b = botao(f"{preco} moedas", "pill")
                b.set_valign(Gtk.Align.CENTER)
                b.set_sensitive(not erro and preco <= e.moedas)
                if erro:
                    b.set_tooltip_text(erro)
                b.connect("clicked", lambda *_, it=item, t=titulo, pr=preco: self._comprar(it, t, pr))
                row.add_suffix(b)
                loja.add(row)
            outros = [x for x in (inicio_semana(d) + timedelta(days=i) for i in range(7)) if x != d and x >= s.hoje()]
            if outros and dm.meta > 0:
                row = Adw.ComboRow(
                    title="Trocar a meta para outro dia",
                    subtitle=f"Leva a meta inteira para outro dia da semana · {p.preco('trocar_dia', d)} moedas",
                )
                row.set_model(Gtk.StringList.new([f"{DIAS[x.weekday()]} {x.day}" for x in outros]))
                b = botao("Trocar", "flat")
                b.set_valign(Gtk.Align.CENTER)
                b.connect("clicked", lambda *_: self._trocar(outros[row.get_selected()]))
                row.add_suffix(b)
                loja.add(row)
            self.corpo.append(loja)

        ajuste = Adw.PreferencesGroup(
            title="Corrigir a escala",
            description="Use quando a agenda não tiver o código certo. A correção vale só para este dia.",
        )
        opcoes = [None, TipoDia.POSTO, TipoDia.FOLGA, TipoDia.PLANTAO, TipoDia.INDISPONIVEL, TipoDia.FERIAS]
        nomes = ["Automático (agenda e escala)"] + [o.rotulo for o in opcoes[1:]]
        combo = Adw.ComboRow(title="Tipo do dia", model=Gtk.StringList.new(nomes))
        atual = e.escala.ajustes.get(d)
        combo.set_selected(opcoes.index(atual))
        combo.connect("notify::selected", lambda c, *_: self._ajustar(opcoes[c.get_selected()]))
        ajuste.add(combo)
        self.corpo.append(ajuste)

    def _comprar(self, item: str, titulo: str, preco: int) -> None:
        def ok():
            erro = self.servico.comprar(item, self.d)
            self.janela.mostrar_toast(erro or f"{titulo}: −{preco} moedas")
            self.montar()

        confirmar(self, f"{titulo}?", f"{data_longa(self.d)} · {preco} moedas.", "Comprar", ok)

    def _trocar(self, para: date) -> None:
        erro = self.servico.comprar("trocar_dia", self.d, para)
        self.janela.mostrar_toast(erro or f"Meta levada para {DIAS[para.weekday()]} {para.day}")
        self.montar()

    def _ajustar(self, tipo) -> None:
        if self.servico.estado.escala.ajustes.get(self.d) == tipo:
            return
        self.servico.ajustar_dia(self.d, tipo)
        self.montar()
