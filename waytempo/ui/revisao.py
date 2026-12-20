from __future__ import annotations

from gettext import gettext as _
from gettext import ngettext

from gi.repository import Adw, Gtk

from ..core.revisao import ROTULOS, intervalo_legivel
from ..i18n import N_
from .comum import botao, confirmar, hbox, limpar, modo_jogo, rolavel, rotulo, titulo_secao, vbox


class PaginaRevisao(Gtk.Box):
    titulo = N_("Revisão")
    icone = "user-bookmarks-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.mostrando = False
        self.corpo = vbox(18)
        self.append(rolavel(self.corpo, 820))

    def contador(self) -> int:
        e = self.servico.estado
        return len(e.baralho.pendentes(e.agora))

    def atualizar(self) -> None:
        limpar(self.corpo)
        e = self.servico.estado
        pend = e.baralho.pendentes(e.agora)
        cab = hbox(8)
        cab.append(rotulo(_("Revisão espaçada"), "titulo-dia", hexpand=True))
        cab.append(
            botao(_("Novo cartão"), "pill", icone="list-add-symbolic", ao_clicar=lambda: self.janela.novo_cartao())
        )
        self.corpo.append(cab)
        if pend:
            c = pend[0]
            self.corpo.append(rotulo(_("{n} para hoje").format(n=len(pend)), "numero", "destaque"))
            card = vbox(14, "cartao-revisao")
            t = self.servico.curriculo.topico(c.topico)
            if t:
                card.append(rotulo(t.titulo, "minusculo", "sutil"))
            card.append(rotulo(c.frente, "cartao-frente", wrap=True, selectable=True))
            if self.mostrando:
                card.append(Gtk.Separator())
                card.append(rotulo(c.verso, "cartao-verso", wrap=True, selectable=True))
                prev = e.baralho.previsao(c.id, e.agora)
                notas = hbox(8, homogeneous=True)
                for nota in ("de_novo", "dificil", "bom", "facil"):
                    b = Gtk.Button()
                    inner = vbox(2)
                    inner.append(rotulo(_(ROTULOS[nota]), xalign=0.5))
                    inner.append(
                        rotulo(intervalo_legivel(e.agora, prev[nota]), "numero", "minusculo", "sutil", xalign=0.5)
                    )
                    b.set_child(inner)
                    if nota == "bom":
                        b.add_css_class("suggested-action")
                    b.connect("clicked", lambda *_, n=nota, cid=c.id: self._responder(cid, n))
                    notas.append(b)
                card.append(notas)
            else:
                b = botao(_("Mostrar resposta"), "pill", "suggested-action", ao_clicar=self._mostrar)
                b.set_halign(Gtk.Align.CENTER)
                card.append(b)
            self.corpo.append(card)
        else:
            vazio = vbox(8, "painel", "painel-pad")
            vazio.append(
                Gtk.Image(icon_name="object-select-symbolic", pixel_size=40, margin_top=12, css_classes=["sucesso"])
            )
            vazio.append(rotulo(_("Tudo revisado"), "secao", xalign=0.5))
            desc = (
                self._proxima(e)
                if e.baralho.cartoes
                else _("Crie cartões a partir das suas anotações: selecione um trecho e use “Criar cartão da seleção”.")
            )
            vazio.append(
                rotulo(desc, "sutil", xalign=0.5, wrap=True, justify=Gtk.Justification.CENTER, margin_bottom=12)
            )
            self.corpo.append(vazio)

        if e.baralho.cartoes:
            n = len(e.baralho.cartoes)
            total = ngettext("{n} cartão", "{n} cartões", n).format(n=n)
            self.corpo.append(titulo_secao(_("Baralho"), rotulo(total, "numero", "sutil")))
            lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            lista.add_css_class("boxed-list")
            for c in sorted(e.baralho.cartoes.values(), key=lambda c: c.vence)[:200]:
                row = Adw.ActionRow(
                    use_markup=False,
                    title=c.frente[:120],
                    subtitle=_("vence em {intervalo}").format(intervalo=intervalo_legivel(e.agora, c.vence))
                    if c.vence > e.agora
                    else _("para hoje"),
                )
                row.set_title_lines(2)
                ed = Gtk.Button(icon_name="document-edit-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Editar"))
                ed.add_css_class("flat")
                ed.connect("clicked", lambda *_, cc=c: self.janela.novo_cartao(cartao=cc))
                rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Apagar"))
                rm.add_css_class("flat")
                rm.connect(
                    "clicked",
                    lambda *_, cc=c: confirmar(
                        self,
                        _("Apagar cartão?"),
                        cc.frente[:200],
                        _("Apagar"),
                        lambda: self.servico.remover_cartao(cc.id),
                        destrutivo=True,
                    ),
                )
                row.add_suffix(ed)
                row.add_suffix(rm)
                lista.append(row)
            self.corpo.append(lista)

    def _proxima(self, e) -> str:
        prox = min(c.vence for c in e.baralho.cartoes.values())
        return _("Próximo cartão em {intervalo}.").format(intervalo=intervalo_legivel(e.agora, prox))

    def _mostrar(self) -> None:
        self.mostrando = True
        self.atualizar()

    def _responder(self, cid: str, nota: str) -> None:
        self.mostrando = False
        antes = len(self.servico.estado.revisoes_zeradas)
        self.servico.revisar(cid, nota)
        if len(self.servico.estado.revisoes_zeradas) > antes:
            self.janela.mostrar_toast(
                _("Revisões do dia zeradas · +20 XP") if modo_jogo(self.servico) else _("Revisões do dia zeradas")
            )


