from __future__ import annotations

from datetime import date, timedelta
from gettext import gettext as _
from gettext import ngettext

from gi.repository import Adw, Gdk, Gtk

from ..core import datas
from ..core.escala import inicio_semana
from ..core.selecao import Selecao
from ..i18n import N_
from .comum import (
    botao,
    confirmar,
    duracao,
    hbox,
    limpar,
    modo_jogo,
    painel,
    rolavel,
    rotulo,
    titulo_secao,
    vbox,
)
from .desenho import BarraProgresso
from .inicio import CLASSE_CODIGO, classe_codigo, nome_tipo

STATUS = {
    "cumprido": N_("meta feita"),
    "hoje": N_("hoje"),
    "pendente": N_("dá para compensar na semana"),
    "compensado": N_("a semana compensou"),
    "perdido": N_("ficou para trás"),
    "congelado": N_("congelamento usado"),
    "livre": N_("dia livre"),
    "neutro": N_("sem meta"),
    "futuro": "",
}


class PaginaAgenda(Gtk.Box):
    titulo = N_("Agenda")
    icone = "x-office-calendar-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.mes = self.servico.hoje().replace(day=1)
        self.pintar = False
        self.selecao = Selecao(())
        self._celulas: dict[date, Gtk.Button] = {}
        self._dia_de: dict[Gtk.Widget, date] = {}
        self._rotulos: dict[date, str] = {}
        self._tipos: list[Gtk.Button] = []
        self._origem: tuple[float, float] | None = None
        self.corpo = vbox(16)
        self.append(rolavel(self.corpo, 1100))
        self.barra = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        self.append(self.barra)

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
                dica=_("Mês anterior"),
            )
        )
        cab.append(rotulo(datas.mes_ano(self.mes).capitalize(), "titulo-dia"))
        cab.append(
            botao(
                "",
                "flat",
                "circular",
                icone="go-next-symbolic",
                ao_clicar=lambda: self._mudar(1),
                dica=_("Próximo mês"),
            )
        )
        cab.append(botao(_("Hoje"), "flat", ao_clicar=self._hoje))
        esp = Gtk.Box(hexpand=True)
        cab.append(esp)
        cab.append(
            rotulo(_("Agenda: {estado}").format(estado=s.agenda_status), "minusculo", "sutil", valign=Gtk.Align.CENTER)
        )
        pintar = Gtk.ToggleButton(
            child=Adw.ButtonContent(label=_("_Pintar"), icon_name="document-edit-symbolic", use_underline=True),
            active=self.pintar,
            tooltip_text=_("Marcar o tipo de vários dias de uma vez"),
        )
        pintar.add_css_class("flat")
        pintar.connect("toggled", lambda b: self.definir_pintar(b.get_active()))
        cab.append(pintar)
        self._botao_pintar = pintar
        cab.append(botao(_("Atualizar"), "flat", icone="view-refresh-symbolic", ao_clicar=self.janela.sincronizar))
        cab.append(botao(_("Configurar agenda"), "flat", ao_clicar=self.janela.configurar_agenda))
        self.corpo.append(cab)
        if self.pintar:
            self.corpo.append(
                rotulo(
                    _(
                        "Modo pintar: clique ou arraste sobre os dias do mês para selecionar; Shift+clique pega um "
                        "intervalo. No teclado, as setas andam, Espaço marca o dia e Enter vai para os tipos. Depois "
                        "escolha o tipo na barra de baixo. Dias passados também podem ser corrigidos."
                    ),
                    "minusculo",
                    "sutil",
                    wrap=True,
                    xalign=0,
                )
            )

        grade = Gtk.Grid(column_homogeneous=True, row_spacing=6, column_spacing=6)
        for i, n in enumerate(datas.dias_curtos()):
            grade.attach(rotulo(_(n), "minusculo", "sutil", xalign=0.5), i, 0, 1, 1)
        ini = inicio_semana(self.mes)
        linhas = 6 if (self.mes.replace(day=28) + timedelta(days=4)).replace(day=1) > ini + timedelta(weeks=5) else 5
        dias = [ini + timedelta(days=k) for k in range(linhas * 7)]
        do_mes = {d for d in dias if d.month == self.mes.month}
        if self.selecao.permitidos != do_mes:
            self.selecao = Selecao(do_mes)
        self._celulas, self._dia_de, self._rotulos = {}, {}, {}
        for k, d in enumerate(dias):
            b = self._celula(d, hoje)
            self._celulas[d], self._dia_de[b] = b, d
            grade.attach(b, k % 7, 1 + k // 7, 1, 1)
        self._preparar_grade(grade)
        self.corpo.append(grade)

        sem = e.planejador.semana(hoje)
        p = painel(10)
        p.append(
            titulo_secao(
                _("Semana atual"),
                rotulo(
                    _("{feito} de {meta}").format(feito=duracao(sem.feito), meta=duracao(sem.meta)), "numero", "sutil"
                ),
            )
        )
        p.append(BarraProgresso(min(1, sem.feito / sem.meta) if sem.meta else 0, "sucesso", altura=10))
        p.append(
            rotulo(
                _("Se a semana fechar a meta, os dias que ficaram para trás são compensados e a sequência não quebra."),
                "minusculo",
                "sutil",
                wrap=True,
            )
        )
        self.corpo.append(p)

        perfil = self.servico.perfil
        codigos = " · ".join(f"{r.exemplo}: {perfil.tipo(r.tipo).nome}" for r in perfil.regras)
        leg = painel(8)
        leg.append(rotulo(_("Códigos da agenda"), "secao"))
        ajuda = (
            _("Clique num dia para comprar folga ou corrigir a escala.")
            if modo_jogo(self.servico)
            else _("Clique num dia para tirar o dia livre ou corrigir a escala.")
        )
        leg.append(
            rotulo(
                _("{codigos}. {ajuda}").format(codigos=codigos, ajuda=ajuda) if codigos else ajuda,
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
        if dm.hachurado:
            b.add_css_class("plantao")
        if d == hoje:
            b.add_css_class("hoje")
        c = vbox(3)
        topo = hbox(4)
        topo.append(
            rotulo(str(d.day), "numero", "minusculo", "sutil" if d.month != self.mes.month else "", hexpand=True)
        )
        if "dia_livre" in dm.itens:
            topo.append(rotulo(_("livre"), "minusculo", "sucesso"))
        elif "meia_meta" in dm.itens:
            topo.append(rotulo("½", "minusculo", "sucesso"))
        c.append(topo)
        cod = rotulo(dm.dia.codigo, "codigo-dia", "codigo-celula")
        cod.set_halign(Gtk.Align.START)
        if dm.status == "cumprido":
            cod.add_css_class("risco")
        elif classe := classe_codigo(e.escala, dm.dia.tipo):
            cod.add_css_class(classe)
        c.append(cod)
        if d <= hoje and (dm.meta or dm.feito):
            c.append(
                rotulo(
                    f"{dm.feito}/{dm.meta}" if dm.meta else _("{n} min").format(n=dm.feito),
                    "numero",
                    "minusculo",
                    "sutil",
                )
            )
        elif dm.meta:
            c.append(rotulo(_("meta {n}").format(n=dm.meta), "numero", "minusculo", "sutil"))
        else:
            c.append(rotulo(" ", "minusculo"))
        b.set_child(c)
        if d.month != self.mes.month:
            b.set_opacity(0.45)
        b.set_tooltip_text(f"{nome_tipo(e.escala, dm.dia.tipo)}{' · ' + dm.dia.detalhe if dm.dia.detalhe else ''}")
        self._rotulos[d] = f"{datas.data_longa(d)}, {nome_tipo(e.escala, dm.dia.tipo)}"
        b.connect("clicked", lambda *_: self._clicou(d))
        return b

    def _clicou(self, d: date) -> None:
        if self.pintar:
            self.selecao.alternar(d)
            self._refrescar()
        else:
            DialogoDia(self.janela, d).present(self.janela)

    def definir_pintar(self, ligado: bool) -> None:
        if ligado == self.pintar:
            return
        self.pintar = ligado
        self.selecao.limpar()
        self.atualizar()
        alvo = self._celulas.get(self.mes) if ligado else self._botao_pintar
        if alvo is not None:
            alvo.grab_focus()

    def _preparar_grade(self, grade: Gtk.Grid) -> None:
        arrasto = Gtk.GestureDrag(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        arrasto.connect("drag-begin", self._arrasto_inicio)
        arrasto.connect("drag-update", self._arrasto_meio)
        grade.add_controller(arrasto)
        teclas = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        teclas.connect("key-pressed", self._tecla)
        grade.add_controller(teclas)
        if self.pintar:
            grade.set_cursor_from_name("cell")
        self._grade = grade
        self._montar_barra()
        self._refrescar()

    def _dia_em(self, x: float, y: float) -> date | None:
        w = self._grade.pick(x, y, Gtk.PickFlags.DEFAULT)
        while w is not None and w not in self._dia_de:
            w = w.get_parent()
        return self._dia_de.get(w) if w is not None else None

    def _arrasto_inicio(self, g: Gtk.GestureDrag, x: float, y: float) -> None:
        d = self._dia_em(x, y) if self.pintar else None
        self._origem = None
        if d is None or d not in self.selecao.permitidos:
            g.set_state(Gtk.EventSequenceState.DENIED)
            return
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        intervalo = bool(g.get_current_event_state() & Gdk.ModifierType.SHIFT_MASK)
        self._origem = None if intervalo else (x, y)
        self.selecao.comecar(d, intervalo=intervalo)
        self._celulas[d].grab_focus()
        self._refrescar()

    def _arrasto_meio(self, g: Gtk.GestureDrag, dx: float, dy: float) -> None:
        if not self.pintar or self._origem is None:
            return
        d = self._dia_em(self._origem[0] + dx, self._origem[1] + dy)
        if d is not None:
            self.selecao.estender(d)
            self._refrescar()

    def _tecla(self, _c, tecla: int, _cod: int, estado: Gdk.ModifierType) -> bool:
        if not self.pintar:
            return False
        foco = self._focado()
        passos = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -7, Gdk.KEY_Down: 7}
        if tecla in passos and foco is not None:
            alvo = self._celulas.get(foco + timedelta(days=passos[tecla]))
            if alvo is not None:
                alvo.grab_focus()
            return True
        if tecla in (Gdk.KEY_space, Gdk.KEY_KP_Space) and foco is not None:
            self.selecao.comecar(foco, intervalo=bool(estado & Gdk.ModifierType.SHIFT_MASK))
            self._refrescar()
            return True
        if tecla in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
            self._escolher_tipo()
            return True
        if tecla == Gdk.KEY_Escape:
            self.definir_pintar(False)
            return True
        return False

    def _focado(self) -> date | None:
        w = self.get_root().get_focus() if self.get_root() else None
        while w is not None and w not in self._dia_de:
            w = w.get_parent()
        return self._dia_de.get(w) if w is not None else None

    def _escolher_tipo(self) -> None:
        if not len(self.selecao):
            self.janela.mostrar_toast(_("Selecione pelo menos um dia."))
        elif self._tipos:
            self._tipos[0].grab_focus()

    def _refrescar(self) -> None:
        for d, b in self._celulas.items():
            marcado = self.pintar and d in self.selecao
            if marcado:
                b.add_css_class("selecionado")
            else:
                b.remove_css_class("selecionado")
            texto = self._rotulos[d] + (", " + _("selecionado") if marcado else "")
            b.update_property([Gtk.AccessibleProperty.LABEL], [texto])
        if self.pintar:
            n = len(self.selecao)
            self._contador.set_text(self._texto_contador(n))
            for b in self._tipos:
                b.set_sensitive(n > 0)

    def _montar_barra(self) -> None:
        self.barra.set_reveal_child(self.pintar)
        self._tipos = []
        if not self.pintar:
            self.barra.set_child(None)
            return
        ab = Gtk.ActionBar()
        self._contador = rotulo("", "numero")
        ab.pack_start(self._contador)
        tipos = hbox(6)
        self._tipos = []
        for t in self.servico.perfil.tipos:
            amostra = Gtk.Box(valign=Gtk.Align.CENTER)
            amostra.add_css_class("amostra-tipo")
            if c := CLASSE_CODIGO.get(t.cor):
                amostra.add_css_class(c)
            if t.hachura:
                amostra.add_css_class("hachura")
            conteudo = hbox(6)
            conteudo.append(amostra)
            conteudo.append(Gtk.Label(label=t.nome))
            b = Gtk.Button(
                child=conteudo, tooltip_text=_("Marcar os dias selecionados como {tipo}").format(tipo=t.nome)
            )
            b.update_property([Gtk.AccessibleProperty.LABEL], [t.nome])
            b.connect("clicked", lambda _b, tid=t.id: self._aplicar(tid))
            tipos.append(b)
            self._tipos.append(b)
        limpar_aj = botao(
            _("Limpar ajuste"),
            "flat",
            ao_clicar=lambda: self._aplicar(None),
            dica=_("Volta os dias selecionados para a agenda e o ciclo da escala"),
        )
        tipos.append(limpar_aj)
        self._tipos.append(limpar_aj)
        ab.set_center_widget(tipos)
        ab.pack_end(botao(_("Cancelar"), ao_clicar=lambda: self.definir_pintar(False)))
        self.barra.set_child(ab)

    @staticmethod
    def _texto_contador(n: int) -> str:
        return ngettext("{n} dia selecionado", "{n} dias selecionados", n).format(n=n)

    def _aplicar(self, tipo: str | None) -> None:
        dias = self.selecao.ordenados()
        if not dias:
            return
        self.selecao.limpar()
        n = self.servico.ajustar_dias(dias, tipo)
        if n == 0:
            texto = _("Esses dias já estavam assim")
        elif tipo is None:
            texto = ngettext("{n} dia voltou para a escala", "{n} dias voltaram para a escala", n).format(n=n)
        else:
            texto = ngettext("{n} dia marcado como {tipo}", "{n} dias marcados como {tipo}", n).format(
                n=n, tipo=self.servico.perfil.tipo(tipo).nome
            )
        self._refrescar()
        self.janela.mostrar_toast(texto)
        if b := self._celulas.get(dias[0]):
            b.grab_focus()

    def _mudar(self, n: int) -> None:
        m = self.mes.month - 1 + n
        self.mes = date(self.mes.year + m // 12, m % 12 + 1, 1)
        self.selecao.limpar()
        self.atualizar()

    def _hoje(self) -> None:
        self.mes = self.servico.hoje().replace(day=1)
        self.selecao.limpar()
        self.atualizar()


def dia_da_semana(d: date) -> str:
    return _("{dia_semana} {dia}").format(dia_semana=datas.dia_semana(d), dia=d.day)


class DialogoDia(Adw.Dialog):
    def __init__(self, janela, d: date):
        super().__init__(title=datas.data_longa(d), content_width=520)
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
        origem = {
            "agenda": _("pela agenda"),
            "manual": _("ajuste manual"),
            "feriado": _("feriado"),
            "escala": _("escala fixa"),
        }[dm.dia.origem]
        info = Adw.PreferencesGroup()
        info.add(
            Adw.ActionRow(
                use_markup=False,
                title=nome_tipo(e.escala, dm.dia.tipo),
                subtitle=f"{dm.dia.codigo} · {dm.dia.detalhe or '—'} · {origem}",
            )
        )
        status = STATUS.get(dm.status, "")
        r = Adw.ActionRow(use_markup=False, title=_("Meta"), subtitle=_(status) if status else "")
        r.add_suffix(
            rotulo(
                _("{feito} / {meta} min").format(feito=dm.feito, meta=dm.meta)
                if dm.meta
                else _("{feito} min · sem meta").format(feito=dm.feito),
                "numero",
            )
        )
        info.add(r)
        self.corpo.append(info)

        jogo = modo_jogo(s)
        gratis = any(c.gratis and c.data == d for c in e.compras)
        # Um dia livre marcado com o modo jogo desligado precisa continuar desfazível depois de religar.
        if d >= s.hoje() and (not jogo or gratis):
            self.corpo.append(self._dia_livre(dm, gratis))
        if d >= s.hoje() and jogo:
            loja = Adw.PreferencesGroup(
                title=_("Loja"),
                description=ngettext("Você tem {n} moeda.", "Você tem {n} moedas.", e.moedas).format(n=e.moedas),
            )
            for item, titulo, sub in (
                (
                    "dia_livre",
                    _("Comprar dia livre"),
                    _("Zera a meta do dia. Do 4º na mesma semana em diante custa 50% a mais."),
                ),
                ("meia_meta", _("Meia meta"), _("Corta a meta do dia pela metade.")),
            ):
                row = Adw.ActionRow(use_markup=False, title=titulo, subtitle=sub)
                erro = p.pode_comprar(item, d)
                preco = p.preco(item, d) if dm.meta_base else 0
                b = botao(ngettext("{n} moeda", "{n} moedas", preco).format(n=preco), "pill")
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
                    title=_("Trocar a meta para outro dia"),
                    subtitle=ngettext(
                        "Leva a meta inteira para outro dia da semana · {n} moeda",
                        "Leva a meta inteira para outro dia da semana · {n} moedas",
                        p.preco("trocar_dia", d),
                    ).format(n=p.preco("trocar_dia", d)),
                )
                row.set_model(Gtk.StringList.new([dia_da_semana(x) for x in outros]))
                b = botao(_("Trocar"), "flat")
                b.set_valign(Gtk.Align.CENTER)
                b.connect("clicked", lambda *_: self._trocar(outros[row.get_selected()]))
                row.add_suffix(b)
                loja.add(row)
            self.corpo.append(loja)

        ajuste = Adw.PreferencesGroup(
            title=_("Corrigir a escala"),
            description=_("Use quando a agenda não tiver o código certo. A correção vale só para este dia."),
        )
        tipos = e.escala.perfil.tipos
        opcoes = [None] + [t.id for t in tipos]
        nomes = [_("Automático (agenda e escala)")] + [t.nome for t in tipos]
        combo = Adw.ComboRow(title=_("Tipo do dia"), model=Gtk.StringList.new(nomes))
        atual = e.escala.ajustes.get(d)
        combo.set_selected(opcoes.index(atual) if atual in opcoes else 0)
        combo.connect("notify::selected", lambda c, *_: self._ajustar(opcoes[c.get_selected()]))
        ajuste.add(combo)
        self.corpo.append(ajuste)

    def _comprar(self, item: str, titulo: str, preco: int) -> None:
        def ok():
            erro = self.servico.comprar(item, self.d)
            self.janela.mostrar_toast(
                erro or ngettext("{titulo}: −{n} moeda", "{titulo}: −{n} moedas", preco).format(titulo=titulo, n=preco)
            )
            self.montar()

        confirmar(
            self,
            _("{titulo}?").format(titulo=titulo),
            ngettext("{data} · {n} moeda.", "{data} · {n} moedas.", preco).format(
                data=datas.data_longa(self.d), n=preco
            ),
            _("Comprar"),
            ok,
        )

    def _trocar(self, para: date) -> None:
        erro = self.servico.comprar("trocar_dia", self.d, para)
        self.janela.mostrar_toast(erro or _("Meta levada para {dia}").format(dia=dia_da_semana(para)))
        self.montar()

    def _dia_livre(self, dm, gratis: bool) -> Gtk.Widget:
        g = Adw.PreferencesGroup(title=_("Dia livre"))
        if gratis:
            row = Adw.ActionRow(use_markup=False, title=_("Dia livre"), subtitle=_("A meta deste dia está zerada."))
            b = botao(_("Desfazer"), "flat")
            b.connect("clicked", lambda *_: self._liberar(False))
        else:
            row = Adw.ActionRow(
                use_markup=False, title=_("Tirar o dia livre"), subtitle=_("Zera a meta do dia, sem custo.")
            )
            b = botao(_("Liberar"), "pill")
            erro = None if dm.meta > 0 and "dia_livre" not in dm.itens else _("Esse dia já não tem meta.")
            b.set_sensitive(erro is None)
            if erro:
                b.set_tooltip_text(erro)
            b.connect("clicked", lambda *_: self._liberar(True))
        b.set_valign(Gtk.Align.CENTER)
        row.add_suffix(b)
        g.add(row)
        return g

    def _liberar(self, livre: bool) -> None:
        erro = self.servico.liberar_dia(self.d, livre)
        if erro:
            self.janela.mostrar_toast(erro)
        self.montar()

    def _ajustar(self, tipo) -> None:
        if self.servico.estado.escala.ajustes.get(self.d) == tipo:
            return
        self.servico.ajustar_dia(self.d, tipo)
        self.montar()
