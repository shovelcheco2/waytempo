from __future__ import annotations

import threading
import tomllib
from gettext import gettext as _
from gettext import ngettext
from urllib.parse import urlsplit

from gi.repository import Adw, GLib, Gtk

from ..core import preparar, rascunho
from ..core.trilha import Curriculo
from ..i18n import N_
from ..integracoes import baixar, chaveiro, ia, rede
from .comum import botao, confirmar, rotulo, vbox

AVISO_IA = N_(
    "Opcional. Melhora a ordem, as fases e o projeto final. O app funciona igual sem isso. "
    "O conteúdo da rota é enviado ao serviço que você configurar."
)
NIVEIS = (
    ("iniciante", N_("Iniciante")),
    ("intermediario", N_("Intermediário")),
    ("avancado", N_("Avançado")),
)


def _horas(h: float) -> str:
    return _("{h} h").format(h=f"{h:g}")


def _pagina(titulo: str, conteudo: Gtk.Widget, *, inicio=None, fim=None) -> Adw.NavigationPage:
    tv = Adw.ToolbarView()
    hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
    if inicio:
        hb.pack_start(inicio)
    if fim:
        hb.pack_end(fim)
    tv.add_top_bar(hb)
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    sw.set_child(conteudo)
    tv.set_content(sw)
    return Adw.NavigationPage(title=titulo, child=tv)


def _corpo() -> Gtk.Box:
    return vbox(14, margin_start=24, margin_end=24, margin_top=12, margin_bottom=24)


def _linha(titulo: str, subtitulo: str = "", *, propriedade: bool = False) -> Adw.ActionRow:
    r = Adw.ActionRow(use_markup=False, title=titulo, subtitle=subtitulo)
    r.set_subtitle_lines(0)
    if propriedade:
        r.add_css_class("property")
    return r


def _carregando(texto: str) -> Gtk.Box:
    c = vbox(12, margin_top=48, margin_bottom=48)
    c.append(Adw.Spinner(width_request=32, height_request=32, halign=Gtk.Align.CENTER))
    c.append(rotulo(texto, "sutil", xalign=0.5, wrap=True))
    return c


