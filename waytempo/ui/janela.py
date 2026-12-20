from __future__ import annotations

import subprocess
import sys
import threading
from datetime import datetime, timedelta
from gettext import gettext as _
from gettext import ngettext
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from ..config import DIR_DADOS, RAIZ_APP
from ..integracoes import backup, coleta, exercism, ferramentas, git_estudos
from ..sessao import Sessao, sessao_interrompida
from .agenda import PaginaAgenda
from .biblioteca import PaginaBiblioteca
from .comum import botao, confirmar, hbox, modo_jogo, painel, rotulo, titulo_secao, vbox
from .conquistas import PaginaConquistas, PaginaLoja
from .estatisticas import PaginaEstatisticas
from .estudo import PaginaEstudo
from .foco import DialogoTempo, PaginaFoco
from .inicio import PaginaInicio
from .revisao import DialogoCartao, PaginaRevisao
from .trilha import DialogoTopico, PaginaTrilha

PAGINAS = [
    ("inicio", PaginaInicio),
    ("estudo", PaginaEstudo),
    ("trilha", PaginaTrilha),
    ("foco", PaginaFoco),
    ("revisao", PaginaRevisao),
    ("agenda", PaginaAgenda),
    ("estatisticas", PaginaEstatisticas),
    ("conquistas", PaginaConquistas),
    ("loja", PaginaLoja),
    ("biblioteca", PaginaBiblioteca),
]
PAGINAS_JOGO = {"conquistas", "loja"}


def paginas_visiveis(jogo: bool) -> list[str]:
    return [n for n, _c in PAGINAS if jogo or n not in PAGINAS_JOGO]


def atalhos_paginas(jogo: bool) -> dict[str, list[str]]:
    visiveis = paginas_visiveis(jogo)
    return {n: [f"<Ctrl>{visiveis.index(n) + 1}"] if n in visiveis[:9] else [] for n, _c in PAGINAS}


SCRIPT_SETUP = RAIZ_APP / "scripts" / "setup-ambiente.sh"


