from __future__ import annotations

import math
import random
from datetime import date, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Graphene, Gsk, Gtk, Pango

from .tema import paleta, rgba


class Pincel:

    def __init__(self, widget: Gtk.Widget, snapshot: Gtk.Snapshot):
        self.widget = widget
        self.snap = snapshot
        self.cor = Gdk.RGBA()
        self.largura = 1.0
        self.traco: list[float] = []
        self.ponta = Gsk.LineCap.BUTT
        self._b = Gsk.PathBuilder.new()
        self._vazio = True
        self._recortes: list[int] = []

    def set_source_rgba(self, r, g, b, a=1.0):
        self.cor = Gdk.RGBA(red=r, green=g, blue=b, alpha=a)

    def set_line_width(self, w):
        self.largura = w

    def set_dash(self, d):
        self.traco = list(d)

    def set_line_cap(self, c):
        self.ponta = Gsk.LineCap.ROUND if c == 1 else Gsk.LineCap.BUTT

    def new_sub_path(self):
        self._sub = True

    def move_to(self, x, y):
        self._b.move_to(x, y)
        self._vazio = False
        self._sub = False

    def line_to(self, x, y):
        if self._vazio or getattr(self, "_sub", False):
            self.move_to(x, y)
        else:
            self._b.line_to(x, y)

    def close_path(self):
        self._b.close()

    def rectangle(self, x, y, w, h):
        self._b.add_rect(Graphene.Rect().init(x, y, w, h))
        self._vazio = False

    def arc(self, cx, cy, r, a1, a2):
        if a2 < a1:
            a2 += 2 * math.pi
        n = max(6, int(abs(a2 - a1) * max(r, 4) / 3))
        for i in range(n + 1):
            a = a1 + (a2 - a1) * i / n
            self.line_to(cx + r * math.cos(a), cy + r * math.sin(a))

    def _caminho(self):
        cam = self._b.to_path()
        self._b = Gsk.PathBuilder.new()
        self._vazio = True
        return cam

    def fill(self):
        if not self._vazio:
            self.snap.append_fill(self._caminho(), Gsk.FillRule.WINDING, self.cor)

    def stroke(self):
        if self._vazio:
            return
        st = Gsk.Stroke.new(self.largura)
        st.set_line_cap(self.ponta)
        if self.traco:
            st.set_dash(self.traco)
        self.snap.append_stroke(self._caminho(), st, self.cor)

    def save(self):
        self._recortes.append(0)

    def clip(self):
        self.snap.push_fill(self._caminho(), Gsk.FillRule.WINDING)
        self._recortes[-1] += 1

    def restore(self):
        for _ in range(self._recortes.pop() if self._recortes else 0):
            self.snap.pop()

    def texto(self, s, x, y, cor, tam=11.0, alinhar="esq", mono=True, negrito=False):
        lay = self.widget.create_pango_layout(s)
        fd = Pango.FontDescription.from_string(("Ubuntu Sans Mono" if mono else "Ubuntu Sans") + (" Bold" if negrito else ""))
        fd.set_absolute_size(tam * Pango.SCALE)
        lay.set_font_description(fd)
        w, _h = lay.get_pixel_size()
        base = lay.get_baseline() / Pango.SCALE
        if alinhar == "centro":
            x -= w / 2
        elif alinhar == "dir":
            x -= w
        self.snap.save()
        self.snap.translate(Graphene.Point().init(x, y - base))
        self.snap.append_layout(lay, Gdk.RGBA(red=cor[0], green=cor[1], blue=cor[2], alpha=cor[3]))
        self.snap.restore()


class Tela(Gtk.Widget):
    def __init__(self):
        super().__init__()
        self._larg = 0
        self._alt = 0

    def set_content_height(self, h):
        self._alt = h
        self.queue_resize()

    def set_content_width(self, w):
        self._larg = w
        self.queue_resize()

    def do_measure(self, orientacao, _para):
        v = self._larg if orientacao == Gtk.Orientation.HORIZONTAL else self._alt
        return v, v, -1, -1

    def do_snapshot(self, snapshot):
        w, h = self.get_width(), self.get_height()
        if w > 0 and h > 0:
            self._desenhar(self, Pincel(self, snapshot), w, h)


