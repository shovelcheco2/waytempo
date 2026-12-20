from __future__ import annotations

from datetime import date
from functools import lru_cache

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from ..config import DIR_RECURSOS

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
DIAS_CURTOS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MESES = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]
MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def data_longa(d: date) -> str:
    return f"{DIAS[d.weekday()].capitalize()}, {d.day} de {MESES[d.month - 1]}"


def data_curta(d: date) -> str:
    return f"{d.day} {MESES_CURTOS[d.month - 1]}"


def mes_ano(d: date) -> str:
    return f"{MESES[d.month - 1]} de {d.year}"


def duracao(minutos: int) -> str:
    h, m = divmod(int(minutos), 60)
    if h and m:
        return f"{h}h{m:02d}"
    if h:
        return f"{h}h"
    return f"{m} min"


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
    d.add_response("cancelar", "Cancelar")
    d.add_response("ok", acao)
    d.set_response_appearance(
        "ok", Adw.ResponseAppearance.DESTRUCTIVE if destrutivo else Adw.ResponseAppearance.SUGGESTED
    )
    d.set_default_response("ok")
    d.set_close_response("cancelar")
    d.connect("response", lambda _d, r: ao_confirmar() if r == "ok" else None)
    d.present(pai)