class DialogoImportar(Adw.Dialog):
    def __init__(self, janela, ao_gravar=None):
        super().__init__(title=_("Importar de um link"), content_width=560, content_height=600)
        self.janela = janela
        self.servico = janela.servico
        self.ao_gravar = ao_gravar
        self.rascunho: rascunho.Rascunho | None = None
        self._pedido = 0
        self.nav = Adw.NavigationView()
        self.set_child(self.nav)
        self.nav.add(self._pagina_link())

    def _pagina_link(self) -> Adw.NavigationPage:
        corpo = _corpo()
        corpo.append(
            rotulo(
                _(
                    "Cole o endereço de um guia em Markdown, como o README de um repositório no GitHub. "
                    "Os títulos viram fases e os itens com link viram tópicos. Nada é gravado antes da prévia."
                ),
                "sutil",
                wrap=True,
            )
        )
        g = Adw.PreferencesGroup()
        self.url = Adw.EntryRow(title=_("Endereço"), input_purpose=Gtk.InputPurpose.URL)
        self.url.connect("entry-activated", lambda *_: self._baixar())
        g.add(self.url)
        corpo.append(g)
        corpo.append(rotulo(_("Exemplo: github.com/usuario/repositorio"), "sutil", "minusculo", wrap=True))
        self.estado = Gtk.Stack(vhomogeneous=False, vexpand=False, valign=Gtk.Align.START)
        self.estado.add_named(Gtk.Box(), "vazio")
        self.estado.add_named(_carregando(_("Baixando…")), "baixando")
        self.erro = rotulo("", "error", wrap=True, selectable=True)
        self.estado.add_named(self.erro, "erro")
        corpo.append(self.estado)
        self.b_baixar = botao(_("Ver prévia"), "suggested-action", ao_clicar=self._baixar)
        return _pagina(
            _("Importar de um link"), corpo, inicio=botao(_("Cancelar"), ao_clicar=self._fechar), fim=self.b_baixar
        )

    def _fechar(self) -> None:
        self._pedido += 1
        self.close()

    def _baixar(self) -> None:
        try:
            cru, base = rascunho.endereco_cru(self.url.get_text())
        except ValueError as e:
            self._mostrar_erro(str(e))
            return
        self._pedido += 1
        pedido = self._pedido
        fonte = self.url.get_text().strip()
        if "://" not in fonte:
            fonte = "https://" + fonte
        self.b_baixar.set_sensitive(False)
        self.estado.set_visible_child_name("baixando")

        def trabalho():
            try:
                r = rascunho.montar(baixar.texto(cru), fonte, base)
                erro = "" if r.n_topicos else _("Nenhum item com link foi encontrado nesse arquivo.")
            except ValueError as e:
                r, erro = None, str(e)
            except Exception:
                r, erro = None, _("Não deu para importar esse endereço.")
            GLib.idle_add(fim, r, erro)

        def fim(r, erro):
            if pedido != self._pedido:
                return
            self.b_baixar.set_sensitive(True)
            if erro:
                self._mostrar_erro(erro)
                return
            self.estado.set_visible_child_name("vazio")
            self.mostrar_previa(r)

        threading.Thread(target=trabalho, daemon=True).start()

    def _mostrar_erro(self, texto: str) -> None:
        self.erro.set_text(texto)
        self.estado.set_visible_child_name("erro")

    def mostrar_previa(self, r: rascunho.Rascunho) -> None:
        self.rascunho = r
        corpo = _corpo()
        g = Adw.PreferencesGroup()
        self.nome = Adw.EntryRow(title=_("Nome da rota"), text=r.rota["nome"])
        g.add(self.nome)
        resumo = " · ".join(
            [
                ngettext("{n} fase", "{n} fases", len(r.fases)).format(n=len(r.fases)),
                ngettext("{n} tópico", "{n} tópicos", r.n_topicos).format(n=r.n_topicos),
                _("{h} horas estimadas").format(h=f"{sum(_horas_fase(f) for f in r.fases):g}"),
            ]
        )
        g.add(_linha(_("Conteúdo"), resumo, propriedade=True))
        g.add(_linha(_("Origem"), r.rota["fonte"]["url"], propriedade=True))
        corpo.append(g)
        avisos = [
            _("Rascunho cru: as fases seguem os títulos do arquivo e cada tópico ganhou {h} horas estimadas.").format(
                h=f"{rascunho.HORAS_TOPICO:g}"
            ),
            _(
                "Com a IA configurada nas Preferências (opcional), “Preparar rota” reorganiza as fases, "
                "a ordem, os pré-requisitos e as horas."
            ),
            _("Confira a licença da fonte antes de compartilhar a rota."),
        ]
        if r.cortado:
            avisos.insert(1, _("O arquivo é grande: só os primeiros {n} tópicos entraram.").format(n=r.n_topicos))
        if r.ignoradas:
            avisos.append(_("Seções ignoradas: {s}.").format(s=", ".join(r.ignoradas)))
        aviso = Adw.PreferencesGroup(title=_("Antes de gravar"))
        for texto in avisos:
            linha = Adw.ActionRow(use_markup=False, title=texto)
            linha.set_title_lines(0)
            aviso.add(linha)
        corpo.append(aviso)
        fases = Adw.PreferencesGroup(title=_("Fases"))
        for f in r.fases:
            n = sum(len(tr["topicos"]) for tr in f["trilhas"])
            exp = Adw.ExpanderRow(
                use_markup=False,
                title=f"{f['id']}. {f['nome']}",
                subtitle=ngettext("{n} tópico", "{n} tópicos", n).format(n=n),
            )
            for tr in f["trilhas"]:
                for t in tr["topicos"]:
                    exp.add_row(_linha(t["titulo"], tr["nome"] if len(f["trilhas"]) > 1 else ""))
            fases.add(exp)
        corpo.append(fases)
        gravar = botao(_("Gravar rota"), "suggested-action", ao_clicar=self._gravar)
        self.nav.push(_pagina(_("Prévia"), corpo, fim=gravar))

    def _gravar(self) -> None:
        r = self.rascunho
        nome = self.nome.get_text().strip() or r.rota["nome"]
        try:
            rid = self.servico.gravar_rota_usuario({**r.rota, "nome": nome}, r.fases)
        except (OSError, ValueError) as e:
            self.janela.mostrar_toast(_("Não deu para gravar: {e}").format(e=e), 6)
            return
        self.close()
        self.janela.mostrar_toast(_("Rota “{nome}” gravada.").format(nome=nome))
        if self.ao_gravar:
            self.ao_gravar(rid)


