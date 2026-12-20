from __future__ import annotations

import threading
import urllib.request
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from ..core import regras
from ..core.trilha import topico_disponivel
from ..i18n import N_
from ..integracoes import ferramentas
from .comum import botao, duracao, hbox, limpar, modo_jogo, painel, rolavel, rotulo, titulo_secao, toast, vbox
from .desenho import BarraProgresso, BarraVida


class PaginaTrilha(Gtk.Box):
    titulo = N_("Trilha")
    icone = "view-grid-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.fase_id: int | None = None
        self.seletor = Adw.ToggleGroup(halign=Gtk.Align.CENTER, margin_top=14, margin_bottom=2)
        self.seletor.add_css_class("round")
        for f in self.servico.curriculo.fases:
            self.seletor.add(Adw.Toggle(label=f"{f.id} · {f.curto}", name=str(f.id)))
        self.seletor.connect("notify::active-name", self._trocou)
        self.append(self.seletor)
        self.modo = Adw.ToggleGroup(halign=Gtk.Align.CENTER, margin_top=8)
        self.modo.add(Adw.Toggle(label=_("Roteiro"), name="roteiro", icon_name="view-list-bullet-symbolic"))
        self.modo.add(Adw.Toggle(label=_("Árvore"), name="arvore", icon_name="view-grid-symbolic"))
        self.modo.set_active_name(self.servico.config["geral"].get("modo_trilha", "roteiro"))
        self.modo.connect("notify::active-name", self._trocou_modo)
        self.append(self.modo)
        self.corpo = vbox(18)
        self.append(rolavel(self.corpo, 1180))

    def mostrar_fase(self, fid: int) -> None:
        self.fase_id = fid
        self.seletor.set_active_name(str(fid))
        self.atualizar()

    def _trocou_modo(self, *_):
        modo = self.modo.get_active_name()
        if modo and modo != self.servico.config["geral"].get("modo_trilha"):
            self.servico.config.definir("geral", "modo_trilha", modo)
        self.atualizar()

    def _trocou(self, *_):
        nome = self.seletor.get_active_name()
        if nome is not None and int(nome) != self.fase_id:
            self.fase_id = int(nome)
            self.atualizar()

    def atualizar(self) -> None:
        s = self.servico
        e = s.estado
        if self.fase_id is None:
            self.fase_id = e.fase_atual()
            self.seletor.set_active_name(str(self.fase_id))
        limpar(self.corpo)
        fase = s.curriculo.fase(self.fase_id)
        concl = e.concluidos_set()
        prox = e.proximo()

        cab = hbox(24)
        esq = vbox(4, hexpand=True)
        esq.append(rotulo(_("Fase {n} · {nome}").format(n=fase.id, nome=fase.nome), "titulo-dia"))
        esq.append(rotulo(fase.descricao, "sutil", wrap=True))
        links = hbox(6)
        for l in fase.roadmap:
            b = botao(
                l.titulo,
                "flat",
                "minusculo",
                icone="adw-external-link-symbolic",
                ao_clicar=lambda u=l.url: ferramentas.abrir_url(u),
            )
            links.append(b)
        esq.append(links)
        cab.append(esq)
        dir_ = vbox(6, valign=Gtk.Align.CENTER, width_request=240)
        prog = e.progresso_fase(fase.id)
        feitas = sum(t.horas for t in fase.topicos if t.id in concl)
        dir_.append(rotulo(f"{round(prog * 100)}%", "numero-grande", xalign=1))
        dir_.append(BarraProgresso(prog, "sucesso", altura=10))
        dir_.append(
            rotulo(
                _("{feitas:.0f} de {total:.0f} h · {meses}").format(feitas=feitas, total=fase.horas, meses=fase.meses),
                "numero",
                "minusculo",
                "sutil",
                xalign=1,
            )
        )
        cab.append(dir_)
        self.corpo.append(cab)

        if self.modo.get_active_name() == "roteiro":
            self.corpo.append(self._roteiro(fase, concl, prox))
        else:
            self.corpo.append(self._arvore(fase, concl, prox))

        if fase.chefao is not None:
            self.corpo.append(self._chefao(fase, e))
        self._rodape(fase)

    def _roteiro(self, fase, concl, prox) -> Gtk.Widget:
        caixa = vbox(12)
        if fase.como_seguir:
            dica = painel(4)
            dica.append(rotulo(_("Como seguir esta fase"), "secao"))
            dica.append(rotulo(fase.como_seguir, "sutil", wrap=True))
            caixa.append(dica)
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lista.add_css_class("boxed-list")
        nomes = {tr.id: tr.nome for tr in fase.trilhas}
        for i, t in enumerate(fase.ordem(), 1):
            feito = t.id in concl
            row = Adw.ActionRow(
                use_markup=False,
                title=t.titulo,
                subtitle=_("{trilha} · {horas:g} h").format(trilha=nomes[t.trilha], horas=t.horas),
                activatable=True,
            )
            num = rotulo(f"{i:02d}", "numero", "sutil", valign=Gtk.Align.CENTER)
            row.add_prefix(num)
            bol = Gtk.Box(valign=Gtk.Align.CENTER)
            bol.add_css_class("bolinha")
            if feito:
                bol.add_css_class("feito")
                row.add_css_class("dim-label")
            elif prox is not None and prox.id == t.id:
                bol.add_css_class("agora")
                row.add_suffix(rotulo(_("agora"), "destaque", "minusculo"))
            row.add_prefix(bol)
            row.connect("activated", lambda _r, tid=t.id: self.janela.abrir_topico(tid))
            lista.append(row)
        caixa.append(lista)
        return caixa

    def _arvore(self, fase, concl, prox) -> Gtk.Widget:
        posicao = {t.id: i for i, t in enumerate(fase.ordem(), 1)}
        # Rotas como o OSSU têm 8 trilhas numa fase; lado a lado elas esticariam a janela além da tela.
        arvore = Gtk.FlowBox(
            homogeneous=True,
            min_children_per_line=min(len(fase.trilhas), 4),
            max_children_per_line=min(len(fase.trilhas), 4),
            column_spacing=14,
            row_spacing=20,
            selection_mode=Gtk.SelectionMode.NONE,
        )
        for tr in fase.trilhas:
            col = vbox(8)
            n = sum(1 for t in tr.topicos if t.id in concl)
            ct = hbox(6)
            ct.append(rotulo(tr.nome, "secao", hexpand=True))
            ct.append(rotulo(f"{n}/{len(tr.topicos)}", "numero", "minusculo", "sutil"))
            col.append(ct)
            for t in tr.topicos:
                col.append(self._no(t, concl, prox, posicao[t.id]))
            arvore.append(Gtk.FlowBoxChild(child=col, focusable=False, valign=Gtk.Align.START))
        return arvore

    def _rodape(self, fase) -> None:
        if fase.opcionais:
            p = painel(6)
            p.append(
                titulo_secao(
                    _("Extras"),
                    rotulo(
                        _("opcional · não conta na trilha, na meta nem no chefão")
                        if modo_jogo(self.servico)
                        else _("opcional · não conta na trilha, na meta nem no projeto"),
                        "minusculo",
                        "sutil",
                    ),
                )
            )
            for l in fase.opcionais:
                linha = Adw.ActionRow(use_markup=False, title=l.titulo, subtitle=l.nota, activatable=True)
                linha.set_subtitle_lines(0)
                linha.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
                linha.connect("activated", lambda _r, u=l.url: ferramentas.abrir_url(u))
                lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
                lista.add_css_class("boxed-list")
                lista.append(linha)
                p.append(lista)
            self.corpo.append(p)

        self.corpo.append(self.janela.painel_ferramentas(fase.id))

    def _no(self, t, concl, prox, ordem: int) -> Gtk.Widget:
        feito = t.id in concl
        agora = prox is not None and prox.id == t.id
        livre = topico_disponivel(t, concl)
        b = Gtk.Button()
        b.add_css_class("flat")
        b.add_css_class("no-trilha")
        caixa = hbox(10)
        bol = Gtk.Box(valign=Gtk.Align.CENTER)
        bol.add_css_class("bolinha")
        if feito:
            bol.add_css_class("feito")
        elif agora:
            bol.add_css_class("agora")
            b.add_css_class("agora")
        elif not livre:
            bol.add_css_class("bloqueado")
            b.add_css_class("bloqueado")
        caixa.append(bol)
        caixa.append(
            rotulo(
                f"{ordem:02d}",
                "numero",
                "minusculo",
                "sutil",
                valign=Gtk.Align.CENTER,
                tooltip_text=_("{n}º no roteiro").format(n=ordem),
            )
        )
        txt = rotulo(t.titulo, wrap=True, hexpand=True)
        if feito:
            txt.add_css_class("sutil")
        caixa.append(txt)
        caixa.append(
            rotulo(_("{horas:g}h").format(horas=t.horas), "numero", "minusculo", "sutil", valign=Gtk.Align.CENTER)
        )
        b.set_child(caixa)
        if not livre and not feito:
            faltam = [self.servico.curriculo.topico(r).titulo for r in t.requer if r not in concl]
            b.set_tooltip_text(_("Depois de: {topicos}").format(topicos="; ".join(faltam)))
        b.connect("clicked", lambda *_: self.janela.abrir_topico(t.id))
        return b

    def _chefao(self, fase, e) -> Gtk.Widget:
        jogo = modo_jogo(self.servico)
        caixa = vbox(10, "chefao-caixa") if jogo else painel(10)
        cab = hbox(12)
        txt = vbox(2, hexpand=True)
        txt.append(
            rotulo(_("Chefão") if jogo else _("Projeto da fase"), "atencao" if jogo else "destaque", "minusculo")
        )
        txt.append(rotulo(fase.chefao.nome, "secao"))
        txt.append(rotulo(fase.chefao.descricao, "sutil", wrap=True))
        cab.append(txt)
        acordado = e.chefao_acordado(fase.id)
        feitos = e.requisitos.get(fase.id, set())
        vida = e.vida_chefao(fase.id)
        info = vbox(4, valign=Gtk.Align.CENTER, width_request=220)
        if not jogo:
            reqs = fase.chefao.requisitos
            n = sum(1 for r in reqs if r.id in feitos)
            info.append(
                rotulo(_("{n} de {total} requisitos").format(n=n, total=len(reqs)), "numero", "sucesso", xalign=1)
            )
            info.append(BarraProgresso(n / len(reqs) if reqs else 0, "sucesso", altura=8))
            if not acordado:
                info.append(rotulo(_("libera com a fase anterior em 80%"), "minusculo", "sutil", xalign=1))
        elif acordado:
            info.append(
                rotulo(
                    _("derrotado") if vida == 0 else _("vida {n}%").format(n=round(vida * 100)),
                    "numero",
                    "atencao",
                    xalign=1,
                )
            )
            info.append(BarraVida(vida))
        else:
            info.append(rotulo(_("dormindo"), "numero", "sutil", xalign=1))
            info.append(rotulo(_("acorda com a fase anterior em 80%"), "minusculo", "sutil", xalign=1))
        cab.append(info)
        caixa.append(cab)
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lista.add_css_class("boxed-list")
        repo = e.repos.get(fase.id)
        for r in fase.chefao.requisitos:
            linha = Adw.ActionRow(use_markup=False, title=r.titulo)
            partes = [_("−{n} de vida").format(n=r.peso)] if jogo else []
            if r.auto:
                partes.append(
                    _("confere sozinho em {repo}").format(repo=repo)
                    if repo
                    else _("confere sozinho quando houver repositório vinculado")
                )
            if partes:
                linha.set_subtitle(" · ".join(partes))
            ch = Gtk.CheckButton(active=r.id in feitos, valign=Gtk.Align.CENTER, sensitive=acordado)
            ch.connect("toggled", lambda c, rid=r.id: self.servico.marcar_requisito(fase.id, rid, c.get_active()))
            linha.add_prefix(ch)
            linha.set_activatable_widget(ch)
            lista.append(linha)
        caixa.append(lista)
        rod = hbox(8)
        rod.append(
            rotulo(
                _("Repositório: {repo}").format(repo=repo) if repo else _("Sem repositório vinculado a esta fase."),
                "minusculo",
                "sutil",
                hexpand=True,
            )
        )
        rod.append(botao(_("Vincular repositório"), "flat", ao_clicar=lambda: self.janela.vincular_repo(fase.id)))
        caixa.append(rod)
        return caixa


