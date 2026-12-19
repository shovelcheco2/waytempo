from __future__ import annotations

from gi.repository import Adw, Gtk

from ..core import datas
from ..integracoes import git_estudos
from .comum import botao, hbox, rotulo, vbox

PAGINAS = [
    (
        "Uma trilha, um passo por vez",
        "São 6 fases, de Fundamentos até Go, e cada uma termina num projeto seu (o chefão).\n\n"
        "Você não precisa decidir o que estudar: o Início sempre mostra a sua prioridade, "
        "o próximo tópico da trilha na ordem certa. Agora é: {proximo}.",
    ),
    (
        "A meta segue a sua escala",
        "Cada dia tem uma meta em minutos: posto 60, folga 120, plantão 15.\n\n"
        "Plantão nunca bloqueia: se o dia for tranquilo, tudo o que você estudar conta. "
        "Se um dia não render, a semana compensa. As moedas compram dias livres quando precisar.",
    ),
    (
        "Como estudar",
        "1. Clique em Continuar: abre a aula no navegador e liga o timer.\n"
        "2. Anote no tópico o que aprendeu (5 linhas suas valem XP).\n"
        "3. Faça o exercício e marque como feito.\n"
        "4. Clique em Concluir tópico. O próximo passo avança sozinho.\n\n"
        "Uma vez por dia, passe na Revisão para os cartões que vencerem.",
    ),
]


class BoasVindas(Adw.Dialog):
    def __init__(self, janela):
        super().__init__(title="Como usar o Waytempo", content_width=600, content_height=560)
        self.janela = janela
        self.servico = janela.servico
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        self.carrossel = Adw.Carousel(vexpand=True, allow_scroll_wheel=False)
        t = self.servico.estado.proximo()
        proximo = t.titulo if t else "a trilha está completa"
        for titulo, texto in PAGINAS:
            self.carrossel.append(self._pagina(titulo, texto.replace("{proximo}", proximo)))
        self.carrossel.append(self._ultima())
        corpo = vbox(10, margin_bottom=18)
        corpo.append(self.carrossel)
        corpo.append(Adw.CarouselIndicatorDots(carousel=self.carrossel))
        nav = hbox(8, margin_start=24, margin_end=24)
        self.voltar = botao("Voltar", ao_clicar=lambda: self._ir(-1))
        nav.append(self.voltar)
        nav.append(Gtk.Box(hexpand=True))
        self.avancar = botao("Próximo", "suggested-action", "pill", ao_clicar=lambda: self._ir(1))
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
        p.append(rotulo("Quando você começa?", "titulo-dia"))
        p.append(
            rotulo(
                "Antes desta data os dias não têm meta, e a sequência começa a contar a partir dela.",
                "sutil",
                wrap=True,
            )
        )
        g = Adw.PreferencesGroup()
        self.inicio = Adw.EntryRow(title="Início da trilha (dd/mm/aaaa)", text=datas.br(self.servico.config.inicio))
        g.add(self.inicio)
        r = Adw.ActionRow(title="Agenda do Google", subtitle="Opcional: traz trocas de plantão e viagens")
        b = botao("Configurar", "flat", ao_clicar=self.janela.configurar_agenda)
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
        self.avancar.set_label("Começar" if i == self.carrossel.get_n_pages() - 1 else "Próximo")

    def _concluir(self) -> None:
        try:
            inicio = datas.ler(self.inicio.get_text())
        except ValueError:
            self.janela.mostrar_toast("Data inválida. Use dd/mm/aaaa.")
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
    return [
        ("Definir quando a trilha começa", bool(cfg["geral"].get("boas_vindas")), "boas_vindas"),
        (
            "Ligar a agenda do Google",
            bool(cfg["escala"]["agenda_ativa"]) and servico.agenda_status.startswith("atualizada"),
            "agenda",
        ),
        ("Fazer a primeira sessão de foco", bool(e.minutos), "sessao"),
        ("Concluir o primeiro tópico", bool(e.concluidos), "topico"),
        (
            "Criar o repositório de estudos (sincroniza entre PCs)",
            git_estudos.tem_remoto(servico.pasta_estudos),
            "repo",
        ),
    ]