def _horas_fase(f: dict) -> float:
    return sum(t["horas"] for tr in f["trilhas"] for t in tr["topicos"])


def configuracao_ia(cfg, ler_chave=None) -> tuple[str, str, str]:
    c = cfg["ia"]
    servico = ia.PREDEFINICOES.get(c.get("servico", ""))
    precisa = servico.precisa_chave if servico else True
    base = c.get("base", "").strip()
    chave = (ler_chave or chaveiro.ler)(ia.chave_do_chaveiro(base)) if precisa and base else ""
    return base, c.get("modelo", "").strip(), chave or ""


def ia_configurada(cfg) -> bool:
    c = cfg["ia"]
    return bool(c.get("servico") and c.get("base", "").strip() and c.get("modelo", "").strip())


class DialogoPreparar(Adw.Dialog):
    def __init__(self, janela, rid: str, ao_aceitar=None, conversar=None, ler_chave=None):
        super().__init__(title=_("Preparar rota"), content_width=600, content_height=640)
        self.janela = janela
        self.servico = janela.servico
        self.rid = rid
        self.ao_aceitar = ao_aceitar
        self._conversar = conversar or ia.conversar
        self._ler_chave = ler_chave
        self._pedido = 0
        self.preparo: preparar.Preparo | None = None
        pasta = self.servico.pasta_rota(rid)
        self.curriculo = Curriculo.carregar(pasta)
        self.rota_toml = tomllib.loads((pasta / "rota.toml").read_text(encoding="utf-8"))
        self.nav = Adw.NavigationView()
        self.set_child(self.nav)
        self.nav.add(self._pagina_pedido())

    def _pagina_pedido(self) -> Adw.NavigationPage:
        cfg = self.servico.config
        corpo = _corpo()
        corpo.append(rotulo(_(AVISO_IA), "sutil", wrap=True))
        g = Adw.PreferencesGroup(title=GLib.markup_escape_text(self.curriculo.nome))
        self.objetivo = Adw.EntryRow(title=_("Objetivo (ex.: primeiro emprego como desenvolvedor)"))
        g.add(self.objetivo)
        self.nivel = Adw.ComboRow(title=_("Nível"), model=Gtk.StringList.new([_(n) for _c, n in NIVEIS]))
        g.add(self.nivel)
        self.horas = Adw.SpinRow.new_with_range(1, 80, 1)
        self.horas.set_title(_("Horas por semana"))
        self.horas.set_value(8)
        g.add(self.horas)
        corpo.append(g)
        servico = Adw.PreferencesGroup()
        if ia_configurada(cfg):
            c = cfg["ia"]
            servico.add(_linha(_("Serviço"), f"{c['modelo']} · {c['base']}", propriedade=True))
        else:
            servico.add(
                _linha(
                    _("Serviço"), _("Não configurado. Abra Preferências › Estudo › IA (opcional)."), propriedade=True
                )
            )
        corpo.append(servico)
        self.estado = Gtk.Stack(vhomogeneous=False, vexpand=False, valign=Gtk.Align.START)
        self.estado.add_named(Gtk.Box(), "vazio")
        self.estado.add_named(_carregando(_("Esperando a resposta do serviço. Pode levar alguns minutos.")), "enviando")
        self.erro = rotulo("", "error", wrap=True, selectable=True)
        self.estado.add_named(self.erro, "erro")
        corpo.append(self.estado)
        self.b_enviar = botao(_("Enviar"), "suggested-action", ao_clicar=self._enviar)
        self.b_enviar.set_sensitive(ia_configurada(cfg))
        return _pagina(
            _("Preparar rota"), corpo, inicio=botao(_("Cancelar"), ao_clicar=self._cancelar), fim=self.b_enviar
        )

    def _cancelar(self) -> None:
        self._pedido += 1
        self.close()

    def _enviar(self) -> None:
        self._pedido += 1
        pedido = self._pedido
        base, modelo, chave = configuracao_ia(self.servico.config, self._ler_chave)
        nivel = NIVEIS[self.nivel.get_selected()][0]
        msgs = preparar.mensagens(self.curriculo, self.objetivo.get_text(), nivel, self.horas.get_value())
        self.b_enviar.set_sensitive(False)
        self.estado.set_visible_child_name("enviando")
        conversar = self._conversar

        def trabalho():
            try:
                resposta = ia.extrair_json(conversar(base, modelo, chave, msgs))
                p, erro = preparar.montar(self.curriculo, self.rota_toml, resposta), ""
            except ia.ErroIA as e:
                p, erro = None, str(e)
            except (ValueError, KeyError, TypeError) as e:
                p, erro = None, _("A resposta foi recusada: {e}").format(e=e)
            except Exception:
                p, erro = None, _("Não deu para preparar a rota com essa resposta.")
            GLib.idle_add(fim, p, erro)

        def fim(p, erro):
            if pedido != self._pedido:
                return
            self.b_enviar.set_sensitive(True)
            if erro:
                self.erro.set_text(erro)
                self.estado.set_visible_child_name("erro")
                return
            self.estado.set_visible_child_name("vazio")
            self.mostrar_diferenca(p)

        threading.Thread(target=trabalho, daemon=True).start()

    def mostrar_diferenca(self, p: preparar.Preparo) -> None:
        self.preparo = p
        d = p.diferenca
        corpo = _corpo()
        if p.resumo:
            corpo.append(rotulo(p.resumo, wrap=True))
        g = Adw.PreferencesGroup()
        g.add(
            _linha(
                _("Fases"),
                _("{antes} → {depois}").format(antes=len(d.fases_antes), depois=len(d.fases_depois)),
                propriedade=True,
            )
        )
        g.add(
            _linha(
                _("Horas estimadas"),
                _("{antes} → {depois}").format(antes=_horas(d.horas_antes), depois=_horas(d.horas_depois)),
                propriedade=True,
            )
        )
        corpo.append(g)
        fases = Adw.PreferencesGroup(title=_("Fases novas"))
        for f in p.curriculo.fases:
            sub = ngettext("{n} tópico", "{n} tópicos", len(f.topicos)).format(n=len(f.topicos))
            fases.add(_linha(f"{f.id}. {f.nome}", " · ".join(filter(None, [sub, f.descricao]))))
        corpo.append(fases)
        self._lista(
            corpo,
            _("Tópicos que mudaram de fase"),
            [(t, f"{a} → {b}") for t, a, b in d.movidos],
        )
        self._lista(
            corpo,
            _("Pré-requisitos novos"),
            [(t, _("depois de: {r}").format(r=", ".join(rs))) for t, rs in d.requisitos],
        )
        self._lista(
            corpo,
            _("Horas"),
            [(t, f"{_horas(a)} → {_horas(b)}") for t, a, b in d.horas],
        )
        self._lista(
            corpo,
            _("Projetos finais"),
            [
                (nome, ngettext("Fase {f} · {n} requisito", "Fase {f} · {n} requisitos", n).format(f=fase, n=n))
                for fase, nome, n in d.chefoes
            ],
        )
        corpo.append(
            rotulo(
                _("Ao aceitar, a versão atual fica guardada e pode ser restaurada no seletor de rotas."),
                "sutil",
                wrap=True,
            )
        )
        aceitar = botao(_("Aceitar"), "suggested-action", ao_clicar=self._aceitar)
        self.nav.push(_pagina(_("O que muda"), corpo, fim=aceitar))

    @staticmethod
    def _lista(corpo: Gtk.Box, titulo: str, itens: list[tuple[str, str]], limite: int = 40) -> None:
        if not itens:
            return
        g = Adw.PreferencesGroup(title=f"{titulo} ({len(itens)})")
        for t, sub in itens[:limite]:
            g.add(_linha(t, sub))
        if len(itens) > limite:
            g.add(_linha(_("e mais {n}").format(n=len(itens) - limite)))
        corpo.append(g)

    def _aceitar(self) -> None:
        p = self.preparo
        try:
            self.servico.nova_versao_rota(self.rid, p.rota, p.fases)
        except (OSError, ValueError) as e:
            self.janela.mostrar_toast(_("Não deu para gravar: {e}").format(e=e), 6)
            return
        self.close()
        self.janela.mostrar_toast(_("Rota preparada."))
        if self.ao_aceitar:
            self.ao_aceitar(self.rid)