class Janela(Adw.ApplicationWindow):
    def __init__(self, app, servico):
        super().__init__(application=app, title="Waytempo", default_width=1320, default_height=880)
        self.set_size_request(900, 620)
        self.servico = servico
        self.sessao = Sessao(servico)
        self.cinema = False
        self._sujas: set[str] = set()
        self._nivel = servico.estado.nivel
        self._jogo = modo_jogo(servico)
        self._sincronizando = False

        self.toasts = Adw.ToastOverlay()
        self.split = Adw.NavigationSplitView(min_sidebar_width=230, max_sidebar_width=270, sidebar_width_fraction=0.2)
        self.toasts.set_child(self.split)
        self.set_content(self.toasts)

        self.paginas: dict[str, Gtk.Widget] = {}
        self.pilha = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)
        for nome, cls in PAGINAS:
            p = cls(self)
            self.paginas[nome] = p
            self.pilha.add_named(p, nome)

        self._montar_lateral()
        self._montar_conteudo()
        self._acoes()

        servico.ouvir(self._mudou)
        self.sessao.connect("mudou", lambda *_: self._mini_timer())
        self.sessao.connect("fase-trocada", self._fase_trocada)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self._mudou())
        self.connect("close-request", self._fechar)
        self.connect("notify::is-active", self._ativou)
        self.ir("inicio")
        if servico.erro_escala:
            self.mostrar_toast(
                _("O arquivo da escala tem um erro e foi ignorado: {erro}").format(erro=servico.erro_escala), 8
            )
        GLib.timeout_add_seconds(1, self._primeira_sincronia)
        GLib.timeout_add_seconds(15 * 60, self._sincronia_periodica)
        GLib.timeout_add_seconds(60, self._virada_do_dia)
        self._dia = servico.hoje()

    def _montar_lateral(self) -> None:
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        menu = Gio.Menu()
        menu.append(_("Preferências"), "win.preferencias")
        menu.append(_("Sincronizar agora"), "win.sincronizar")
        sec = Gio.Menu()
        sec.append(_("Fazer backup agora"), "win.backup")
        sec.append(_("Importar backup…"), "win.importar")
        menu.append_section(None, sec)
        sec2 = Gio.Menu()
        sec2.append(_("Como usar"), "win.como-usar")
        sec2.append(_("Atalhos de teclado"), "win.show-help-overlay")
        sec2.append(_("Sobre o Waytempo"), "win.sobre")
        menu.append_section(None, sec2)
        hb.pack_end(
            Gtk.MenuButton(
                icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=_("Menu principal"), primary=True
            )
        )
        tv.add_top_bar(hb)

        caixa = vbox(0)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, vexpand=True)
        self.lista.add_css_class("navigation-sidebar")
        self.lista.add_css_class("navegacao")
        self._linhas: dict[str, Gtk.ListBoxRow] = {}
        self._contadores: dict[str, Gtk.Label] = {}
        for nome, _cls in PAGINAS:
            p = self.paginas[nome]
            row = Gtk.ListBoxRow()
            row.nome = nome
            h = hbox(12, margin_top=2, margin_bottom=2)
            h.append(Gtk.Image(icon_name=p.icone))
            h.append(rotulo(_(p.titulo), hexpand=True))
            cont = rotulo("", "contador", visible=False)
            h.append(cont)
            self._contadores[nome] = cont
            row.set_child(h)
            self.lista.append(row)
            self._linhas[nome] = row
        self.lista.connect("row-activated", lambda _l, r: self.ir(r.nome))
        caixa.append(self.lista)

        self.nivel_lat = vbox(4, margin_start=16, margin_end=16, margin_bottom=10)
        caixa.append(self.nivel_lat)

        self.faixa = vbox(8, "ferramentas-faixa")
        caixa.append(self.faixa)
        tv.set_content(caixa)
        self.split.set_sidebar(Adw.NavigationPage(title="Waytempo", child=tv))
        self._montar_faixa()

    def _montar_faixa(self) -> None:
        f = self.faixa
        while c := f.get_first_child():
            f.remove(c)
        f.append(rotulo(_("Ferramentas"), "minusculo", "sutil"))
        fb = hbox(2, homogeneous=True)
        for fid in self.servico.config["ferramentas"]["ordem"]:
            ft = ferramentas.CATALOGO.get(fid)
            if not ft:
                continue
            ok = ferramentas.instalada(ft)
            b = Gtk.Button(icon_name=ft.icone)
            b.add_css_class("flat")
            b.add_css_class("ferramenta")
            b.set_tooltip_text(
                _(ft.dica) if ok else _("{nome} não está instalado. Clique para instalar.").format(nome=ft.nome)
            )
            if not ok:
                b.set_opacity(0.4)
            b.connect("clicked", lambda *_, x=ft: self.usar_ferramenta(x.id))
            fb.append(b)
        f.append(fb)

    def _montar_conteudo(self) -> None:
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        self.titulo = Adw.WindowTitle(title=_("Início"))
        hb.set_title_widget(self.titulo)
        self.b_sessao = botao(
            _("Começar sessão"),
            "suggested-action",
            icone="media-playback-start-symbolic",
            ao_clicar=lambda: self.comecar_sessao(),
        )
        self.b_sessao.set_tooltip_text(_("Abre o projeto ou o material do próximo passo e começa o timer (Ctrl+Enter)"))
        self.b_timer = Gtk.Button(visible=False, tooltip_text=_("Ir para o foco"))
        self.b_timer.add_css_class("flat")
        self.b_timer.connect("clicked", lambda *_: self.ir("foco"))
        hb.pack_end(self.b_sessao)
        hb.pack_end(self.b_timer)
        self.l_moedas = rotulo("", "numero", "sucesso", tooltip_text=_("Moedas"), margin_start=10)
        self.l_xp = rotulo("", "numero", "atencao", tooltip_text=_("Nível"), margin_start=6)
        hb.pack_start(self.l_xp)
        hb.pack_start(self.l_moedas)
        tv.add_top_bar(hb)
        tv.set_content(self.pilha)
        self.tv_conteudo = tv
        self.pag_conteudo = Adw.NavigationPage(title=_("Início"), child=tv)
        self.split.set_content(self.pag_conteudo)

    def _acoes(self) -> None:
        app = self.get_application()
        defs = {
            "preferencias": self.preferencias,
            "sincronizar": self.sincronizar,
            "backup": self.fazer_backup,
            "importar": self.importar_backup,
            "sobre": self.sobre,
            "sessao": lambda: self.comecar_sessao(),
            "pausar": self._pausar,
            "terminal": lambda: self.usar_ferramenta("terminal"),
            "vscode": lambda: self.usar_ferramenta("vscode"),
            "novo-cartao": lambda: self.novo_cartao(),
            "como-usar": self.como_usar,
        }
        for nome, f in defs.items():
            a = Gio.SimpleAction.new(nome, None)
            a.connect("activate", lambda *_a, ff=f: ff())
            self.add_action(a)
        for nome, _c in PAGINAS:
            a = Gio.SimpleAction.new(f"ir-{nome}", None)
            a.connect("activate", lambda *_a, n=nome: self.ir(n))
            self.add_action(a)
        atalhos = self.servico.config["atalhos"]
        for acao, teclas in atalhos.items():
            app.set_accels_for_action(f"win.{acao}", [teclas] if isinstance(teclas, str) else list(teclas))
        self._aplicar_modo_jogo()

    def _aplicar_modo_jogo(self) -> None:
        app = self.get_application()
        visiveis = paginas_visiveis(self._jogo)
        for nome, teclas in atalhos_paginas(self._jogo).items():
            self._linhas[nome].set_visible(nome in visiveis)
            self.lookup_action(f"ir-{nome}").set_enabled(nome in visiveis)
            app.set_accels_for_action(f"win.ir-{nome}", teclas)
        self.l_xp.set_visible(self._jogo)
        self.l_moedas.set_visible(self._jogo)
        self.set_help_overlay(self._ajuda_atalhos(self.servico.config["atalhos"]))

    def trocar_modo_jogo(self, ligado: bool) -> None:
        self.servico.config["geral"]["modo_jogo"] = ligado
        self.servico.config.salvar()
        self._jogo = ligado
        self._nivel = self.servico.estado.nivel
        self._aplicar_modo_jogo()
        if not ligado and self.pilha.get_visible_child_name() in PAGINAS_JOGO:
            self.ir("inicio")
        self._mudou()

    def trocar_rota(self, rid: str) -> bool:
        if self.sessao.ativa and rid != self.servico.curriculo.rota:
            self.mostrar_toast(_("Termine a sessão antes de trocar de rota."))
            return False
        self.ir("inicio")
        self.paginas["estudo"].t = None
        self.sessao.topico = ""
        self.servico.trocar_rota(rid)
        antiga = self.paginas["trilha"]
        nova = PaginaTrilha(self)
        self.pilha.remove(antiga)
        self.pilha.add_named(nova, "trilha")
        self.paginas["trilha"] = nova
        self._sujas.add("trilha")
        return True

    def assistente(self) -> None:
        from .assistente import Assistente

        Assistente(self).present(self)

    def _ajuda_atalhos(self, atalhos) -> Gtk.ShortcutsWindow:
        nomes = {
            "sessao": _("Começar sessão"),
            "pausar": _("Pausar ou retomar o timer"),
            "terminal": _("Terminal no projeto"),
            "vscode": _("VS Code no projeto"),
            "novo-cartao": _("Novo cartão"),
            "preferencias": _("Preferências"),
            "sincronizar": _("Sincronizar"),
        }
        sec = Gtk.ShortcutsSection(section_name="geral", visible=True)
        g = Gtk.ShortcutsGroup(title=_("Ações"))
        for acao, teclas in atalhos.items():
            g.add_shortcut(
                Gtk.ShortcutsShortcut(
                    title=nomes.get(acao, acao), accelerator=teclas if isinstance(teclas, str) else " ".join(teclas)
                )
            )
        sec.add_group(g)
        g2 = Gtk.ShortcutsGroup(title=_("Navegação"))
        for i, nome in enumerate(paginas_visiveis(self._jogo)[:9]):
            g2.add_shortcut(Gtk.ShortcutsShortcut(title=_(self.paginas[nome].titulo), accelerator=f"<Ctrl>{i + 1}"))
        sec.add_group(g2)
        w = Gtk.ShortcutsWindow(modal=True)
        w.add_section(sec)
        return w

    def ir(self, nome: str, **kw) -> None:
        if nome not in paginas_visiveis(self._jogo):
            nome = "inicio"
        anterior = self.pilha.get_visible_child_name()
        if anterior == "estudo" and nome != "estudo":
            self.paginas["estudo"].sair()
        if nome == "estudo" and kw.get("topico"):
            self.paginas["estudo"].abrir(kw["topico"])
            self.paginas["estudo"]._montada = True
            self._sujas.discard("estudo")
        if nome == "trilha" and "modo" in kw:
            self.paginas["trilha"].modo.set_active_name(kw["modo"])
        if nome == "trilha" and "fase" in kw:
            self.paginas["trilha"].fase_id = None
            self.paginas["trilha"].mostrar_fase(kw["fase"])
            self._sujas.discard("trilha")
        if nome == "agenda" and "pintar" in kw:
            self.paginas["agenda"].pintar = bool(kw["pintar"])
            self.paginas["agenda"].selecao.limpar()
            self._sujas.add("agenda")
        self.pilha.set_visible_child_name(nome)
        p = self.paginas[nome]
        self.titulo.set_title(_(p.titulo))
        self.pag_conteudo.set_title(_(p.titulo))
        self.lista.select_row(self._linhas[nome])
        if nome in self._sujas or not getattr(p, "_montada", False):
            p.atualizar()
            p._montada = True
            self._sujas.discard(nome)
        self.split.set_show_content(True)

    def _mudou(self) -> None:
        atual = self.pilha.get_visible_child_name()
        self._sujas = {n for n, _ in PAGINAS}
        self._sujas.discard(atual)
        self.paginas[atual].atualizar()
        self._cabecalho()
        novas = self.servico.novas_conquistas()
        if self._jogo:
            for c in novas:
                self.mostrar_toast(_("Conquista desbloqueada: {nome}").format(nome=c.nome), 5)
        nivel = self.servico.estado.nivel
        if nivel > self._nivel and self._jogo:
            self._subiu_nivel(nivel)
        self._nivel = nivel

    def _cabecalho(self) -> None:
        e = self.servico.estado
        xp, _ini, fim = e.faixa_nivel()
        self.l_xp.set_text(_("nível {n}").format(n=e.nivel))
        self.l_xp.set_tooltip_text(_("{xp} de {fim} XP para o próximo nível").format(xp=xp, fim=fim))
        self.l_moedas.set_text(ngettext("{n} moeda", "{n} moedas", e.moedas).format(n=e.moedas))
        pend = self.paginas["revisao"].contador()
        c = self._contadores["revisao"]
        c.set_text(str(pend))
        c.set_visible(pend > 0)

    def _mini_timer(self) -> None:
        if self.cinema:
            return
        ativa = self.sessao.ativa
        self.b_timer.set_visible(ativa)
        self.b_sessao.set_visible(not ativa)
        if ativa:
            t = self.servico.curriculo.topico(self.sessao.topico)
            fase = _(self.sessao.timer.fase.rotulo)
            self.b_timer.set_label(_("{fase} · {relogio}").format(fase=fase, relogio=self.sessao.texto_relogio()))
            self.b_timer.set_tooltip_text(t.titulo if t else _("Estudo livre"))

    def _fase_trocada(self, _s, antes: str, depois: str) -> None:
        if not self.servico.config["notificacoes"]["ativas"]:
            return
        if depois in ("pausa_curta", "pausa_longa"):
            self.notificar(_("Hora da pausa"), _("Bloco de foco registrado. Levanta, bebe água."))
        elif antes in ("pausa_curta", "pausa_longa"):
            self.notificar(_("Pausa acabou"), _("Bora para o próximo bloco quando quiser."))

    def notificar(self, titulo: str, corpo: str) -> None:
        if self.is_active():
            self.mostrar_toast(titulo)
            return
        n = Gio.Notification.new(titulo)
        n.set_body(corpo)
        self.get_application().send_notification("waytempo-timer", n)

    def mostrar_toast(self, texto: str, tempo: int = 3) -> None:
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(texto), timeout=tempo))

    def _subiu_nivel(self, nivel: int) -> None:
        d = Adw.Dialog(content_width=340)
        c = vbox(6, margin_top=28, margin_bottom=24, margin_start=24, margin_end=24)
        c.append(rotulo(_("Subiu de nível"), "sutil", xalign=0.5))
        c.append(rotulo(str(nivel), "subida-nivel", xalign=0.5))
        c.append(rotulo(_("Esforço de verdade virando habilidade."), "minusculo", "sutil", xalign=0.5))
        b = botao(_("Continuar"), "pill", "suggested-action", ao_clicar=d.close)
        b.set_halign(Gtk.Align.CENTER)
        b.set_margin_top(12)
        c.append(b)
        d.set_child(c)
        d.present(self)

    def abrir_topico(self, tid: str) -> None:
        DialogoTopico(self, tid).present(self)

    def novo_cartao(self, frente: str = "", topico: str = "", cartao=None, pai=None) -> None:
        DialogoCartao(self, frente, topico, cartao).present(pai or self)

    def comecar_sessao(self, tid: str | None = None) -> None:
        s = self.servico
        t = s.curriculo.topico(tid) if tid else s.estado.proximo()
        pasta = s.pasta_projeto(t.fase if t else None)
        if pasta and t and not t.videos:
            if ferramentas.tem("code"):
                ferramentas.vscode(pasta)
            ferramentas.terminal(pasta)
        if t and s.estado.atual != t.id:
            s.registro.adicionar("atual", {"topico": t.id})
        if not t:
            self.sessao.iniciar("")
            self.ir("foco")
            return
        if self.sessao.ativa:
            self.sessao.trocar_topico(t.id)
        else:
            self.sessao.iniciar(t.id)
        self.ir("estudo", topico=t.id)

    def modo_cinema(self, ativo: bool) -> None:
        self.cinema = ativo
        self.tv_conteudo.set_reveal_top_bars(not ativo)
        self.split.set_collapsed(ativo)
        self.split.set_show_content(True)
        if ativo:
            self.fullscreen()
        else:
            self.unfullscreen()
            self._mini_timer()

    def _ativou(self, *_):
        if self.is_active() and self.pilha.get_visible_child_name() == "estudo":
            self.paginas["estudo"].checar_nota()

    def pausar_global(self) -> None:
        if self.sessao.ativa:
            self.sessao.pausar_ou_retomar()
            titulo = _("Sessão pausada") if self.sessao.timer.pausado else _("Sessão retomada")
            self.notificar(titulo, self.sessao.texto_relogio())
        else:
            t = self.servico.curriculo.topico(self.paginas["estudo"].t.id) if self.paginas["estudo"].t else None
            self.sessao.iniciar(
                t.id if t else (self.servico.estado.proximo().id if self.servico.estado.proximo() else "")
            )
            self.notificar(_("Sessão iniciada"), _("Ctrl+Alt+P pausa de novo."))

    def _pausar(self) -> None:
        if self.sessao.ativa:
            self.sessao.pausar_ou_retomar()

    def usar_ferramenta(self, fid: str, comando: str | None = None) -> None:
        ft = ferramentas.CATALOGO[fid]
        if not ferramentas.instalada(ft):
            if not ft.item_setup:
                self.mostrar_toast(_("{nome} não encontrado.").format(nome=ft.nome))
                return
            confirmar(
                self,
                _("Instalar {nome}?").format(nome=ft.nome),
                _(
                    "Vou abrir um terminal rodando o instalador do ambiente (só fontes oficiais). "
                    "Se pedir senha, é você quem digita."
                )
                + f"\n\n{SCRIPT_SETUP.name} --item {ft.item_setup}",
                _("Abrir instalador"),
                lambda: (
                    ferramentas.instalar(ft.item_setup, SCRIPT_SETUP, self.servico.config.pasta("anotacoes")),
                    GLib.timeout_add_seconds(30, self._recheca_faixa),
                ),
            )
            return
        s = self.servico
        fase = s.estado.fase_atual()
        pasta = s.pasta_projeto(fase) or s.pasta_estudos
        if fid == "terminal" and comando:
            ferramentas.terminal(pasta, comando)
        elif fid == "dbeaver":
            desde = s.curriculo.banco_desde_fase
            if desde is not None and fase >= desde:
                repo = s.estado.repos.get(fase, "")
                nome = _("Waytempo · Fase {n}").format(n=fase)
                ferramentas.dbeaver(nome + (f" · {repo.split('/')[-1]}" if repo else ""))
            else:
                ferramentas.abrir("dbeaver")
        elif fid == "navegador":
            t = s.estado.proximo()
            ferramentas.abrir_url(t.links[0].url if t and t.links else "https://roadmap.sh")
        else:
            ferramentas.abrir(fid, pasta=pasta, vault=s.config.pasta("anotacoes"))

    def _recheca_faixa(self) -> bool:
        self._montar_faixa()
        return False

    def painel_ferramentas(self, fid: int) -> Gtk.Widget:
        fase = self.servico.curriculo.fase(fid)
        p = painel(10)
        pasta = self.servico.pasta_projeto(fid)
        extra = rotulo(
            str(pasta).replace(str(Path.home()), "~") if pasta else _("sem pasta de projeto"),
            "minusculo",
            "sutil",
            "mono",
        )
        p.append(titulo_secao(_("Ferramentas desta fase"), extra))
        fb = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            max_children_per_line=4,
            min_children_per_line=1,
            column_spacing=8,
            row_spacing=8,
            homogeneous=True,
        )
        for a in fase.acoes:
            b = Gtk.Button()
            c = vbox(2)
            c.append(rotulo(a.titulo, xalign=0))
            if a.tipo == "terminal" and a.alvo:
                c.append(rotulo(f"$ {a.alvo}", "mono", "minusculo", "sutil", ellipsize=3))
            elif a.dica:
                c.append(rotulo(a.dica, "minusculo", "sutil", ellipsize=3))
            b.set_child(c)
            if a.dica:
                b.set_tooltip_text(a.dica)
            b.connect("clicked", lambda *_, ac=a: self._acao(fid, ac))
            fb.append(b)
        p.append(fb)
        if not pasta:
            p.append(
                rotulo(
                    _("Vincule um repositório à fase (na Trilha, no chefão) para os comandos abrirem na pasta certa.")
                    if self._jogo
                    else _(
                        "Vincule um repositório à fase (na Trilha, no projeto) para os comandos abrirem na pasta certa."
                    ),
                    "minusculo",
                    "sutil",
                    wrap=True,
                )
            )
        return p

    def _acao(self, fid: int, a) -> None:
        pasta = self.servico.pasta_projeto(fid) or self.servico.pasta_estudos
        if a.tipo == "terminal":
            self.usar_ferramenta("terminal", a.alvo or None) if a.alvo else ferramentas.terminal(pasta)
        elif a.tipo == "url":
            ferramentas.abrir_url(a.alvo)
        elif a.tipo == "exercism":
            self._exercism(a.alvo)
        elif a.tipo in ferramentas.CATALOGO:
            self.usar_ferramenta(a.tipo)

    def _exercism(self, trilha: str) -> None:
        if not ferramentas.tem("exercism"):
            self.usar_ferramenta("terminal", "exercism version")
            return
        tk = exercism.token()
        feitos = set(self.servico.estado.exercicios)

        def trabalho():
            try:
                slug = exercism.proximo_recomendado(trilha, tk, feitos) if tk else None
            except Exception:
                slug = None
            GLib.idle_add(fim, slug)

        def fim(slug):
            cmd = f"exercism download --track={trilha}" + (f" --exercise={slug}" if slug else "")
            ferramentas.terminal(exercism.workspace() if exercism.workspace().exists() else Path.home(), cmd)

        threading.Thread(target=trabalho, daemon=True).start()

    def vincular_repo(self, fid: int) -> None:
        from .dialogos import DialogoRepo

        DialogoRepo(self, fid).present(self)

    def configurar_agenda(self) -> None:
        from .dialogos import DialogoAgenda

        DialogoAgenda(self).present(self)

    def preferencias(self) -> None:
        from .preferencias import Preferencias

        Preferencias(self).present(self)

    def como_usar(self) -> None:
        from .boas_vindas import BoasVindas

        BoasVindas(self).present(self)

    def _primeira_sincronia(self) -> bool:
        self.servico.mudou()
        perdida = sessao_interrompida()
        if perdida:
            self._oferecer_resgate(perdida)
        if not self.servico.rota_escolhida:
            self.assistente()
        elif not self.servico.config["geral"].get("boas_vindas"):
            self.como_usar()
        self.sincronizar(puxar=True)
        return False

    def _oferecer_resgate(self, d: dict) -> None:
        minutos = max(1, int(d["segundos"]) // 60)
        fim = datetime.fromisoformat(d["fim"]).astimezone().replace(tzinfo=None)
        t = self.servico.curriculo.topico(d.get("topico", ""))
        nome = t.titulo if t else _("estudo livre")
        a = Adw.AlertDialog(
            heading=_("Sessão interrompida"),
            body=_(
                "O app fechou no meio de um bloco: cerca de {min} min em {nome}, até {hora}. Registrar esse tempo?"
            ).format(min=minutos, nome=nome, hora=f"{fim:%H:%M}"),
        )
        a.add_response("nao", _("Descartar"))
        a.add_response("ajustar", _("Revisar antes"))
        a.add_response("sim", _("Registrar"))
        a.set_response_appearance("sim", Adw.ResponseAppearance.SUGGESTED)
        a.set_default_response("sim")
        a.set_close_response("nao")

        def resp(_a, r):
            if r == "sim":
                ini = fim.astimezone() - timedelta(seconds=int(d["segundos"]))
                self.servico.registrar_foco(ini, int(d["segundos"]), d.get("topico", ""), "manual")
                self.mostrar_toast(_("{n} min registrados.").format(n=minutos))
            elif r == "ajustar":
                DialogoTempo(self, d.get("topico", ""), minutos, fim).present(self)

        a.connect("response", resp)
        a.present(self)

    def _sincronia_periodica(self) -> bool:
        self.sincronizar()
        return True

    def _virada_do_dia(self) -> bool:
        if self.servico.hoje() != self._dia:
            self._dia = self.servico.hoje()
            self.servico.mudou()
        return True

    def sincronizar(self, puxar: bool = False) -> None:
        if self._sincronizando:
            return
        self._sincronizando = True
        s = self.servico
        estudos = s.pasta_estudos
        repos = dict(s.estado.repos)
        janela = s.agenda_janela()
        usar_agenda = bool(s.config["escala"]["agenda_ativa"])
        cfg = s.config.arquivo

        def trabalho():
            avisos = []
            if puxar and s.config["sync"]["ativo"]:
                erro = git_estudos.puxar(estudos)
                if erro:
                    avisos.append(_("Sincronização: {erro}").format(erro=erro))
            r = coleta.coletar(DIR_DADOS / "agenda.ics", janela, repos, usar_agenda)
            r.avisos = avisos + r.avisos
            if s.config["sync"]["backup_semanal"] and backup.precisa_semanal(s.config.pasta("backups"), s.hoje()):
                try:
                    backup.criar(estudos, s.config.pasta("backups"), cfg)
                    backup.limpar_antigos(s.config.pasta("backups"), int(s.config["sync"]["manter_backups"]))
                except Exception as ex:
                    r.avisos.append(_("Backup semanal falhou: {erro}").format(erro=ex))
            GLib.idle_add(fim, r)

        def fim(r):
            self._sincronizando = False
            s.registro.recarregar()
            novidades = s.aplicar(r)
            for a in r.avisos:
                self.mostrar_toast(a, 5)
            if novidades:
                self.mostrar_toast(_("Novidades: {lista}").format(lista=", ".join(novidades)), 5)

        threading.Thread(target=trabalho, daemon=True).start()

    def fazer_backup(self) -> None:
        s = self.servico
        try:
            arq = backup.criar(s.pasta_estudos, s.config.pasta("backups"), s.config.arquivo)
            backup.limpar_antigos(s.config.pasta("backups"), int(s.config["sync"]["manter_backups"]))
            self.mostrar_toast(_("Backup salvo: {arquivo}").format(arquivo=arq.name))
        except Exception as ex:
            self.mostrar_toast(_("Backup falhou: {erro}").format(erro=ex))

    def importar_backup(self) -> None:
        d = Gtk.FileDialog(
            title=_("Importar backup do Waytempo"),
            initial_folder=Gio.File.new_for_path(str(self.servico.config.pasta("backups"))),
        )
        d.open(self, None, self._importar_escolhido)

    def _importar_escolhido(self, d, res) -> None:
        try:
            f = d.open_finish(res)
        except GLib.Error:
            return
        caminho = Path(f.get_path())
        a = Adw.AlertDialog(
            heading=_("Importar backup?"),
            body=_(
                "Juntar mantém tudo o que existe e acrescenta o que estiver no backup. Substituir troca o progresso "
                "pelo do backup (o atual vai para a pasta Backups antes)."
            ),
        )
        a.add_response("cancelar", _("Cancelar"))
        a.add_response("substituir", _("Substituir"))
        a.add_response("juntar", _("Juntar"))
        a.set_response_appearance("substituir", Adw.ResponseAppearance.DESTRUCTIVE)
        a.set_response_appearance("juntar", Adw.ResponseAppearance.SUGGESTED)
        a.set_close_response("cancelar")

        def resp(_a, r):
            if r == "cancelar":
                return
            s = self.servico
            n = backup.importar(
                caminho, s.pasta_estudos, substituir=r == "substituir", guarda=s.config.pasta("backups")
            )
            s.registro.recarregar()
            s.mudou()
            self.mostrar_toast(ngettext("{n} arquivo importado.", "{n} arquivos importados.", n).format(n=n))

        a.connect("response", resp)
        a.present(self)

    def sobre(self) -> None:
        from .. import __version__

        d = Adw.AboutDialog(
            application_name="Waytempo",
            application_icon="io.github.shovelcheco2.Waytempo",
            version=__version__,
            developer_name="shovelcheco2",
            license_type=Gtk.License.MIT_X11,
            comments=_("Rotas de estudo com metas que se ajustam à sua rotina de trabalho."),
            website="https://github.com/shovelcheco2/waytempo",
        )
        d.present(self)

    def _fechar(self, *_):
        self.paginas["estudo"].sair()
        if self.sessao.ativa:
            self.sessao.parar()
        s = self.servico
        if s.config["sync"]["ativo"] and git_estudos.disponivel() and git_estudos.eh_repo(s.pasta_estudos):
            subprocess.Popen(
                [sys.executable, "-m", "waytempo", "--enviar"],
                cwd=str(RAIZ_APP),
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return False
