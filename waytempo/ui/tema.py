from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

ESCURO = {
    "fundo": "#141519", "lateral": "#1b1c21", "cartao": "#1d1e23", "inset": "#25262c", "linha": "#2b2c33",
    "texto": "#ecebe6", "texto2": "#a9a8a3", "texto3": "#7b7a76",
    "ciano": "#3be3ff", "magenta": "#ff4fa8", "lima": "#d4ff4f",
    "ciano_txt": "#3be3ff", "magenta_txt": "#ff4fa8", "lima_txt": "#d4ff4f", "sobre_lima": "#15170a", "sobre_ciano": "#041a1f",
    "calor": ["#25262c", "#3b4a1c", "#6b8a22", "#a3cf34", "#d4ff4f"],
    "vista": "#17181c", "cabecalho": "#17181c", "hachura": "rgba(255, 79, 168, 0.07)",
}
CLARO = {
    "fundo": "#f4f3ee", "lateral": "#ebeae3", "cartao": "#ffffff", "inset": "#f1f0ea", "linha": "#e2e1da",
    "texto": "#1d1e22", "texto2": "#5e5d58", "texto3": "#86857f",
    "ciano": "#4fe3ff", "magenta": "#ff5fb0", "lima": "#c8f23a",
    "ciano_txt": "#007f99", "magenta_txt": "#c8136c", "lima_txt": "#4d6a00", "sobre_lima": "#1d1e22", "sobre_ciano": "#06262e",
    "calor": ["#ecebe4", "#e3f6a8", "#c8f23a", "#8fbf1a", "#4d6a00"],
    "vista": "#f8f7f3", "cabecalho": "#f0efe9", "hachura": "rgba(200, 19, 108, 0.08)",
}

CSS_ESQUEMA = """
:root {{
  --window-bg-color: {fundo};
  --view-bg-color: {vista};
  --sidebar-bg-color: {lateral};
  --headerbar-bg-color: {cabecalho};
  --card-bg-color: {cartao};
  --dialog-bg-color: {cartao};
  --popover-bg-color: {cartao};
  --accent-bg-color: {ciano};
  --accent-fg-color: {sobre_ciano};
  --accent-color: {ciano_txt};
  --tinta-ciano: {ciano_txt};
  --tinta-magenta: {magenta_txt};
  --tinta-lima: {lima_txt};
  --fundo-lima: {lima};
  --texto-lima: {sobre_lima};
  --hachura: {hachura};
}}
@define-color tinta_ciano {ciano};
@define-color tinta_magenta {magenta};
@define-color tinta_lima {lima};
"""