def menu_rota_usuario(janela, rid: str, nome: str, ao_mudar) -> Gtk.MenuButton:
    servico = janela.servico
    pop = Gtk.Popover()
    caixa = vbox(2, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)

    def item(texto: str, acao, *classes: str) -> None:
        b = botao(texto, "flat", *classes, ao_clicar=lambda: (pop.popdown(), acao()))
        b.get_child().set_xalign(0)
        caixa.append(b)

    item(_("Preparar rota…"), lambda: DialogoPreparar(janela, rid, ao_aceitar=ao_mudar).present(janela))
    if servico.tem_versao_anterior(rid):

        def desfazer():
            servico.desfazer_versao_rota(rid)
            janela.mostrar_toast(_("Versão anterior restaurada."))
            ao_mudar(rid)

        item(_("Restaurar versão anterior"), desfazer)

    def remover():
        if rid == servico.curriculo.rota:
            janela.mostrar_toast(_("Esta é a rota atual. Troque de rota antes de removê-la."))
            return

        def sim():
            servico.remover_rota(rid)
            janela.mostrar_toast(_("Rota removida."))
            ao_mudar("")

        confirmar(
            janela,
            _("Remover “{nome}”?").format(nome=nome),
            _("A rota importada sai da lista. O histórico de estudo dela continua no registro."),
            _("Remover"),
            sim,
            destrutivo=True,
        )

    item(_("Remover…"), remover, "error")
    pop.set_child(caixa)
    b = Gtk.MenuButton(
        icon_name="view-more-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Mais ações"), popover=pop
    )
    b.add_css_class("flat")
    return b