class DialogoCartao(Adw.Dialog):
    def __init__(self, janela, frente: str = "", topico: str = "", cartao=None):
        super().__init__(title=_("Editar cartão") if cartao else _("Novo cartão"), content_width=560)
        self.janela, self.cartao, self.topico = janela, cartao, topico
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        canc = botao(_("Cancelar"), ao_clicar=self.close)
        self.ok = botao(_("Salvar"), "suggested-action", ao_clicar=self._salvar)
        hb.pack_start(canc)
        hb.pack_end(self.ok)
        tv.add_top_bar(hb)
        corpo = vbox(10, margin_top=12, margin_bottom=18, margin_start=18, margin_end=18)
        corpo.append(rotulo(_("Pergunta"), "minusculo", "sutil"))
        self.frente = self._campo(cartao.frente if cartao else frente)
        corpo.append(self.frente[0])
        corpo.append(rotulo(_("Resposta"), "minusculo", "sutil"))
        self.verso = self._campo(cartao.verso if cartao else "")
        corpo.append(self.verso[0])
        corpo.append(
            rotulo(
                _("Dica: uma ideia por cartão, com a pergunta escrita do jeito que você lembraria."),
                "minusculo",
                "sutil",
                wrap=True,
            )
        )
        tv.set_content(corpo)
        self.set_child(tv)

    def _campo(self, texto: str):
        f = Gtk.Frame()
        tv = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8, bottom_margin=8, left_margin=10, right_margin=10
        )
        tv.set_size_request(-1, 90)
        tv.get_buffer().set_text(texto)
        f.set_child(tv)
        return f, tv

    def _texto(self, campo) -> str:
        b = campo[1].get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()

    def _salvar(self) -> None:
        frente, verso = self._texto(self.frente), self._texto(self.verso)
        if not frente or not verso:
            self.janela.mostrar_toast(_("Preencha pergunta e resposta."))
            return
        s = self.janela.servico
        if self.cartao:
            s.editar_cartao(self.cartao.id, frente, verso)
        else:
            s.criar_cartao(frente, verso, self.topico)
            self.janela.mostrar_toast(_("Cartão criado. Aparece na revisão de hoje."))
        self.close()
