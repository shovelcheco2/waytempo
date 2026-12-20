from __future__ import annotations

from datetime import timedelta
from gettext import gettext as _

from gi.repository import Adw, Gtk

from ..core import regras
from ..core.conquistas import RARIDADES
from .comum import DIAS, botao, confirmar, data_curta, hbox, icone_svg, limpar, rolavel, rotulo, vbox
from .desenho import BarraProgresso
from .inicio import aviso_opcional, nome_tipo
from .tema import paleta

COR_RARIDADE = {"comum": "texto2", "rara": "destaque", "epica": "atencao", "lendaria": "sucesso"}


class PaginaConquistas(Gtk.Box):
    titulo = "Conquistas"
    icone = "starred-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.corpo = vbox(16)
        self.append(rolavel(self.corpo, 1100))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        prog, _ = s.metricas_conquistas()
        ganhas = e.conquistas
        cab = hbox(8)
        cab.append(rotulo("Conquistas", "titulo-dia", hexpand=True))
        cab.append(rotulo(f"{len(ganhas)} de {len(s.conquistas)}", "numero", "sutil"))
        self.corpo.append(cab)
        p = paleta()
        for rar, nome in RARIDADES.items():
            itens = [c for c in s.conquistas if c.raridade == rar]
            if not itens:
                continue
            self.corpo.append(rotulo(nome, "secao", f"raridade-{rar}"))
            fb = Gtk.FlowBox(
                selection_mode=Gtk.SelectionMode.NONE,
                homogeneous=True,
                max_children_per_line=4,
                min_children_per_line=2,
                row_spacing=10,
                column_spacing=10,
            )
            for c in itens:
                ok = c.id in ganhas
                card = vbox(8, "conquista")
                if not ok:
                    card.add_css_class("bloqueada")
                topo = hbox(10)
                topo.append(icone_svg(c.icone, p[COR_RARIDADE[rar]] if ok else p["texto3"], 30))
                tt = vbox(2, hexpand=True)
                tt.append(rotulo(c.nome, "secao", wrap=True))
                tt.append(
                    rotulo(
                        f"{RARIDADES[rar]}" + (f" · {data_curta(ganhas[c.id])}" if ok else ""),
                        "minusculo",
                        f"raridade-{rar}",
                    )
                )
                topo.append(tt)
                card.append(topo)
                card.append(rotulo(c.descricao, "minusculo", "sutil", wrap=True))
                if not ok:
                    card.append(BarraProgresso(prog.get(c.id, 0), "destaque", altura=6))
                fb.append(card)
            self.corpo.append(fb)


class PaginaLoja(Gtk.Box):
    titulo = "Loja"
    icone = "emoji-objects-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.corpo = vbox(16)
        self.append(rolavel(self.corpo, 860))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        p = e.planejador
        hoje = s.hoje()
        cab = hbox(8)
        cab.append(rotulo("Loja", "titulo-dia", hexpand=True))
        cab.append(rotulo(f"{e.moedas} moedas", "numero-grande", "sucesso"))
        self.corpo.append(cab)
        self.corpo.append(
            rotulo(
                "Moedas só compram tempo de estudo: folgas, metas menores e trocas de dia. "
                "Blocos de foco, exercícios, revisões, commits e semanas cumpridas rendem moedas.",
                "sutil",
                wrap=True,
            )
        )

        g = Adw.PreferencesGroup(title=_("Próximos dias"), description=aviso_opcional(e.escala.perfil))
        for i in range(14):
            d = hoje + timedelta(days=i)
            dm = p.dia(d)
            if dm.meta_base <= 0:
                continue
            titulo = f"{DIAS[d.weekday()].capitalize()} {d.day}" + (" · hoje" if i == 0 else "")
            nome = nome_tipo(e.escala, dm.dia.tipo)
            partes = [nome]
            if dm.dia.codigo.upper() != nome.upper():
                partes.append(dm.dia.codigo)
            if dm.dia.detalhe:
                partes.append(dm.dia.detalhe)
            sub = " · ".join(partes) + f" · meta {dm.meta} min"
            row = Adw.ActionRow(use_markup=False, title=titulo, subtitle=sub)
            if "dia_livre" in dm.itens:
                row.add_suffix(rotulo("livre", "sucesso", "numero"))
            else:
                for item, nome in (("meia_meta", "½ meta"), ("dia_livre", "Dia livre")):
                    erro = p.pode_comprar(item, d)
                    preco = p.preco(item, d)
                    b = botao(f"{nome} · {preco}", "pill" if item == "dia_livre" else "flat")
                    b.set_valign(Gtk.Align.CENTER)
                    b.set_sensitive(not erro and preco <= e.moedas)
                    b.set_tooltip_text(erro or ("" if preco <= e.moedas else f"Faltam {preco - e.moedas} moedas"))
                    b.connect("clicked", lambda *_, it=item, dd=d, n=nome, pr=preco: self._comprar(it, dd, n, pr))
                    row.add_suffix(b)
            g.add(row)
        self.corpo.append(g)

        regras_g = Adw.PreferencesGroup(title="Como funciona")
        for t, sub in (
            (
                "Dia livre",
                f"Custa um terço da meta do dia. Do {regras.DIAS_LIVRES_SEM_ACRESCIMO + 1}º na mesma semana em diante, +50%.",
            ),
            ("Meia meta", "Metade do preço do dia livre."),
            (
                "Trocar dia",
                f"{regras.PRECO_TROCAR_DIA} moedas: leva a meta para outro dia da mesma semana (pela Agenda).",
            ),
            (
                "Congelamento",
                f"A cada {regras.DIAS_POR_CONGELAMENTO} dias cumpridos você ganha um, até {regras.MAX_CONGELAMENTOS}. Ele protege a sequência sozinho.",
            ),
        ):
            regras_g.add(Adw.ActionRow(use_markup=False, title=t, subtitle=sub))
        self.corpo.append(regras_g)

        compras = [c for c in e.compras if not c.gratis]
        if compras:
            h = Adw.PreferencesGroup(title="Compras")
            nomes = {"dia_livre": "Dia livre", "meia_meta": "Meia meta", "trocar_dia": "Troca de dia"}
            for c in reversed(compras[-20:]):
                row = Adw.ActionRow(
                    use_markup=False,
                    title=f"{nomes.get(c.item, c.item)} · {data_curta(c.data)}"
                    + (f" → {data_curta(c.para)}" if c.para else ""),
                )
                row.add_suffix(rotulo(f"−{c.preco}", "numero", "sutil"))
                h.add(row)
            self.corpo.append(h)

    def _comprar(self, item, d, nome, preco) -> None:
        def ok():
            erro = self.servico.comprar(item, d)
            self.janela.mostrar_toast(erro or f"{nome} em {DIAS[d.weekday()]} {d.day}: −{preco} moedas")

        confirmar(
            self, f"{nome}?", f"{DIAS[d.weekday()].capitalize()}, {data_curta(d)} · {preco} moedas.", "Comprar", ok
        )
