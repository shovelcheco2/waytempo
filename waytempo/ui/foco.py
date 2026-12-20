from __future__ import annotations

from datetime import datetime, timedelta
from gettext import gettext as _

from gi.repository import Adw, Gtk

from ..core import datas
from ..core.pomodoro import Fase
from ..core.trilha import topico_disponivel
from .comum import botao, confirmar, duracao, hbox, limpar, modo_jogo, painel, rolavel, rotulo, titulo_secao, vbox
from .desenho import Anel, BarraProgresso

COR_FASE = {
    Fase.FOCO: "destaque",
    Fase.LIVRE: "destaque",
    Fase.PAUSA_CURTA: "sucesso",
    Fase.PAUSA_LONGA: "sucesso",
    Fase.PARADO: "destaque",
}


class PaginaFoco(Gtk.Box):
    titulo = "Foco"
    icone = "alarm-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.sessao = janela.sessao
        corpo = vbox(20)

        centro = vbox(14, halign=Gtk.Align.CENTER)
        self.modo = Adw.ToggleGroup(halign=Gtk.Align.CENTER)
        self.modo.add(Adw.Toggle(label="Pomodoro", name="pomodoro"))
        self.modo.add(Adw.Toggle(label="Livre", name="livre"))
        self.modo.set_active_name("pomodoro")
        centro.append(self.modo)

        sobre = Gtk.Overlay(halign=Gtk.Align.CENTER)
        self.anel = Anel(300)
        sobre.set_child(self.anel)
        meio = vbox(2, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.l_fase = rotulo("Pronto", "sutil", xalign=0.5)
        self.l_relogio = rotulo("25:00", "numero-gigante", xalign=0.5)
        self.l_ciclos = rotulo("", "minusculo", "sutil", xalign=0.5)
        meio.append(self.l_fase)
        meio.append(self.l_relogio)
        meio.append(self.l_ciclos)
        sobre.add_overlay(meio)
        centro.append(sobre)

        self.topicos = Gtk.StringList()
        self.ids: list[str] = []
        self.escolha = Gtk.DropDown(model=self.topicos, enable_search=True, width_request=420)
        self.escolha.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.escolha.connect("notify::selected", self._escolheu)
        centro.append(self.escolha)

        self.botoes = hbox(10, halign=Gtk.Align.CENTER)
        centro.append(self.botoes)
        corpo.append(centro)

        self.hoje = painel(10)
        corpo.append(self.hoje)
        self.append(rolavel(corpo, 760))
        self._fase_desenhada = None
        self._preenchendo = False
        self.sessao.connect("mudou", lambda *_: self._relogio())

    def atualizar(self) -> None:
        s = self.servico
        e = s.estado
        concl = e.concluidos_set()
        prox = e.proximo()
        self._preenchendo = True
        self.ids = [""]
        nomes = ["Sem tópico específico"]
        for t in s.curriculo.topicos():
            if t.id not in concl and (topico_disponivel(t, concl) or t.id == self.sessao.topico):
                self.ids.append(t.id)
                nomes.append(f"F{t.fase} · {t.titulo}")
        self.topicos.splice(0, self.topicos.get_n_items(), nomes)
        alvo = self.sessao.topico or (prox.id if prox else "")
        self.escolha.set_selected(self.ids.index(alvo) if alvo in self.ids else 0)
        if not self.sessao.topico and alvo:
            self.sessao.topico = alvo
        self._preenchendo = False

        limpar(self.hoje)
        hoje = s.hoje()
        dm = e.planejador.dia(hoje)
        cab = hbox(10)
        cab.append(
            titulo_secao(
                "Hoje", rotulo(f"{dm.feito} / {dm.meta} min" if dm.meta else f"{dm.feito} min", "numero", "sutil")
            )
        )
        cab.get_first_child().set_hexpand(True)
        cab.append(
            botao(
                "Registrar tempo",
                "flat",
                icone="list-add-symbolic",
                ao_clicar=lambda: DialogoTempo(self.janela, self._topico_escolhido()).present(self.janela),
            )
        )
        self.hoje.append(cab)
        self.hoje.append(BarraProgresso(dm.fracao if dm.meta else (1 if dm.feito else 0), "sucesso", altura=10))
        blocos = s.focos_do_dia(hoje)
        if not blocos:
            self.hoje.append(
                rotulo(
                    "Nenhum bloco ainda. Um bloco de 25 min já vale 10 XP e 5 moedas. Estudou sem o cronômetro? Use Registrar tempo."
                    if modo_jogo(s)
                    else _("Nenhum bloco ainda. Estudou sem o cronômetro? Use Registrar tempo."),
                    "sutil",
                    wrap=True,
                )
            )
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lista.add_css_class("boxed-list")
        for ev in reversed(blocos[-8:]):
            ini = datetime.fromisoformat(ev.dados["inicio"]).astimezone()
            t = s.curriculo.topico(ev.dados.get("topico", ""))
            manual = " · registrado à mão" if ev.dados.get("tipo") == "manual" else ""
            row = Adw.ActionRow(
                use_markup=False, title=t.titulo if t else "Estudo livre", subtitle=ini.strftime("%H:%M") + manual
            )
            row.add_suffix(rotulo(duracao(int(ev.dados["segundos"]) // 60), "numero"))
            apagar = botao("", "flat", icone="user-trash-symbolic", dica="Apagar este bloco")
            apagar.set_valign(Gtk.Align.CENTER)
            apagar.connect(
                "clicked",
                lambda *_, eid=ev.id: confirmar(
                    self.janela,
                    "Apagar este bloco?",
                    "O tempo sai do dia, do tópico e das estatísticas.",
                    "Apagar",
                    lambda: self._apagar(eid),
                    destrutivo=True,
                ),
            )
            row.add_suffix(apagar)
            lista.append(row)
        if blocos:
            self.hoje.append(lista)
        self._fase_desenhada = None
        self._relogio()

    def _apagar(self, eid: str) -> None:
        self.servico.remover_foco(eid)

    def _topico_escolhido(self) -> str:
        i = self.escolha.get_selected()
        return self.ids[i] if 0 <= i < len(self.ids) else ""

    def _escolheu(self, *_):
        if self._preenchendo:
            return
        i = self.escolha.get_selected()
        if 0 <= i < len(self.ids):
            self.sessao.trocar_topico(self.ids[i])

    def _relogio(self) -> None:
        if not self.get_mapped():
            return
        ses = self.sessao
        f = ses.timer.fase
        if f == Fase.PARADO:
            mins = int(self.servico.config["pomodoro"]["foco"])
            self.l_relogio.set_text("∞" if self.modo.get_active_name() == "livre" else f"{mins:02d}:00")
            self.anel.definir(0, "destaque")
        else:
            self.l_relogio.set_text(ses.texto_relogio())
            self.anel.definir(ses.fracao(), COR_FASE[f])
        self.l_fase.set_text(f.rotulo + (" · pausado" if ses.timer.pausado else ""))
        self.l_ciclos.set_text(
            f"{ses.timer.ciclos} bloco(s) nesta sessão" if f != Fase.PARADO and not ses.timer.livre else ""
        )
        estado = (f, ses.timer.pausado)
        if estado != self._fase_desenhada:
            self._fase_desenhada = estado
            self._botoes()

    def _botoes(self) -> None:
        limpar(self.botoes)
        ses = self.sessao
        if ses.timer.fase == Fase.PARADO:
            self.modo.set_sensitive(True)
            self.botoes.append(
                botao(
                    "Começar",
                    "suggested-action",
                    "pill",
                    icone="media-playback-start-symbolic",
                    ao_clicar=lambda: ses.iniciar(ses.topico, self.modo.get_active_name() == "livre"),
                )
            )
            return
        self.modo.set_sensitive(False)
        self.botoes.append(
            botao(
                "Retomar" if ses.timer.pausado else "Pausar",
                "pill",
                icone="media-playback-start-symbolic" if ses.timer.pausado else "media-playback-pause-symbolic",
                ao_clicar=ses.pausar_ou_retomar,
            )
        )
        rot = "Fazer pausa" if ses.em_foco else "Voltar ao foco"
        self.botoes.append(botao(rot, "pill", icone="media-skip-forward-symbolic", ao_clicar=ses.pular))
        self.botoes.append(
            botao("Encerrar", "pill", "destructive-action", icone="media-playback-stop-symbolic", ao_clicar=ses.parar)
        )


class DialogoTempo(Adw.Dialog):
    def __init__(self, janela, topico: str = "", minutos: int = 25, fim: datetime | None = None):
        super().__init__(title="Registrar tempo", content_width=520)
        self.janela = janela
        s = janela.servico
        fim = fim or datetime.now()
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        hb.pack_start(botao("Cancelar", ao_clicar=self.close))
        hb.pack_end(botao("Registrar", "suggested-action", ao_clicar=self._salvar))
        tv.add_top_bar(hb)
        g = Adw.PreferencesGroup(
            margin_top=12,
            margin_bottom=18,
            margin_start=18,
            margin_end=18,
            description="Para o tempo que o cronômetro não pegou. Vale XP e moedas como qualquer bloco."
            if modo_jogo(s)
            else _("Para o tempo que o cronômetro não pegou. Conta na meta como qualquer bloco."),
        )
        concl = s.estado.concluidos_set()
        self.ids = [""]
        nomes = ["Sem tópico específico"]
        for t in s.curriculo.topicos():
            if t.id not in concl or t.id == topico:
                self.ids.append(t.id)
                nomes.append(f"F{t.fase} · {t.titulo}")
        self.topico = Adw.ComboRow(title="Tópico", model=Gtk.StringList.new(nomes), enable_search=True)
        self.topico.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.topico.set_selected(self.ids.index(topico) if topico in self.ids else 0)
        self.minutos = Adw.SpinRow.new_with_range(1, 300, 5)
        self.minutos.set_title("Minutos")
        self.minutos.set_value(minutos)
        self.dia = Adw.EntryRow(title="Dia (dd/mm/aaaa)", text=datas.br(fim.date()))
        self.hora = Adw.EntryRow(title="Terminou às (hh:mm)", text=fim.strftime("%H:%M"))
        for w in (self.topico, self.minutos, self.dia, self.hora):
            g.add(w)
        tv.set_content(g)
        self.set_child(tv)

    def _salvar(self) -> None:
        try:
            dia = datas.ler(self.dia.get_text())
            h, m = (int(x) for x in self.hora.get_text().strip().replace("h", ":").split(":"))
            fim = datetime(dia.year, dia.month, dia.day, h, m).astimezone()
        except ValueError:
            self.janela.mostrar_toast("Confira o dia (dd/mm/aaaa) e a hora (hh:mm).")
            return
        if fim > datetime.now().astimezone() + timedelta(minutes=1):
            self.janela.mostrar_toast("Esse horário ainda não chegou.")
            return
        minutos = int(self.minutos.get_value())
        tid = self.ids[self.topico.get_selected()]
        self.janela.servico.registrar_foco(fim - timedelta(minutes=minutos), minutos * 60, tid, "manual")
        self.close()
        self.janela.mostrar_toast(f"{minutos} min registrados.")