CSS = """
.mono, .numero { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-feature-settings: "tnum"; }
.numero-grande { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-size: 26px; font-weight: 700; }
.numero-gigante { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-size: 88px; font-weight: 700; letter-spacing: -2px; }
.ciano { color: var(--tinta-ciano); }
.magenta { color: var(--tinta-magenta); }
.lima { color: var(--tinta-lima); }
.titulo-dia { font-size: 20px; font-weight: 700; }
.secao { font-size: 15px; font-weight: 700; }
.sutil { color: alpha(currentColor, 0.62); }
.minusculo { font-size: 12px; }

.painel { background: var(--card-bg-color); border-radius: 12px; border: 1px solid alpha(currentColor, 0.09); }
.painel-pad { padding: 18px 20px; }
.inset { background: alpha(currentColor, 0.05); border-radius: 10px; }

.risco {
  background: linear-gradient(176deg, transparent 18%, var(--fundo-lima) 20%, var(--fundo-lima) 84%, transparent 86%);
  color: var(--texto-lima);
  border-radius: 2px 6px 3px 7px;
  padding: 0 3px;
}
.codigo-dia { font-family: "Ubuntu Sans Mono", monospace; font-size: 17px; font-weight: 700; }
.codigo-celula { font-size: 15px; }
.codigo-plantao { color: var(--tinta-magenta); }
.codigo-folga { color: var(--tinta-ciano); }
.dia-coluna { padding: 12px 12px 10px; border-right: 1px solid alpha(currentColor, 0.08); }
.dia-coluna.ultimo { border-right: none; }
.dia-coluna.plantao { background: repeating-linear-gradient(135deg, transparent 0, transparent 9px, var(--hachura) 9px, var(--hachura) 10px); }
.dia-coluna.hoje { background-color: alpha(@tinta_ciano, 0.07); box-shadow: inset 0 2px 0 var(--tinta-ciano); }
.semana-grade { border: 1px solid alpha(currentColor, 0.09); border-radius: 8px; }

.no-waytempo { min-width: 12px; min-height: 12px; border-radius: 99px; background: @tinta_ciano;
  box-shadow: 0 0 0 4px alpha(@tinta_ciano, 0.15), 0 0 16px 2px alpha(@tinta_ciano, 0.55); }
.fio-waytempo { min-height: 1px; background: linear-gradient(to right, alpha(@tinta_ciano, 0), alpha(@tinta_ciano, 0.7));
  box-shadow: 0 0 6px alpha(@tinta_ciano, 0.6); }
.botao-conectado { box-shadow: inset 0 0 0 1px alpha(@tinta_ciano, 0.6); }

.no-trilha { padding: 9px 12px; border-radius: 9px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.no-trilha.agora { border-color: var(--tinta-ciano); background-color: alpha(@tinta_ciano, 0.06); }
.no-trilha.bloqueado { opacity: 0.5; }
.no-trilha:hover { background-color: alpha(currentColor, 0.04); }
.bolinha { min-width: 12px; min-height: 12px; border-radius: 99px; border: 2px solid alpha(currentColor, 0.4); }
.bolinha.feito { background: @tinta_lima; border-color: @tinta_lima; }
.bolinha.agora { border-color: @tinta_ciano; box-shadow: 0 0 10px alpha(@tinta_ciano, 0.6); }
.bolinha.bloqueado { border-style: dashed; }
.chefao-caixa { padding: 14px 16px; border-radius: 10px; border: 1px dashed alpha(@tinta_magenta, 0.5);
  background: repeating-linear-gradient(135deg, transparent 0, transparent 9px, var(--hachura) 9px, var(--hachura) 10px); }

.etiqueta { padding: 2px 9px; border-radius: 6px; background: alpha(currentColor, 0.07); font-size: 12.5px; }
.etiqueta.ok { background: alpha(@tinta_lima, 0.25); color: var(--tinta-lima); }
.xp-ganho { font-family: "Ubuntu Sans Mono", monospace; font-weight: 700; font-size: 12px; color: var(--tinta-magenta); }

.ferramentas-faixa { padding: 10px 12px 14px; border-top: 1px solid alpha(currentColor, 0.08); }
.ferramenta { min-width: 30px; min-height: 32px; padding: 0; border-radius: 8px; }
.navegacao row { border-radius: 8px; margin: 1px 0; }
.navegacao row label.contador { font-family: "Ubuntu Sans Mono", monospace; font-weight: 700; font-size: 11px;
  padding: 1px 7px; border-radius: 99px; background: @tinta_magenta; color: #22030f; }

.conquista { padding: 14px; border-radius: 12px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.conquista.bloqueada { opacity: 0.55; }
.raridade-comum { color: alpha(currentColor, 0.7); }
.raridade-rara { color: var(--tinta-ciano); }
.raridade-epica { color: var(--tinta-magenta); }
.raridade-lendaria { color: var(--tinta-lima); }

.cartao-revisao { padding: 28px; border-radius: 14px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.cartao-frente { font-size: 20px; font-weight: 600; }
.cartao-verso { font-size: 16px; }
.timer-anel { padding: 8px; }
.subida-nivel { font-family: "Ubuntu Sans Mono", monospace; font-size: 42px; font-weight: 800; color: var(--tinta-magenta); }
"""


def paleta() -> dict:
    return ESCURO if Adw.StyleManager.get_default().get_dark() else CLARO


def rgba(hexa: str, alfa: float = 1.0) -> tuple[float, float, float, float]:
    h = hexa.lstrip("#")
    return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, alfa


_provedor: Gtk.CssProvider | None = None


def _aplicar(*_):
    global _provedor
    tela = Gdk.Display.get_default()
    if _provedor:
        Gtk.StyleContext.remove_provider_for_display(tela, _provedor)
    _provedor = Gtk.CssProvider()
    _provedor.load_from_string(CSS_ESQUEMA.format(**paleta()) + CSS)
    Gtk.StyleContext.add_provider_for_display(tela, _provedor, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def carregar() -> None:
    if _provedor:
        return
    _aplicar()
    Adw.StyleManager.get_default().connect("notify::dark", _aplicar)