def _ao_mudar_tema(area: Gtk.Widget) -> None:
    Adw.StyleManager.get_default().connect("notify::dark", lambda *_: area.queue_draw())


def poligono_marcatexto(x: float, y: float, w: float, h: float, semente: int) -> list[tuple[float, float]]:
    r = random.Random(semente)
    inc = h * 0.18
    return [
        (x + r.uniform(0, 3), y + inc + r.uniform(-1, 1.5)),
        (x + w * 0.5, y + inc * 0.5 + r.uniform(-1, 1)),
        (x + w - r.uniform(0, 2), y + r.uniform(0, 2)),
        (x + w + r.uniform(0, 3), y + h * 0.5),
        (x + w - r.uniform(0, 3), y + h - inc + r.uniform(-1, 1)),
        (x + w * 0.5, y + h - inc * 0.4 + r.uniform(-1, 1)),
        (x + r.uniform(0, 2), y + h + r.uniform(-1.5, 0.5)),
        (x - r.uniform(0, 2), y + h * 0.55),
    ]


def pintar_marcatexto(cr, x, y, w, h, cor: str, semente: int, alfa: float = 1.0) -> None:
    if w <= 1:
        return
    pts = poligono_marcatexto(x, y, w, h, semente)
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()
    cr.set_source_rgba(*rgba(cor, alfa))
    cr.fill()


class Marcatexto(Tela):

    def __init__(self, fracao: float = 0.0, cor: str = "lima", semente: int = 1, altura: int = 10):
        super().__init__()
        self.fracao = fracao
        self.cor = cor
        self.semente = semente
        self.set_content_height(altura)
        self.set_hexpand(True)
        _ao_mudar_tema(self)

    def definir(self, fracao: float) -> None:
        self.fracao = max(0.0, min(1.0, fracao))
        self.queue_draw()

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        cr.set_source_rgba(*rgba(p["texto"], 0.08))
        cr.rectangle(0, h * 0.35, w, h * 0.3)
        cr.fill()
        if self.fracao > 0:
            pintar_marcatexto(cr, 0, 0, w * self.fracao, h, p[self.cor], self.semente, 0.95 if self.fracao >= 1 else 0.75)


class BarraVida(Tela):
    def __init__(self, fracao: float = 1.0):
        super().__init__()
        self.fracao = fracao
        self.set_content_height(12)
        self.set_hexpand(True)
        _ao_mudar_tema(self)

    def definir(self, fracao: float) -> None:
        self.fracao = fracao
        self.queue_draw()

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        _ret_arred(cr, 0, 0, w, h, h / 2)
        cr.set_source_rgba(*rgba(p["texto"], 0.08))
        cr.fill()
        if self.fracao > 0:
            _ret_arred(cr, 0, 0, max(h, w * self.fracao), h, h / 2)
            cr.set_source_rgba(*rgba(p["magenta"]))
            cr.fill()
        cr.set_source_rgba(*rgba(p["cartao"], 0.9))
        cr.set_line_width(2)
        for i in range(1, 10):
            x = round(w * i / 10) + 0.5
            cr.move_to(x, 0)
            cr.line_to(x, h)
        cr.stroke()


class Anel(Tela):
    def __init__(self, tamanho: int = 280):
        super().__init__()
        self.fracao = 0.0
        self.cor = "ciano"
        self.set_content_width(tamanho)
        self.set_content_height(tamanho)
        _ao_mudar_tema(self)

    def definir(self, fracao: float, cor: str) -> None:
        self.fracao, self.cor = fracao, cor
        self.queue_draw()

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        r = min(w, h) / 2 - 10
        cx, cy = w / 2, h / 2
        cr.set_line_width(6)
        cr.set_source_rgba(*rgba(p["texto"], 0.08))
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        if self.fracao > 0:
            ini = -math.pi / 2
            fim = ini + 2 * math.pi * min(1, self.fracao)
            cr.set_line_cap(1)
            cr.set_source_rgba(*rgba(p[self.cor], 0.25))
            cr.set_line_width(14)
            cr.arc(cx, cy, r, ini, fim)
            cr.stroke()
            cr.set_source_rgba(*rgba(p[self.cor]))
            cr.set_line_width(6)
            cr.arc(cx, cy, r, ini, fim)
            cr.stroke()