class DialogoTopico(Adw.Dialog):
    def __init__(self, janela, tid: str):
        super().__init__(content_width=760, content_height=760)
        self.janela = janela
        self.servico = janela.servico
        self.t = self.servico.curriculo.topico(tid)
        self.set_title(self.t.titulo)
        self._salvar_id = 0
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        self.corpo = vbox(16)
        tv.set_content(rolavel(self.corpo, 720))
        self.set_child(tv)
        self.connect("closed", lambda *_: self._salvar_agora())
        self.montar()

    def montar(self) -> None:
        limpar(self.corpo)
        t, s = self.t, self.servico
        e = s.estado
        concl = e.concluidos_set()
        feito = t.id in concl
        fase = s.curriculo.fase(t.fase)
        trilha = next(tr for tr in fase.trilhas if tr.id == t.trilha)

        cab = vbox(4)
        cab.append(
            rotulo(
                _("Fase {n} · {trilha} · {horas:g} h estimadas").format(n=fase.id, trilha=trilha.nome, horas=t.horas),
                "destaque",
                "minusculo",
            )
        )
        cab.append(rotulo(t.titulo, "titulo-dia", wrap=True))
        if t.resumo:
            cab.append(rotulo(t.resumo, "sutil", wrap=True))
        minutos = e.minutos_topico.get(t.id, 0)
        if minutos:
            cab.append(
                rotulo(
                    _("{tempo} de foco registrados neste tópico").format(tempo=duracao(minutos)), "minusculo", "sutil"
                )
            )
        self.corpo.append(cab)

        acoes = hbox(8)
        acoes.append(
            botao(
                _("Estudar agora"),
                "suggested-action",
                "pill",
                icone="media-playback-start-symbolic",
                ao_clicar=lambda: (self.close(), self.janela.comecar_sessao(t.id)),
            )
        )
        if feito:
            acoes.append(botao(_("Reabrir"), "pill", ao_clicar=lambda: self._concluir(False)))
        else:
            acoes.append(
                botao(
                    _("Concluir tópico"), "pill", icone="object-select-symbolic", ao_clicar=lambda: self._concluir(True)
                )
            )
        if e.atual != t.id and not feito:
            acoes.append(botao(_("Fazer deste o próximo passo"), "flat", ao_clicar=self._definir_atual))
        if not topico_disponivel(t, concl) and not feito:
            faltam = ", ".join(s.curriculo.topico(r).titulo for r in t.requer if r not in concl)
            self.corpo.append(
                rotulo(
                    _("Sugestão de ordem: antes vem {topicos}. Nada impede de começar já.").format(topicos=faltam),
                    "minusculo",
                    "sutil",
                    wrap=True,
                )
            )
        self.corpo.append(acoes)

        if t.links:
            self.corpo.append(self._grupo(_("Material"), t.links))
        if trilha.ambiente:
            g = Adw.PreferencesGroup(title=_("Onde programar"), description=trilha.ambiente.nota)
            row = Adw.ActionRow(
                use_markup=False,
                title=_("Abrir o {ambiente}").format(ambiente=trilha.ambiente.titulo),
                activatable=True,
            )
            row.add_prefix(Gtk.Image(icon_name="utilities-terminal-symbolic"))
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", lambda *_: ferramentas.abrir_url(trilha.ambiente.url))
            g.add(row)
            self.corpo.append(g)
        if trilha.ajuda:
            g = Adw.PreferencesGroup(
                title=_("Travou?"),
                description=_("Empacar faz parte. Pergunte a quem já passou por isso, mostrando o que tentou."),
            )
            row = Adw.ActionRow(
                use_markup=False, title=_("Pedir ajuda: {lugar}").format(lugar=trilha.ajuda.titulo), activatable=True
            )
            row.add_prefix(Gtk.Image(icon_name="help-faq-symbolic"))
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", lambda *_: ferramentas.abrir_url(trilha.ajuda.url))
            g.add(row)
            self.corpo.append(g)
        if t.apoio:
            self.corpo.append(self._grupo(_("Apoio"), t.apoio))
        if t.downloads:
            g = Adw.PreferencesGroup(title=_("Downloads gratuitos"))
            for d in t.downloads:
                destino = s.material(t, d.arquivo)
                row = Adw.ActionRow(
                    use_markup=False,
                    title=d.titulo,
                    subtitle=_("Licença {licenca}").format(licenca=d.licenca) if d.licenca else "",
                )
                if destino.exists():
                    row.add_suffix(self._botao_abrir(destino))
                else:
                    b = botao(_("Baixar"), "flat")
                    b.set_valign(Gtk.Align.CENTER)
                    b.connect("clicked", lambda btn, dd=d, dst=destino: self._baixar(btn, dd.url, dst))
                    row.add_suffix(b)
                g.add(row)
            self.corpo.append(g)
        jogo = modo_jogo(s)
        if t.exercicios:
            g = Adw.PreferencesGroup(
                title=_("Exercícios"),
                description=_("Evidência (link do commit, print, gist) é opcional e dá +50% de XP.")
                if jogo
                else _("Evidência (link do commit, print, gist) é opcional."),
            )
            for ex in t.exercicios:
                row = Adw.ActionRow(use_markup=False, title=ex.titulo)
                feito_ex = ex.id in e.exercicios
                if feito_ex and e.exercicios[ex.id].evidencia:
                    row.set_subtitle(_("feito · com evidência"))
                elif feito_ex:
                    row.set_subtitle(_("feito"))
                ch = Gtk.CheckButton(active=feito_ex, valign=Gtk.Align.CENTER)
                ch.connect("toggled", lambda c, x=ex: self._exercicio(c, x))
                row.add_prefix(ch)
                if ex.url:
                    b = Gtk.Button(
                        icon_name="adw-external-link-symbolic",
                        valign=Gtk.Align.CENTER,
                        tooltip_text=_("Abrir enunciado"),
                    )
                    b.add_css_class("flat")
                    b.connect("clicked", lambda *_, u=ex.url: ferramentas.abrir_url(u))
                    row.add_suffix(b)
                g.add(row)
            self.corpo.append(g)

        notas = vbox(8)
        caminho = s.caminho_anotacao(t)
        ganhou = t.id in e.anotacao_bonus
        notas.append(
            titulo_secao(
                _("Anotação"),
                rotulo(
                    _("XP de anotação recebido") if ganhou else _("5 linhas suas rendem +15 XP"),
                    "minusculo",
                    "sucesso" if ganhou else "sutil",
                )
                if jogo
                else None,
            )
        )
        moldura = Gtk.Frame()
        self.texto = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            monospace=True,
            top_margin=12,
            bottom_margin=12,
            left_margin=14,
            right_margin=14,
        )
        self.texto.set_size_request(-1, 260)
        conteudo = s.ler_anotacao(t) or s.modelo_anotacao(t)
        self.texto.get_buffer().set_text(conteudo)
        self._alterado = False
        self.texto.get_buffer().connect("changed", self._agendar_salvar)
        moldura.set_child(self.texto)
        notas.append(moldura)
        rod = hbox(8)
        rod.append(
            rotulo(str(caminho).replace(str(caminho.home()), "~"), "minusculo", "sutil", hexpand=True, ellipsize=3)
        )
        rod.append(botao(_("Criar cartão da seleção"), "flat", ao_clicar=self._cartao_da_selecao))
        rod.append(botao(_("Abrir nota"), "flat", ao_clicar=self._abrir_nota))
        notas.append(rod)
        self.corpo.append(notas)

    def _botao_abrir(self, destino):
        b = botao(_("Abrir"), "flat")
        b.set_valign(Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: ferramentas.abrir_url(destino.as_uri()))
        return b

    def _grupo(self, titulo, links) -> Gtk.Widget:
        g = Adw.PreferencesGroup(title=titulo)
        for l in links:
            row = Adw.ActionRow(
                use_markup=False, title=l.titulo, subtitle=l.url.split("//", 1)[-1].split("/", 1)[0], activatable=True
            )
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", lambda _r, u=l.url: ferramentas.abrir_url(u))
            g.add(row)
        return g

    def _concluir(self, feito: bool) -> None:
        self._salvar_agora()
        self.servico.concluir_topico(self.t.id, feito)
        if feito:
            toast(
                self.janela,
                _("+10 XP · {titulo}").format(titulo=self.t.titulo)
                if modo_jogo(self.servico)
                else _("Tópico concluído · {titulo}").format(titulo=self.t.titulo),
            )
        self.montar()

    def _definir_atual(self) -> None:
        self.servico.definir_atual(self.t.id)
        self.montar()

    def _exercicio(self, check: Gtk.CheckButton, ex) -> None:
        if not check.get_active():
            self.servico.desfazer_exercicio(ex.id)
            self.montar()
            return
        d = Adw.AlertDialog(
            heading=_("Exercício feito"),
            body=_("Quer anexar uma evidência? É opcional e vale +50% de XP.")
            if modo_jogo(self.servico)
            else _("Quer anexar uma evidência? É opcional."),
        )
        entrada = Gtk.Entry(placeholder_text=_("Link do commit, gist ou caminho do print"))
        d.set_extra_child(entrada)
        d.add_response("cancelar", _("Cancelar"))
        d.add_response("sem", _("Sem evidência"))
        d.add_response("com", _("Registrar"))
        d.set_response_appearance("com", Adw.ResponseAppearance.SUGGESTED)
        d.set_close_response("cancelar")

        def resp(_d, r):
            if r == "cancelar":
                self.montar()
                return
            evid = entrada.get_text().strip() if r == "com" else ""
            self.servico.registrar_exercicio(ex.id, ex.titulo, self.t.id, evid)
            xp = regras.XP["exercicio_manual"]
            toast(
                self.janela,
                _("+{xp} XP · {titulo}").format(
                    xp=round(xp * (1 + regras.BONUS_EVIDENCIA)) if evid else xp, titulo=ex.titulo
                )
                if modo_jogo(self.servico)
                else _("Exercício registrado · {titulo}").format(titulo=ex.titulo),
            )
            self.montar()

        d.connect("response", resp)
        d.present(self)

    def _baixar(self, btn: Gtk.Button, url: str, destino) -> None:
        btn.set_sensitive(False)
        btn.set_label(_("Baixando…"))

        def trabalho():
            erro = None
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                tmp = destino.with_suffix(destino.suffix + ".parcial")
                req = urllib.request.Request(url, headers={"User-Agent": "Waytempo"})
                with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                    while bloco := r.read(65536):
                        f.write(bloco)
                tmp.replace(destino)
            except Exception as ex:
                erro = str(ex)
            GLib.idle_add(fim, erro)

        def fim(erro):
            if erro:
                toast(self.janela, _("Não deu para baixar: {erro}").format(erro=erro))
            else:
                toast(self.janela, _("Salvo em Materiais: {arquivo}").format(arquivo=destino.name))
            self.montar()

        threading.Thread(target=trabalho, daemon=True).start()

    def _agendar_salvar(self, *_):
        self._alterado = True
        if self._salvar_id:
            GLib.source_remove(self._salvar_id)
        self._salvar_id = GLib.timeout_add(1200, self._salvar_agora)

    def _salvar_agora(self, *_):
        if self._salvar_id:
            GLib.source_remove(self._salvar_id)
            self._salvar_id = 0
        if not hasattr(self, "texto") or not self._alterado:
            return False
        self._alterado = False
        buf = self.texto.get_buffer()
        texto = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if (
            texto.strip() == self.servico.modelo_anotacao(self.t).strip()
            and not self.servico.caminho_anotacao(self.t).exists()
        ):
            return False
        antes = self.t.id in self.servico.estado.anotacao_bonus
        self.servico.salvar_anotacao(self.t, texto)
        if not antes and self.t.id in self.servico.estado.anotacao_bonus and modo_jogo(self.servico):
            toast(self.janela, _("+15 XP · anotação"))
        return False

    def _cartao_da_selecao(self) -> None:
        buf = self.texto.get_buffer()
        sel = buf.get_selection_bounds()
        frente = buf.get_text(sel[0], sel[1], False).strip() if sel else ""
        self.janela.novo_cartao(frente=frente, topico=self.t.id, pai=self)

    def _abrir_nota(self) -> None:
        self._salvar_agora()
        caminho = self.servico.caminho_anotacao(self.t)
        if not caminho.exists():
            buf = self.texto.get_buffer()
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False), encoding="utf-8")
        ferramentas.abrir_nota(self.servico.config.pasta("anotacoes"), caminho)
