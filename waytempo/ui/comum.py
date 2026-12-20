from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from functools import lru_cache
from gettext import gettext as _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from ..config import DIR_RECURSOS
from ..i18n import N_


class _Traduzidos(Sequence):
    # Traduz na leitura, não na importação: o idioma é escolhido depois que os módulos já foram carregados.
    def __init__(self, *textos: str):
        self._textos = textos

    def __getitem__(self, i):
        if isinstance(i, slice):
            return [_(t) for t in self._textos[i]]
        return _(self._textos[i])

    def __len__(self) -> int:
        return len(self._textos)


DIAS = _Traduzidos(N_("segunda"), N_("terça"), N_("quarta"), N_("quinta"), N_("sexta"), N_("sábado"), N_("domingo"))
DIAS_CURTOS = _Traduzidos(N_("seg"), N_("ter"), N_("qua"), N_("qui"), N_("sex"), N_("sáb"), N_("dom"))
MESES = _Traduzidos(
    N_("janeiro"),
    N_("fevereiro"),
    N_("março"),
    N_("abril"),
    N_("maio"),
    N_("junho"),
    N_("julho"),
    N_("agosto"),
    N_("setembro"),
    N_("outubro"),
    N_("novembro"),
    N_("dezembro"),
)
MESES_CURTOS = _Traduzidos(
    N_("jan"),
    N_("fev"),
    N_("mar"),
    N_("abr"),
    N_("mai"),
    N_("jun"),
    N_("jul"),
    N_("ago"),
    N_("set"),
    N_("out"),
    N_("nov"),
    N_("dez"),
)


def _maiuscula(s: str) -> str:
    return s[:1].upper() + s[1:]


def data_longa(d: date) -> str:
    return _("{dia_semana}, {dia} de {mes}").format(
        dia_semana=_maiuscula(DIAS[d.weekday()]), dia=d.day, mes=MESES[d.month - 1]
    )


def data_curta(d: date) -> str:
    return _("{dia} {mes}").format(dia=d.day, mes=MESES_CURTOS[d.month - 1])


def mes_ano(d: date) -> str:
    return _("{mes} de {ano}").format(mes=MESES[d.month - 1], ano=d.year)


def mes_ano_curto(d: date) -> str:
    return _("{mes}/{ano}").format(mes=MESES_CURTOS[d.month - 1], ano=d.year)


def dia_e_numero(d: date, maiuscula: bool = False) -> str:
    nome = DIAS[d.weekday()]
    return _("{dia_semana} {dia}").format(dia_semana=_maiuscula(nome) if maiuscula else nome, dia=d.day)


def duracao(minutos: int) -> str:
    h, m = divmod(int(minutos), 60)
    if h and m:
        return _("{h}h{m:02d}").format(h=h, m=m)
    if h:
        return _("{h}h").format(h=h)
    return _("{m} min").format(m=m)


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def rotulo(
    texto: str = "", *classes: str, xalign: float = 0.0, wrap: bool = False, markup: bool = False, **props
) -> Gtk.Label:
    l = Gtk.Label(xalign=xalign, **props)
    if markup:
        l.set_markup(texto)
    else:
        l.set_text(texto)
    if wrap:
        l.set_wrap(True)
        l.set_natural_wrap_mode(Gtk.NaturalWrapMode.WORD)
    for c in classes:
        if c:
            l.add_css_class(c)
    return l


def caixa(orientacao=Gtk.Orientation.VERTICAL, espaco: int = 0, *classes: str, **props) -> Gtk.Box:
    b = Gtk.Box(orientation=orientacao, spacing=espaco, **props)
    for c in classes:
        b.add_css_class(c)
    return b


def hbox(espaco: int = 0, *classes: str, **props) -> Gtk.Box:
    return caixa(Gtk.Orientation.HORIZONTAL, espaco, *classes, **props)


def vbox(espaco: int = 0, *classes: str, **props) -> Gtk.Box:
    return caixa(Gtk.Orientation.VERTICAL, espaco, *classes, **props)


def painel(espaco: int = 10) -> Gtk.Box:
    return vbox(espaco, "painel", "painel-pad")


def limpar(container: Gtk.Widget) -> None:
    filho = container.get_first_child()
    while filho:
        prox = filho.get_next_sibling()
        if isinstance(container, Gtk.Box):
            container.remove(filho)
        elif isinstance(container, (Gtk.ListBox, Gtk.FlowBox)):
            container.remove(filho)
        else:
            filho.unparent()
        filho = prox


def botao(texto: str, *classes: str, icone: str | None = None, ao_clicar=None, dica: str = "") -> Gtk.Button:
    if icone and texto:
        b = Gtk.Button(child=Adw.ButtonContent(label=texto, icon_name=icone, use_underline=True))
    elif icone:
        b = Gtk.Button(icon_name=icone)
    else:
        b = Gtk.Button(label=texto, use_underline=True)
    for c in classes:
        b.add_css_class(c)
    if ao_clicar:
        b.connect("clicked", lambda *_: ao_clicar())
    if dica:
        b.set_tooltip_text(dica)
    return b


def rolavel(filho: Gtk.Widget, largura_max: int = 1080) -> Gtk.ScrolledWindow:
    clamp = Adw.Clamp(maximum_size=largura_max, tightening_threshold=largura_max - 120, child=filho)
    filho.set_margin_top(20)
    filho.set_margin_bottom(28)
    filho.set_margin_start(24)
    filho.set_margin_end(24)
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    sw.set_child(clamp)
    return sw


def titulo_secao(texto: str, extra: Gtk.Widget | None = None) -> Gtk.Box:
    b = hbox(8)
    t = rotulo(texto, "secao")
    t.set_hexpand(True)
    b.append(t)
    if extra:
        b.append(extra)
    return b


@lru_cache(maxsize=256)
def _textura_svg(caminho: str, cor: str, px: int) -> Gdk.Texture:
    svg = open(caminho, encoding="utf-8").read().replace("currentColor", cor)
    svg = svg.replace('width="24" height="24"', f'width="{px}" height="{px}"', 1)
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode()))


def icone_svg(nome: str, cor: str, tamanho: int = 28) -> Gtk.Image:
    caminho = DIR_RECURSOS / "icones" / "conquistas" / f"{nome}.svg"
    if not caminho.exists():
        return Gtk.Image(icon_name="starred-symbolic", pixel_size=tamanho)
    img = Gtk.Image.new_from_paintable(_textura_svg(str(caminho), cor, tamanho * 2))
    img.set_pixel_size(tamanho)
    return img


def modo_jogo(servico) -> bool:
    return bool(servico.config["geral"].get("modo_jogo", True))


def toast(widget: Gtk.Widget, texto: str, tempo: int = 3) -> None:
    raiz = widget.get_root()
    if raiz and hasattr(raiz, "mostrar_toast"):
        raiz.mostrar_toast(texto, tempo)


def confirmar(pai: Gtk.Widget, titulo: str, corpo: str, acao: str, ao_confirmar, destrutivo: bool = False) -> None:
    d = Adw.AlertDialog(heading=titulo, body=corpo)
    d.add_response("cancelar", _("Cancelar"))
    d.add_response("ok", acao)
    d.set_response_appearance(
        "ok", Adw.ResponseAppearance.DESTRUCTIVE if destrutivo else Adw.ResponseAppearance.SUGGESTED
    )
    d.set_default_response("ok")
    d.set_close_response("cancelar")
    d.connect("response", lambda _d, r: ao_confirmar() if r == "ok" else None)
    d.present(pai)