def _ret_arred(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _barra_topo_arred(cr, x, y, w, h, r):
    r = min(r, w / 2, h)
    cr.new_sub_path()
    cr.move_to(x, y + h)
    cr.line_to(x, y + r)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.arc(x + w - r, y + r, r, 3 * math.pi / 2, 0)
    cr.line_to(x + w, y + h)
    cr.close_path()


def _texto(cr, s: str, x: float, y: float, cor, tam: float = 11, alinhar: str = "esq", mono: bool = True, negrito: bool = False):
    cr.texto(s, x, y, cor, tam, alinhar, mono, negrito)


class Barras(Tela):

    def __init__(self, altura: int = 200, cor: str = "magenta"):
        super().__init__()
        self.dados: list[tuple[str, float, str]] = []
        self.referencia: float | None = None
        self.rotulo_ref = ""
        self.destaque = -1
        self.cor = cor
        self.formato = lambda v: f"{v:.0f}"
        self.set_content_height(altura)
        self.set_hexpand(True)
        self.set_has_tooltip(True)
        self.connect("query-tooltip", self._dica)
        _ao_mudar_tema(self)
        self._geo: list[tuple[float, float]] = []

    def definir(self, dados, referencia=None, rotulo_ref="", destaque=-1):
        self.dados, self.referencia, self.rotulo_ref, self.destaque = dados, referencia, rotulo_ref, destaque
        self.queue_draw()

    def _dica(self, _w, x, _y, _k, tip):
        for i, (x0, x1) in enumerate(self._geo):
            if x0 - 3 <= x <= x1 + 3:
                rot, v, extra = self.dados[i]
                tip.set_text(f"{extra or rot}: {self.formato(v)}")
                return True
        return False

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        if not self.dados:
            return
        topo, base_rot, esq, dir_ = 18, 22, 4, 4
        ph = h - topo - base_rot
        maxv = max([v for _, v, _ in self.dados] + [self.referencia or 0, 1])
        n = len(self.dados)
        passo = (w - esq - dir_) / n
        bw = max(4, min(28, passo * 0.56))
        self._geo = []
        cr.set_source_rgba(*rgba(p["texto"], 0.12))
        cr.set_line_width(1)
        cr.move_to(esq, topo + ph + 0.5)
        cr.line_to(w - dir_, topo + ph + 0.5)
        cr.stroke()
        for i, (rot, v, _) in enumerate(self.dados):
            cx = esq + passo * i + passo / 2
            bh = ph * v / maxv
            x0 = cx - bw / 2
            self._geo.append((x0, x0 + bw))
            if bh > 0:
                _barra_topo_arred(cr, x0, topo + ph - bh, bw, bh, 4)
                alfa = 1.0 if i == self.destaque or self.destaque < 0 else 0.55
                cr.set_source_rgba(*rgba(p[self.cor], alfa))
                cr.fill()
            if i == self.destaque or i == n - 1 or (n <= 8) or i % max(1, n // 6) == 0:
                _texto(cr, rot, cx, h - 6, rgba(p["texto3"]), 10.5, "centro")
            if i == self.destaque and v > 0:
                _texto(cr, self.formato(v), cx, topo + ph - bh - 5, rgba(p["texto"]), 11, "centro", negrito=True)
        if self.referencia:
            y = topo + ph - ph * self.referencia / maxv
            cr.set_source_rgba(*rgba(p["texto2"], 0.8))
            cr.set_line_width(1.5)
            cr.set_dash([4, 4])
            cr.move_to(esq, y)
            cr.line_to(w - dir_, y)
            cr.stroke()
            cr.set_dash([])
            if self.rotulo_ref:
                _texto(cr, self.rotulo_ref, w - dir_, y - 5, rgba(p["texto2"]), 10.5, "dir")


class MapaCalor(Tela):

    CEL = 12
    GAP = 3

    def __init__(self):
        super().__init__()
        self.minutos: dict[date, int] = {}
        self.metas: dict[date, int] = {}
        self.plantao: set[date] = set()
        self.fim = date.today()
        self.semanas = 53
        self.set_content_height(7 * (self.CEL + self.GAP) + 22)
        self.set_content_width(self.semanas * (self.CEL + self.GAP) + 30)
        self.set_has_tooltip(True)
        self.connect("query-tooltip", self._dica)
        _ao_mudar_tema(self)

    def definir(self, minutos, metas, plantao, fim):
        self.minutos, self.metas, self.plantao, self.fim = minutos, metas, plantao, fim
        self.queue_draw()

    def _inicio(self) -> date:
        seg = self.fim - timedelta(days=self.fim.weekday())
        return seg - timedelta(weeks=self.semanas - 1)

    def _nivel(self, d: date) -> int:
        m = self.minutos.get(d, 0)
        if m <= 0:
            return 0
        meta = self.metas.get(d) or 60
        f = m / meta
        return 1 if f < 0.34 else 2 if f < 0.67 else 3 if f < 1 else 4

    def _dica(self, _w, x, y, _k, tip):
        col = int((x - 30) // (self.CEL + self.GAP))
        lin = int((y - 18) // (self.CEL + self.GAP))
        if not (0 <= col < self.semanas and 0 <= lin < 7):
            return False
        d = self._inicio() + timedelta(weeks=col, days=lin)
        if d > self.fim:
            return False
        m = self.minutos.get(d, 0)
        extra = " · plantão" if d in self.plantao else ""
        tip.set_text(f"{d.strftime('%d/%m/%Y')}: {m} min{extra}")
        return True

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        ini = self._inicio()
        meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
        for lin, rot in ((0, "seg"), (2, "qua"), (4, "sex")):
            _texto(cr, rot, 0, 18 + lin * (self.CEL + self.GAP) + 10, rgba(p["texto3"]), 10)
        ultimo_mes = None
        for col in range(self.semanas):
            for lin in range(7):
                d = ini + timedelta(weeks=col, days=lin)
                if d > self.fim:
                    continue
                x = 30 + col * (self.CEL + self.GAP)
                y = 18 + lin * (self.CEL + self.GAP)
                if lin == 0 and d.month != ultimo_mes:
                    ultimo_mes = d.month
                    _texto(cr, meses[d.month - 1], x, 11, rgba(p["texto3"]), 10)
                _ret_arred(cr, x, y, self.CEL, self.CEL, 2.5)
                cr.set_source_rgba(*rgba(p["calor"][self._nivel(d)]))
                cr.fill()
                if d in self.plantao:
                    cr.save()
                    _ret_arred(cr, x, y, self.CEL, self.CEL, 2.5)
                    cr.clip()
                    cr.set_source_rgba(*rgba(p["magenta"], 0.75))
                    cr.set_line_width(1.2)
                    for k in range(-self.CEL, self.CEL, 4):
                        cr.move_to(x + k, y + self.CEL)
                        cr.line_to(x + k + self.CEL, y)
                    cr.stroke()
                    cr.restore()
                if d == self.fim:
                    _ret_arred(cr, x - 1.5, y - 1.5, self.CEL + 3, self.CEL + 3, 3.5)
                    cr.set_source_rgba(*rgba(p["ciano"]))
                    cr.set_line_width(1.5)
                    cr.stroke()


class BarrasHorizontais(Tela):
    def __init__(self):
        super().__init__()
        self.dados: list[tuple[str, float, str]] = []
        self.set_hexpand(True)
        _ao_mudar_tema(self)

    def definir(self, dados):
        self.dados = dados
        self.set_content_height(max(40, len(dados) * 30))
        self.queue_draw()

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        if not self.dados:
            return
        maxv = max([v for _, v, _ in self.dados] + [1])
        rot_w, val_w = 150, 70
        for i, (rot, v, txt) in enumerate(self.dados):
            y = i * 30
            _texto(cr, rot, 0, y + 17, rgba(p["texto2"]), 12, mono=False)
            bw = (w - rot_w - val_w) * v / maxv
            _ret_arred(cr, rot_w, y + 7, w - rot_w - val_w, 14, 4)
            cr.set_source_rgba(*rgba(p["texto"], 0.06))
            cr.fill()
            if bw > 0:
                _ret_arred(cr, rot_w, y + 7, max(6, bw), 14, 4)
                cr.set_source_rgba(*rgba(p["lima"]))
                cr.fill()
            _texto(cr, txt, w, y + 18, rgba(p["texto"]), 11.5, "dir")


class Previsao(Tela):

    def __init__(self):
        super().__init__()
        self.pontos: list[tuple[date, float]] = []
        self.alvo: date | None = None
        self.prazo: date | None = None
        self.set_content_height(170)
        self.set_hexpand(True)
        _ao_mudar_tema(self)

    def definir(self, pontos, alvo, prazo=None):
        self.pontos, self.alvo, self.prazo = pontos, alvo, prazo
        self.queue_draw()

    def _desenhar(self, _a, cr, w, h):
        p = paleta()
        if not self.pontos:
            return
        ini = self.pontos[0][0]
        fim = max([self.alvo or self.pontos[-1][0], self.prazo or ini, self.pontos[-1][0] + timedelta(days=30)])
        span = max(1, (fim - ini).days)
        topo, base, esq, dir_ = 14, 28, 4, 8
        ph = h - topo - base

        def X(d):
            return esq + (w - esq - dir_) * (d - ini).days / span

        def Y(v):
            return topo + ph * (1 - v)

        cr.set_source_rgba(*rgba(p["texto"], 0.12))
        cr.set_line_width(1)
        for v in (0, 0.5, 1):
            cr.move_to(esq, Y(v) + 0.5)
            cr.line_to(w - dir_, Y(v) + 0.5)
        cr.stroke()
        _texto(cr, "100%", esq, Y(1) - 4, rgba(p["texto3"]), 10)
        cr.set_source_rgba(*rgba(p["ciano"]))
        cr.set_line_width(2)
        cr.move_to(X(self.pontos[0][0]), Y(self.pontos[0][1]))
        for d, v in self.pontos[1:]:
            cr.line_to(X(d), Y(v))
        cr.stroke()
        ud, uv = self.pontos[-1]
        if self.alvo:
            cr.set_dash([5, 4])
            cr.set_line_width(1.5)
            cr.set_source_rgba(*rgba(p["ciano"], 0.7))
            cr.move_to(X(ud), Y(uv))
            cr.line_to(X(self.alvo), Y(1))
            cr.stroke()
            cr.set_dash([])
            cr.arc(X(self.alvo), Y(1), 4, 0, 2 * math.pi)
            cr.fill()
            _texto(cr, self.alvo.strftime("%b/%Y").lower(), min(X(self.alvo), w - 60), h - 8, rgba(p["texto"]), 11, "centro", negrito=True)
        if self.prazo:
            x = X(self.prazo)
            cr.set_source_rgba(*rgba(p["magenta"], 0.8))
            cr.set_dash([2, 3])
            cr.move_to(x, topo)
            cr.line_to(x, topo + ph)
            cr.stroke()
            cr.set_dash([])
            _texto(cr, "prazo", x - 4, topo + 10, rgba(p["magenta_txt"]), 10, "dir")
        cr.set_source_rgba(*rgba(p["ciano"]))
        cr.arc(X(ud), Y(uv), 4.5, 0, 2 * math.pi)
        cr.fill()
        _texto(cr, "hoje", X(ud), h - 8, rgba(p["texto3"]), 10.5, "centro")
