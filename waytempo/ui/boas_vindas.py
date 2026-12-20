from __future__ import annotations

from gettext import gettext as _
from gettext import ngettext

from gi.repository import Adw, Gtk

from ..core import datas
from ..integracoes import agenda, git_estudos
from ..integracoes.processo import tem
from .comum import botao, hbox, modo_jogo, rotulo, vbox


def texto_rota(curriculo, proximo: str, jogo: bool = True) -> str:
    fases = curriculo.fases
    if not fases:
        inicio = ""
    elif len(fases) == 1:
        inicio = _("A rota tem uma fase: {nome}.").format(nome=fases[0].curto or fases[0].nome)
    else:
        inicio = ngettext(
            "São {n} fase, de {primeira} até {ultima}.", "São {n} fases, de {primeira} até {ultima}.", len(fases)
        ).format(
            n=len(fases),
            primeira=fases[0].curto or fases[0].nome,
            ultima=fases[-1].curto or fases[-1].nome,
        )
    if any(f.chefao for f in fases):
        inicio += " " + (
            _("Uma fase pode terminar num projeto seu, o chefão.")
            if jogo
            else _("Uma fase pode terminar num projeto seu.")
        )
    return (inicio + "\n\n" if inicio else "") + _(
        "Você não precisa decidir o que estudar: o Início sempre mostra a sua prioridade, "
        "o próximo tópico da trilha na ordem certa. Agora é: {proximo}."
    ).format(proximo=proximo)


def texto_escala(perfil, metas: dict[str, int], jogo: bool = True) -> str:
    efetivas = [(t, metas.get(t.id, t.meta)) for t in perfil.tipos]
    lista = ", ".join(f"{t.nome.lower()} {m}" for t, m in efetivas if m > 0)
    partes = [_("Cada dia tem uma meta em minutos: {lista}.").format(lista=lista) if lista else ""]
    for t in perfil.tipos:
        if t.hachura:
            partes.append(
                _("{tipo} nunca bloqueia: se o dia for tranquilo, tudo o que você estudar conta.").format(tipo=t.nome)
            )
    partes.append(
        _("Se um dia não render, a semana compensa. As moedas compram dias livres quando precisar.")
        if jogo
        else _("Se um dia não render, a semana compensa. Na Agenda dá para tirar um dia livre quando precisar.")
    )
    return "\n\n".join(p for p in partes if p)


def texto_como_estudar(jogo: bool = True) -> str:
    if jogo:
        return _(
            "1. Clique em Continuar: abre a aula no navegador e liga o timer.\n"
            "2. Anote no tópico o que aprendeu (5 linhas suas valem XP).\n"
            "3. Faça o exercício e marque como feito.\n"
            "4. Clique em Concluir tópico. O próximo passo avança sozinho.\n\n"
            "Uma vez por dia, passe na Revisão para os cartões que vencerem."
        )
    return _(
        "1. Clique em Continuar: abre a aula no navegador e liga o timer.\n"
        "2. Anote no tópico o que aprendeu.\n"
        "3. Faça o exercício e marque como feito.\n"
        "4. Clique em Concluir tópico. O próximo passo avança sozinho.\n\n"
        "Uma vez por dia, passe na Revisão para os cartões que vencerem."
    )


