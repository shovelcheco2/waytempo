from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

ESCURO = {
    "fundo": "#20262e",
    "lateral": "#1b2027",
    "cartao": "#29313a",
    "texto": "#e4f4f1",
    "texto2": "#b0bec0",
    "texto3": "#9eabb2",
    "destaque": "#7bcfc5",
    "destaque_txt": "#7bcfc5",
    "sobre_destaque": "#20262e",
    "sucesso": "#a9d18e",
    "sucesso_txt": "#a9d18e",
    "atencao": "#e5b36d",
    "atencao_txt": "#e5b36d",
    "calor": ["#313a44", "#3b5134", "#5b7d45", "#83aa66", "#a9d18e"],
    "vista": "#1b2027",
    "cabecalho": "#20262e",
    "hachura": "rgba(229, 179, 109, 0.08)",
}
CLARO = {
    "fundo": "#f4f7f7",
    "lateral": "#e8efee",
    "cartao": "#ffffff",
    "texto": "#20262e",
    "texto2": "#414d57",
    "texto3": "#56626c",
    "destaque": "#2e7f76",
    "destaque_txt": "#28716a",
    "sobre_destaque": "#ffffff",
    "sucesso": "#4f8a2c",
    "sucesso_txt": "#3a681a",
    "atencao": "#a86c14",
    "atencao_txt": "#86560c",
    "calor": ["#e8efee", "#cde3be", "#9cc77d", "#6c9f47", "#41711f"],
    "vista": "#fafbfb",
    "cabecalho": "#eef3f2",
    "hachura": "rgba(168, 108, 20, 0.09)",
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
  --window-fg-color: {texto};
  --view-fg-color: {texto};
  --sidebar-fg-color: {texto};
  --headerbar-fg-color: {texto};
  --card-fg-color: {texto};
  --dialog-fg-color: {texto};
  --popover-fg-color: {texto};
  --accent-bg-color: {destaque};
  --accent-fg-color: {sobre_destaque};
  --accent-color: {destaque_txt};
  --tinta-sucesso: {sucesso_txt};
  --tinta-atencao: {atencao_txt};
  --hachura: {hachura};
}}
@define-color tinta_destaque {destaque};
@define-color tinta_sucesso {sucesso};
@define-color tinta_atencao {atencao};
"""

CSS = """
.mono, .numero { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-feature-settings: "tnum"; }
.numero-grande { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-size: 26px; font-weight: 700; }
.numero-gigante { font-family: "Ubuntu Sans Mono", "Adwaita Mono", monospace; font-size: 88px; font-weight: 700; letter-spacing: -2px; }
.destaque { color: var(--accent-color); }
.atencao { color: var(--tinta-atencao); }
.sucesso { color: var(--tinta-sucesso); }
.titulo-dia { font-size: 20px; font-weight: 700; }
.secao { font-size: 15px; font-weight: 700; }
.sutil { color: alpha(currentColor, 0.7); }
.minusculo { font-size: 12px; }

.painel { background: var(--card-bg-color); border-radius: 12px; border: 1px solid alpha(currentColor, 0.09); }
.painel-pad { padding: 18px 20px; }
.inset { background: alpha(currentColor, 0.05); border-radius: 10px; }

