from __future__ import annotations

from datetime import timedelta
from gettext import gettext as _
from gettext import ngettext

from gi.repository import Adw, Gtk

from ..core import datas
from ..i18n import N_
from .boas_vindas import passos_iniciais
from .comum import (
    botao,
    duracao,
    hbox,
    limpar,
    milhar,
    modo_jogo,
    painel,
    rolavel,
    rotulo,
    titulo_secao,
    vbox,
)
from .desenho import BarraProgresso, BarraVida
from .estudo import mmss

CLASSE_CODIGO = {"atencao": "codigo-plantao", "livre": "codigo-folga"}


def classe_codigo(escala, tid: str) -> str | None:
    t = escala.tipo(tid)
    return CLASSE_CODIGO.get(t.cor) if t else None


def nome_tipo(escala, tid: str) -> str:
    t = escala.tipo(tid)
    return t.nome if t else tid


def aviso_opcional(perfil) -> str:
    tipos = [t.nome for t in perfil.tipos if t.hachura]
    if not tipos:
        return ""
    return _("{tipos}: meta pequena e nada bloqueia, tudo o que você estudar conta.").format(tipos=", ".join(tipos))


class PaginaInicio(Gtk.Box):
    titulo = N_("Início")
    icone = "go-home-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.corpo = vbox(18)
        self.append(rolavel(self.corpo))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        hoje = s.hoje()
        dm = e.planejador.dia(hoje)
        jogo = modo_jogo(s)

        topo = hbox(24)
        esq = vbox(4, hexpand=True)
        esq.append(rotulo(datas.data_longa(hoje), "titulo-dia"))
        detalhe = nome_tipo(e.escala, dm.dia.tipo) + (f" · {dm.dia.detalhe}" if dm.dia.detalhe else "")
        if "dia_livre" in dm.itens:
            gratis = any(c.gratis and c.data == hoje for c in e.compras)
            detalhe += " · " + (_("dia livre comprado") if jogo and not gratis else _("dia livre"))
        esq.append(rotulo(detalhe, "sutil"))
        topo.append(esq)
        meta = vbox(6, valign=Gtk.Align.CENTER, width_request=260)
        linha = hbox(6, halign=Gtk.Align.END)
        if dm.meta > 0:
            linha.append(rotulo(f"{dm.feito}", "numero-grande"))
            linha.append(rotulo(_("/ {n} min").format(n=dm.meta), "numero", "sutil", valign=Gtk.Align.BASELINE))
        else:
            linha.append(
                rotulo(
                    _("{n} min").format(n=dm.feito) if dm.feito else _("Sem meta hoje"),
                    "numero-grande" if dm.feito else "secao",
                )
            )
        meta.append(linha)
        mt = BarraProgresso(dm.fracao if dm.meta else (1.0 if dm.feito else 0), "sucesso", altura=12)
        meta.append(mt)
        legenda = (
            _("meta feita")
            if dm.cumprido
            else (
                _("tudo o que vier hoje é bônus")
                if dm.meta <= 0
                else _("faltam {tempo}").format(tempo=duracao(dm.meta - dm.feito))
            )
        )
        meta.append(rotulo(legenda, "minusculo", "sucesso" if dm.cumprido else "sutil", xalign=1))
        topo.append(meta)
        self.corpo.append(topo)

        self.corpo.append(self._proximo(e, jogo))
        passos = self._passos()
        if passos:
            self.corpo.append(passos)

        tiles = hbox(12, homogeneous=True)
        seq = e.planejador.sequencia()
        t2 = painel(6)
        t2.append(rotulo(_("Sequência"), "sutil", "minusculo"))
        l = hbox(8)
        l.append(rotulo(f"{seq.atual}", "numero-grande"))
        l.append(rotulo(ngettext("dia", "dias", seq.atual), "sutil", valign=Gtk.Align.CENTER))
        t2.append(l)
        t2.append(
            rotulo(
                ngettext(
                    "{n} congelamento guardado · recorde {melhor}",
                    "{n} congelamentos guardados · recorde {melhor}",
                    seq.congelamentos,
                ).format(n=seq.congelamentos, melhor=seq.melhor),
                "minusculo",
                "sutil",
            )
        )
        if jogo:
            for t in (self._nivel(e), t2, self._moedas(e, hoje)):
                tiles.append(t)
        else:
            tiles.append(t2)
            tiles.append(self._tempo(e))
        self.corpo.append(tiles)

        self.corpo.append(self._semana(e, hoje))

        dupla = hbox(12, homogeneous=True)
        if self.servico.curriculo.fase(e.fase_atual()).chefao is not None:
            dupla.append(self._chefao(e) if jogo else self._projeto(e))
        dupla.append(self._revisao(e, jogo))
        self.corpo.append(dupla)

        self.corpo.append(self.janela.painel_ferramentas(e.fase_atual()))

    def _nivel(self, e) -> Gtk.Widget:
        xp, ini, fim = e.faixa_nivel()
        t1 = painel(6)
        t1.append(rotulo(_("Nível"), "sutil", "minusculo"))
        l = hbox(8)
        l.append(rotulo(str(e.nivel), "numero-grande", "atencao"))
        l.append(
            rotulo(
                _("{xp} / {fim} XP").format(xp=milhar(xp), fim=milhar(fim)), "numero", "sutil", valign=Gtk.Align.CENTER
            )
        )
        t1.append(l)
        t1.append(BarraProgresso((xp - ini) / max(1, fim - ini), "atencao", altura=8))
        return t1

    def _tempo(self, e) -> Gtk.Widget:
        t = painel(6)
        t.append(rotulo(_("Tempo de foco"), "sutil", "minusculo"))
        t.append(rotulo(duracao(sum(e.minutos.values())), "numero-grande"))
        dias = sum(1 for v in e.minutos.values() if v)
        t.append(
            rotulo(ngettext("{n} dia com estudo", "{n} dias com estudo", dias).format(n=dias), "minusculo", "sutil")
        )
        return t

    def _moedas(self, e, hoje) -> Gtk.Widget:
        t3 = painel(6)
        t3.append(rotulo(_("Moedas"), "sutil", "minusculo"))
        l = hbox(8)
        l.append(rotulo(str(e.moedas), "numero-grande", "sucesso"))
        hachurado = next(
            (
                dm
                for dm in (e.planejador.dia(hoje + timedelta(days=i)) for i in range(14))
                if dm.hachurado and dm.meta > 0
            ),
            None,
        )
        if hachurado:
            dica = _("liberar o dia de {tipo} de {dia} custa {preco}").format(
                tipo=nome_tipo(e.escala, hachurado.dia.tipo).lower(),
                dia=datas.dias_curtos()[hachurado.data.weekday()],
                preco=e.planejador.preco("dia_livre", hachurado.data),
            )
            l.append(rotulo(dica, "sutil", "minusculo", valign=Gtk.Align.CENTER))
        t3.append(l)
        t3.append(botao(_("Abrir loja"), "flat", "minusculo", ao_clicar=lambda: self.janela.ir("loja")))
        return t3

    def _proximo(self, e, jogo: bool = True) -> Gtk.Widget:
        t = e.proximo()
        p = painel(10)
        if t is None:
            p.append(rotulo(_("Trilha completa"), "secao"))
            fim = (
                _("Todos os tópicos foram concluídos. Os chefões que faltam estão na Trilha.")
                if jogo
                else _("Todos os tópicos foram concluídos. Os projetos de fase que faltam estão na Trilha.")
            )
            p.append(rotulo(fim, "sutil", wrap=True))
            return p
        fase = self.servico.curriculo.fase(t.fase)
        trilha = next(tr for tr in fase.trilhas if tr.id == t.trilha)
        cab = hbox(8)
        cab.append(rotulo(_("Sua prioridade agora"), "secao", hexpand=True))
        cab.append(rotulo(_("o próximo tópico da trilha, na ordem; concluir libera o seguinte"), "minusculo", "sutil"))
        p.append(cab)
        linha = hbox(14)
        no = Gtk.Box(valign=Gtk.Align.CENTER)
        no.add_css_class("no-waytempo")
        linha.append(no)
        txt = vbox(2, hexpand=True)
        txt.append(rotulo(_("Fase {n} · {trilha}").format(n=fase.id, trilha=trilha.nome), "destaque", "minusculo"))
        txt.append(rotulo(t.titulo, "secao", wrap=True))
        pos = e.posicoes.get(t.id, {})
        parou = ""
        if pos.get("video"):
            v = next((x for x in t.videos if x.yt == pos["video"]), None)
            seg = pos["videos"].get(pos["video"], 0)
            if v and seg >= 30:
                parou = _("Parou em {posicao} · {video}").format(posicao=mmss(seg), video=v.titulo)
        elif pos.get("texto"):
            parou = _("Parou em: {texto}").format(texto=pos["texto"])
        if parou:
            txt.append(rotulo(parou, "sucesso", "numero", wrap=True))
        elif t.resumo:
            txt.append(rotulo(t.resumo, "sutil", wrap=True))
        linha.append(txt)
        acoes = vbox(6, valign=Gtk.Align.CENTER)
        b = botao(
            _("Retomar") if parou else _("Continuar"),
            "suggested-action",
            "pill",
            ao_clicar=lambda: self.janela.comecar_sessao(t.id),
        )
        b.set_tooltip_text(_("Abre a tela Estudando, no ponto em que você parou, e começa o timer"))
        acoes.append(b)
        acoes.append(botao(_("Ver tópico"), "flat", ao_clicar=lambda: self.janela.abrir_topico(t.id)))
        linha.append(acoes)
        p.append(linha)
        depois = [x for x in e.proximos(5) if x.id != t.id][:3]
        if depois:
            p.append(Gtk.Separator(margin_top=4))
            cab2 = hbox(8)
            cab2.append(rotulo(_("Depois"), "minusculo", "sutil", hexpand=True))
            cab2.append(
                botao(
                    _("Ver roteiro da fase"),
                    "flat",
                    "minusculo",
                    ao_clicar=lambda: self.janela.ir("trilha", fase=t.fase, modo="roteiro"),
                )
            )
            p.append(cab2)
            for i, x in enumerate(depois, 2):
                b = Gtk.Button()
                b.add_css_class("flat")
                h = hbox(12)
                h.append(rotulo(f"{i}", "numero", "sutil", width_chars=2))
                tr = next(tt for tt in self.servico.curriculo.fase(x.fase).trilhas if tt.id == x.trilha)
                h.append(rotulo(tr.nome, "etiqueta"))
                h.append(rotulo(x.titulo, hexpand=True, ellipsize=3))
                h.append(rotulo(_("{h}h").format(h=f"{x.horas:g}"), "numero", "minusculo", "sutil"))
                b.set_child(h)
                b.connect("clicked", lambda *_, tid=x.id: self.janela.abrir_topico(tid))
                p.append(b)
        return p

    def _passos(self) -> Gtk.Widget | None:
        cfg = self.servico.config
        if cfg["geral"].get("esconder_passos"):
            return None
        passos = passos_iniciais(self.servico)
        feitos = sum(1 for _, ok, _ in passos if ok)
        if feitos == len(passos):
            return None
        p = painel(8)
        esconder = botao(
            _("Esconder"),
            "flat",
            "minusculo",
            ao_clicar=lambda: (cfg.definir("geral", "esconder_passos", True), self.atualizar()),
        )
        p.append(titulo_secao(_("Comece por aqui · {n} de {total}").format(n=feitos, total=len(passos)), esconder))
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lista.add_css_class("boxed-list")
        acoes = {
            "boas_vindas": (_("Como usar"), self.janela.como_usar),
            "agenda": (_("Configurar"), self.janela.configurar_agenda),
            "sessao": (_("Começar"), lambda: self.janela.comecar_sessao()),
            "topico": (
                _("Abrir tópico"),
                lambda: (
                    self.janela.abrir_topico(self.servico.estado.proximo().id)
                    if self.servico.estado.proximo()
                    else None
                ),
            ),
            "repo": (_("Preferências"), self.janela.preferencias),
        }
        for titulo, ok, chave in passos:
            row = Adw.ActionRow(use_markup=False, title=titulo)
            icone = Gtk.Image(icon_name="object-select-symbolic" if ok else "radio-symbolic")
            if ok:
                icone.add_css_class("sucesso")
                row.add_css_class("dim-label")
            row.add_prefix(icone)
            if not ok:
                nome, f = acoes[chave]
                b = botao(nome, "flat", ao_clicar=f)
                b.set_valign(Gtk.Align.CENTER)
                row.add_suffix(b)
            lista.append(row)
        p.append(lista)
        return p

    def _semana(self, e, hoje) -> Gtk.Widget:
        sem = e.planejador.semana(hoje)
        p = painel(12)
        texto = _("{feito} de {meta}").format(feito=duracao(sem.feito), meta=duracao(sem.meta))
        hachurado = next((t for t in e.escala.perfil.tipos if t.hachura), None)
        if hachurado:
            n = sem.dias_hachurados
            texto += " · " + ngettext("{n} dia de {tipo}", "{n} dias de {tipo}", n).format(
                n=n, tipo=hachurado.nome.lower()
            )
        resumo = rotulo(texto, "numero", "sutil")
        p.append(titulo_secao(_("Esta semana"), resumo))
        grade = hbox(0, "semana-grade", homogeneous=True)
        for i, dm in enumerate(sem.dias):
            col = vbox(4, "dia-coluna")
            if i == 6:
                col.add_css_class("ultimo")
            if dm.hachurado:
                col.add_css_class("plantao")
            if dm.data == hoje:
                col.add_css_class("hoje")
            cab = hbox(4)
            cab.append(
                rotulo(datas.dias_curtos()[dm.data.weekday()], "minusculo", "destaque" if dm.data == hoje else "sutil")
            )
            cab.append(rotulo(str(dm.data.day), "minusculo", "numero", "sutil", hexpand=True, xalign=1))
            col.append(cab)
            cod = rotulo(dm.dia.codigo, "codigo-dia")
            if dm.status == "cumprido":
                cod.add_css_class("risco")
            elif classe := classe_codigo(e.escala, dm.dia.tipo):
                cod.add_css_class(classe)
            cod.set_halign(Gtk.Align.START)
            cod.set_tooltip_text(dm.dia.detalhe or nome_tipo(e.escala, dm.dia.tipo))
            col.append(cod)
            if dm.meta > 0:
                txt = f"{dm.feito}/{dm.meta}"
            elif "dia_livre" in dm.itens:
                txt = _("livre")
            else:
                txt = f"{dm.feito}" if dm.feito else "—"
            col.append(rotulo(txt, "numero", "minusculo", "sutil"))
            if dm.status not in ("cumprido",) and dm.meta > 0 and dm.feito > 0:
                col.append(BarraProgresso(dm.fracao, "sucesso", altura=6))
            if dm.status == "congelado":
                col.append(rotulo(_("congelado"), "minusculo", "destaque"))
            grade.append(col)
        p.append(grade)
        rod = hbox(8)
        rod.append(rotulo(aviso_opcional(e.escala.perfil), "minusculo", "sutil", hexpand=True, wrap=True))
        rod.append(botao(_("Planejar semana"), "flat", ao_clicar=lambda: self.janela.ir("agenda")))
        p.append(rod)
        return p

    def _chefao(self, e) -> Gtk.Widget:
        fid = e.fase_atual()
        fase = self.servico.curriculo.fase(fid)
        p = painel(8)
        p.append(rotulo(_("Chefão da Fase {n}").format(n=fid), "sutil", "minusculo"))
        p.append(rotulo(fase.chefao.nome, "secao", wrap=True))
        feitos = e.requisitos.get(fid, set())
        if not e.chefao_acordado(fid):
            p.append(rotulo(_("Dormindo. Acorda quando a fase anterior chegar a 80%."), "sutil", wrap=True))
        else:
            vida = e.vida_chefao(fid)
            p.append(BarraVida(vida))
            p.append(
                rotulo(
                    _("vida {pct}% · {n} de {total} requisitos").format(
                        pct=round(vida * 100), n=len(feitos), total=len(fase.chefao.requisitos)
                    ),
                    "numero",
                    "minusculo",
                    "sutil",
                )
            )
        p.append(botao(_("Ver requisitos"), "flat", ao_clicar=lambda: self.janela.ir("trilha", fase=fid)))
        return p

    def _projeto(self, e) -> Gtk.Widget:
        fid = e.fase_atual()
        fase = self.servico.curriculo.fase(fid)
        reqs = fase.chefao.requisitos
        feitos = e.requisitos.get(fid, set())
        p = painel(8)
        p.append(rotulo(_("Projeto da Fase {n}").format(n=fid), "sutil", "minusculo"))
        p.append(rotulo(fase.chefao.nome, "secao", wrap=True))
        n = sum(1 for r in reqs if r.id in feitos)
        p.append(BarraProgresso(n / len(reqs) if reqs else 0, "sucesso", altura=8))
        p.append(rotulo(_("{n} de {total} requisitos").format(n=n, total=len(reqs)), "numero", "minusculo", "sutil"))
        for r in reqs[:5]:
            h = hbox(8)
            icone = Gtk.Image(icon_name="object-select-symbolic" if r.id in feitos else "radio-symbolic")
            if r.id in feitos:
                icone.add_css_class("sucesso")
            h.append(icone)
            h.append(rotulo(r.titulo, "minusculo", "sutil" if r.id in feitos else "", hexpand=True, ellipsize=3))
            p.append(h)
        p.append(botao(_("Ver requisitos"), "flat", ao_clicar=lambda: self.janela.ir("trilha", fase=fid)))
        return p

    def _revisao(self, e, jogo: bool = True) -> Gtk.Widget:
        pend = len(e.baralho.pendentes(e.agora))
        p = painel(8)
        p.append(rotulo(_("Revisão espaçada"), "sutil", "minusculo"))
        linha = hbox(8)
        linha.append(rotulo(str(pend), "numero-grande", "destaque" if pend else "sutil"))
        linha.append(rotulo(ngettext("cartão para hoje", "cartões para hoje", pend), "sutil", valign=Gtk.Align.CENTER))
        p.append(linha)
        total = len(e.baralho.cartoes)
        texto = (
            _("{n} no baralho · zerar as revisões do dia rende XP").format(n=total)
            if jogo
            else _("{n} no baralho").format(n=total)
        )
        p.append(rotulo(texto, "minusculo", "sutil", wrap=True))
        p.append(
            botao(
                _("Revisar agora") if pend else _("Criar cartão"), "flat", ao_clicar=lambda: self.janela.ir("revisao")
            )
        )
        return p