class GrupoIA(Adw.PreferencesGroup):
    def __init__(self, janela, testar=None, ler_chave=None, gravar_chave=None, apagar_chave=None):
        super().__init__(title=_("IA (opcional)"), description=_(AVISO_IA))

        self.janela = janela
        self.cfg = janela.servico.config
        self._testar = testar or ia.testar
        self._ler_chave = ler_chave or chaveiro.ler
        self._gravar_chave = gravar_chave or chaveiro.gravar
        self._apagar_chave = apagar_chave or chaveiro.apagar
        c = self.cfg["ia"]
        self.ids = list(ia.PREDEFINICOES)
        self.servico = Adw.ComboRow(
            title=_("Serviço"),
            model=Gtk.StringList.new([_("Nenhum")] + [p.nome for p in ia.PREDEFINICOES.values()]),
        )
        atual = c.get("servico", "")
        self.servico.set_selected(self.ids.index(atual) + 1 if atual in self.ids else 0)
        self.add(self.servico)
        self.base = Adw.EntryRow(title=_("Endereço base"), text=c.get("base", ""), input_purpose=Gtk.InputPurpose.URL)
        self.base.connect("changed", self._mudou_base)
        self.add(self.base)
        self.modelo = Adw.EntryRow(title=_("Modelo"), text=c.get("modelo", ""))
        self.modelo.connect("changed", lambda w: self.cfg.definir("ia", "modelo", w.get_text().strip()))
        self.add(self.modelo)
        self.chave = Adw.PasswordEntryRow(title=_("Chave"), show_apply_button=True)
        self.chave.connect("apply", self._gravar)
        self.apagar = botao(
            "", icone="user-trash-symbolic", ao_clicar=self._apagar, dica=_("Apagar a chave do chaveiro")
        )
        self.apagar.add_css_class("flat")
        self.apagar.set_valign(Gtk.Align.CENTER)
        self.chave.add_suffix(self.apagar)
        self.add(self.chave)
        self.teste = Adw.ActionRow(
            use_markup=False, title=_("Testar conexão"), subtitle=_("Faz uma chamada mínima ao serviço.")
        )
        self.teste.set_subtitle_lines(0)
        self.b_testar = botao(_("Testar"), ao_clicar=self._testar_conexao)
        self.b_testar.set_valign(Gtk.Align.CENTER)
        self.teste.add_suffix(self.b_testar)
        self.add(self.teste)
        self.servico.connect("notify::selected", self._trocou_servico)
        self._atualizar()

    def _nome_chave(self) -> str:
        return ia.chave_do_chaveiro(self.cfg["ia"].get("base", ""))

    def _mudou_base(self, w) -> None:
        self.cfg.definir("ia", "base", w.get_text().strip())
        self._atualizar()

    def _predefinicao(self) -> ia.Predefinicao | None:
        n = self.servico.get_selected()
        return ia.PREDEFINICOES[self.ids[n - 1]] if n > 0 else None

    def _trocou_servico(self, *_a) -> None:
        n = self.servico.get_selected()
        self.cfg.definir("ia", "servico", self.ids[n - 1] if n > 0 else "")
        p = self._predefinicao()
        if p and p.base:
            self.base.set_text(p.base)
        if p:
            self.modelo.set_text(p.modelo)
        self._atualizar()

    def _atualizar(self) -> None:
        p = self._predefinicao()
        ativo = p is not None
        for w in (self.base, self.modelo, self.chave, self.teste):
            w.set_visible(ativo)
        precisa = ativo and p.precisa_chave
        self.chave.set_visible(precisa)
        if precisa:
            guardada = bool(self._ler_chave(self._nome_chave()))
            self.chave.set_title(_("Chave (guardada no chaveiro)") if guardada else _("Chave"))
            self.apagar.set_visible(guardada)

    def _gravar(self, w) -> None:
        texto = w.get_text().strip()
        if not texto:
            return
        base = self.cfg["ia"].get("base", "")
        if not base:
            self.janela.mostrar_toast(_("Configure o endereço base antes da chave."))
            return
        if urlsplit(base).scheme != "https" and not rede.local(base):
            self.janela.mostrar_toast(_("A chave só é enviada por https, ou por http para um serviço local."))
            return
        if not self._gravar_chave(self._nome_chave(), texto):
            self.janela.mostrar_toast(_("Não consegui gravar no chaveiro do GNOME."))
            return
        w.set_text("")
        self._atualizar()

    def _apagar(self) -> None:
        self._apagar_chave(self._nome_chave())
        self._atualizar()

    def _testar_conexao(self) -> None:
        base, modelo, chave = configuracao_ia(self.cfg, self._ler_chave)
        self.b_testar.set_sensitive(False)
        self.teste.set_subtitle(_("Testando…"))
        testar = self._testar

        def trabalho():
            try:
                testar(base, modelo, chave)
                texto = _("Funcionou.")
            except ia.ErroIA as e:
                texto = str(e)
            except Exception:
                texto = _("O teste falhou.")
            GLib.idle_add(fim, texto)

        def fim(texto):
            self.b_testar.set_sensitive(True)
            self.teste.set_subtitle(texto)

        threading.Thread(target=trabalho, daemon=True).start()