.risco { background: alpha(@tinta_sucesso, 0.16); color: var(--tinta-sucesso); border-radius: 6px; padding: 0 4px; }
.codigo-dia { font-family: "Ubuntu Sans Mono", monospace; font-size: 17px; font-weight: 700; }
.codigo-celula { font-size: 15px; }
.codigo-plantao { color: var(--tinta-atencao); }
.codigo-folga { color: var(--accent-color); }
.dia-coluna { padding: 12px 12px 10px; border-right: 1px solid alpha(currentColor, 0.08); }
.dia-coluna.ultimo { border-right: none; }
.dia-coluna.plantao { background: repeating-linear-gradient(135deg, transparent 0, transparent 9px, var(--hachura) 9px, var(--hachura) 10px); }
.dia-coluna.hoje { background-color: alpha(@tinta_destaque, 0.07); box-shadow: inset 0 2px 0 @tinta_destaque; }
.dia-coluna.selecionado { background-color: color-mix(in srgb, var(--accent-bg-color) 16%, transparent); box-shadow: inset 0 0 0 2px var(--accent-bg-color); }
.amostra-tipo { min-width: 14px; min-height: 14px; border-radius: 4px; border: 1px solid alpha(currentColor, 0.3); }
.amostra-tipo.codigo-plantao { background-color: alpha(@tinta_atencao, 0.45); }
.amostra-tipo.codigo-folga { background-color: alpha(@tinta_destaque, 0.5); }
.amostra-tipo.hachura { background-image: repeating-linear-gradient(135deg, transparent 0, transparent 3px, alpha(@tinta_atencao, 0.8) 3px, alpha(@tinta_atencao, 0.8) 4px); }
.semana-grade { border: 1px solid alpha(currentColor, 0.09); border-radius: 8px; }

.no-waytempo { min-width: 10px; min-height: 10px; border-radius: 99px; background: @tinta_destaque;
  box-shadow: 0 0 0 4px alpha(@tinta_destaque, 0.18); }

.no-trilha { padding: 9px 12px; border-radius: 9px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.no-trilha.agora { border-color: @tinta_destaque; background-color: alpha(@tinta_destaque, 0.06); }
.no-trilha.bloqueado { opacity: 0.5; }
.no-trilha:hover { background-color: alpha(currentColor, 0.04); }
.bolinha { min-width: 12px; min-height: 12px; border-radius: 99px; border: 2px solid alpha(currentColor, 0.4); }
.bolinha.feito { background: @tinta_sucesso; border-color: @tinta_sucesso; }
.bolinha.agora { border-color: @tinta_destaque; }
.bolinha.bloqueado { border-style: dashed; }
.chefao-caixa { padding: 14px 16px; border-radius: 10px; border: 1px dashed alpha(@tinta_atencao, 0.5);
  background: repeating-linear-gradient(135deg, transparent 0, transparent 9px, var(--hachura) 9px, var(--hachura) 10px); }

.etiqueta { padding: 2px 9px; border-radius: 6px; background: alpha(currentColor, 0.07); font-size: 12.5px; }
.etiqueta.ok { background: alpha(@tinta_sucesso, 0.16); color: var(--tinta-sucesso); }
.xp-ganho { font-family: "Ubuntu Sans Mono", monospace; font-weight: 700; font-size: 12px; color: var(--tinta-atencao); }

.ferramentas-faixa { padding: 10px 12px 14px; border-top: 1px solid alpha(currentColor, 0.08); }
.ferramenta { min-width: 30px; min-height: 32px; padding: 0; border-radius: 8px; }
.navegacao row { border-radius: 8px; margin: 1px 0; }
.navegacao row label.contador { font-family: "Ubuntu Sans Mono", monospace; font-weight: 700; font-size: 11px;
  padding: 1px 7px; border-radius: 99px; background: var(--accent-bg-color); color: var(--accent-fg-color); }

.conquista { padding: 14px; border-radius: 12px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.conquista.bloqueada { opacity: 0.55; }
.raridade-comum { color: alpha(currentColor, 0.7); }
.raridade-rara { color: var(--accent-color); }
.raridade-epica { color: var(--tinta-atencao); }
.raridade-lendaria { color: var(--tinta-sucesso); }

.cartao-revisao { padding: 28px; border-radius: 14px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, 0.09); }
.cartao-frente { font-size: 20px; font-weight: 600; }
.cartao-verso { font-size: 16px; }
.timer-anel { padding: 8px; }
.subida-nivel { font-family: "Ubuntu Sans Mono", monospace; font-size: 42px; font-weight: 800; color: var(--tinta-atencao); }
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