class BoasVindas(Adw.Dialog):
    def __init__(self, janela):
        super().__init__(title=_("Como usar o Waytempo"), content_width=600, content_height=560)
        self.janela = janela
        self.servico = janela.servico
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        self.carrossel = Adw.Carousel(vexpand=True, allow_scroll_wheel=False)
        s = self.servico
        t = s.estado.proximo()
        proximo = t.titulo if t else _("a trilha está completa")
        jogo = modo_jogo(s)
        paginas = [
            (_("Uma trilha, um passo por vez"), texto_rota(s.curriculo, proximo, jogo)),
            (_("A meta segue a sua escala"), texto_escala(s.perfil, s.metas_tipo(), jogo)),
            (_("Como estudar"), texto_como_estudar(jogo)),
        ]
        for titulo, texto in paginas:
            self.carrossel.append(self._pagina(titulo, texto))
        self.carrossel.append(self._ultima())
        corpo = vbox(10, margin_bottom=18)
        corpo.append(self.carrossel)
        corpo.append(Adw.CarouselIndicatorDots(carousel=self.carrossel))
        nav = hbox(8, margin_start=24, margin_end=24)
        self.voltar = botao(_("Voltar"), ao_clicar=lambda: self._ir(-1))
        nav.append(self.voltar)
        nav.append(Gtk.Box(hexpand=True))
        self.avancar = botao(_("Próximo"), "suggested-action", "pill", ao_clicar=lambda: self._ir(1))
        nav.append(self.avancar)
        corpo.append(nav)
        tv.set_content(corpo)
        self.set_child(tv)
        self.carrossel.connect("page-changed", lambda *_: self._botoes())
        self._botoes()

    def _pagina(self, titulo: str, texto: str) -> Gtk.Widget:
        p = vbox(16, margin_start=40, margin_end=40, margin_top=24, valign=Gtk.Align.CENTER, hexpand=True)
        no = Gtk.Box(halign=Gtk.Align.START)
        no.add_css_class("no-waytempo")
        p.append(no)
        p.append(rotulo(titulo, "titulo-dia", wrap=True))
        p.append(rotulo(texto, wrap=True))
        return p

    def _ultima(self) -> Gtk.Widget:
        p = vbox(14, margin_start=40, margin_end=40, margin_top=24, valign=Gtk.Align.CENTER, hexpand=True)
        p.append(rotulo(_("Quando você começa?"), "titulo-dia"))
        p.append(
            rotulo(
                _("Antes desta data os dias não têm meta, e a sequência começa a contar a partir dela."),
                "sutil",
                wrap=True,
            )
        )
        g = Adw.PreferencesGroup()
        self.inicio = Adw.EntryRow(
            title=_("Início da trilha ({formato})").format(formato=datas.formato()),
            text=datas.br(self.servico.config.inicio),
        )
        g.add(self.inicio)
        r = Adw.ActionRow(
            use_markup=False, title=_("Agenda"), subtitle=_("Opcional: lê exceções da escala de uma agenda iCal")
        )
        b = botao(_("Configurar"), "flat", ao_clicar=self.janela.configurar_agenda)
        b.set_valign(Gtk.Align.CENTER)
        r.add_suffix(b)
        g.add(r)
        p.append(g)
        return p

    def _ir(self, n: int) -> None:
        i = round(self.carrossel.get_position()) + n
        if i >= self.carrossel.get_n_pages():
            self._concluir()
            return
        if i >= 0:
            self.carrossel.scroll_to(self.carrossel.get_nth_page(i), True)

    def _botoes(self) -> None:
        i = round(self.carrossel.get_position())
        self.voltar.set_sensitive(i > 0)
        self.avancar.set_label(_("Começar") if i == self.carrossel.get_n_pages() - 1 else _("Próximo"))

    def _concluir(self) -> None:
        try:
            inicio = datas.ler(self.inicio.get_text())
        except ValueError:
            self.janela.mostrar_toast(_("Data inválida. Use {formato}.").format(formato=datas.formato()))
            return
        cfg = self.servico.config
        cfg.dados["geral"]["inicio"] = inicio.isoformat()
        cfg.dados["geral"]["boas_vindas"] = True
        cfg.salvar()
        self.servico.mudou()
        self.close()


def passos_iniciais(servico) -> list[tuple[str, bool, str]]:
    e = servico.estado
    cfg = servico.config
    passos = [
        (_("Definir quando a trilha começa"), bool(cfg["geral"].get("boas_vindas")), "boas_vindas"),
        (
            _("Ligar a agenda"),
            bool(cfg["escala"]["agenda_ativa"]) and servico.agenda_status.startswith(agenda.atualizada()),
            "agenda",
        ),
        (_("Fazer a primeira sessão de foco"), bool(e.minutos), "sessao"),
        (_("Concluir o primeiro tópico"), bool(e.concluidos), "topico"),
    ]
    if git_estudos.disponivel() and tem("gh"):
        passos.append(
            (
                _("Criar o repositório de estudos (sincroniza entre PCs)"),
                git_estudos.tem_remoto(servico.pasta_estudos),
                "repo",
            )
        )
    return passos
