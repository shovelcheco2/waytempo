from __future__ import annotations

import tomllib
from datetime import date
from gettext import gettext as _
from gettext import ngettext

from gi.repository import Adw, Gtk

from .. import config as mod_config
from ..config import DIR_RECURSOS
from ..core import datas
from ..core.catalogo import ResumoRota, lingua
from ..core.escala import CICLOS, carregar_perfil, perfil_ciclo, perfil_de_dados, perfil_para_toml
from ..core.ritmo import plano_ate, termino_no_ritmo
from ..core.trilha import Curriculo, horas_restantes
from .comum import botao, confirmar, duracao, hbox, rotulo, vbox

IDIOMAS = (("pt-BR", "Português (Brasil)"), ("en", "English"))


def nome_idioma(idioma: str) -> str:
    return {"pt": "Português", "en": "English", "es": "Español"}.get(lingua(idioma), idioma)


def legenda_rota(r: ResumoRota) -> str:
    return " · ".join(
        filter(
            None,
            [
                _("Importada") if r.do_usuario else nome_idioma(r.idioma),
                ngettext("{h} hora", "{h} horas", round(r.horas)).format(h=round(r.horas)),
                ngettext("{n} fase", "{n} fases", r.fases).format(n=r.fases),
                "" if r.do_usuario else r.licenca,
            ],
        )
    )


class SeletorRota(Adw.PreferencesGroup):
    def __init__(self, rotas: list[ResumoRota], atual: str = "", ao_escolher=None, janela=None, fonte=None):
        super().__init__()
        self.ao_escolher = ao_escolher
        self.janela = janela
        self.fonte = fonte
        self.escolhida = ""
        if janela and fonte:
            importar = botao(_("Importar de um link…"), "flat", icone="list-add-symbolic", ao_clicar=self._importar)
            importar.set_valign(Gtk.Align.CENTER)
            self.set_header_suffix(importar)
        # Quem cria o seletor ainda está se montando; a marcação inicial não é escolha do usuário.
        self.listar(rotas, atual, avisar=False)

    def _importar(self) -> None:
        from .rotas import DialogoImportar

        DialogoImportar(self.janela, ao_gravar=self.recarregar).present(self.janela)

    def recarregar(self, rid: str = "") -> None:
        alvo = rid or self.escolhida
        if alvo not in {r.id for r in self.fonte()}:
            alvo = self.janela.servico.curriculo.rota
        self.listar(self.fonte(), alvo)

    def listar(self, rotas: list[ResumoRota], atual: str = "", avisar: bool = True) -> None:
        for linha in getattr(self, "_linhas", []):
            self.remove(linha)
        self._linhas = []
        grupo = None
        self.escolhida = ""
        for r in rotas:
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            if grupo:
                check.set_group(grupo)
            grupo = grupo or check
            linha = Adw.ActionRow(use_markup=False, title=r.nome, subtitle=legenda_rota(r), activatable_widget=check)
            linha.set_subtitle_lines(2)
            linha.add_prefix(check)
            texto = "\n\n".join(filter(None, [r.descricao, r.atribuicao]))
            if texto:
                info = Gtk.MenuButton(
                    icon_name="help-about-symbolic",
                    valign=Gtk.Align.CENTER,
                    tooltip_text=_("Sobre a rota"),
                    popover=Gtk.Popover(
                        child=rotulo(texto, wrap=True, margin_top=8, margin_bottom=8, margin_start=8, margin_end=8)
                    ),
                )
                info.add_css_class("flat")
                info.get_popover().get_child().set_max_width_chars(48)
                linha.add_suffix(info)
            if r.do_usuario and self.janela:
                from .rotas import menu_rota_usuario

                linha.add_suffix(menu_rota_usuario(self.janela, r.id, r.nome, self.recarregar))
            if r.id == atual:
                check.set_active(True)
                self.escolhida = r.id
            check.connect("toggled", self._marcou, r.id)
            self.add(linha)
            self._linhas.append(linha)
        if avisar and self.escolhida and self.ao_escolher:
            self.ao_escolher(self.escolhida)

    def _marcou(self, check, rid: str) -> None:
        if check.get_active():
            self.escolhida = rid
            if self.ao_escolher:
                self.ao_escolher(rid)


class Assistente(Adw.Dialog):
    def __init__(self, janela):
        super().__init__(title=_("Primeiros passos"), content_width=640, content_height=640)
        self.janela = janela
        self.servico = janela.servico
        cfg = self.servico.config
        self.idioma = cfg.idioma
        self.rota = cfg["geral"].get("rota", "")
        self.rotina = "irregular"
        self.base = carregar_perfil(DIR_RECURSOS / "escala-padrao.toml", traduzir=True)
        self._horas_rota: dict[str, float] = {}

        self.pilha = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, vhomogeneous=False)
        self.passos = [
            ("idioma", self._passo_idioma()),
            ("rota", self._passo_rota()),
            ("rotina", self._passo_rotina()),
            ("detalhe", self._passo_detalhe()),
            ("prazo", self._passo_prazo()),
            ("jogo", self._passo_jogo()),
            ("resumo", self._passo_resumo()),
        ]
        for nome, w in self.passos:
            sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
            sw.set_child(w)
            self.pilha.add_named(sw, nome)
        self.indice = 0

        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        tv.set_content(self.pilha)
        barra = hbox(12, margin_top=12, margin_bottom=18, margin_start=24, margin_end=24)
        self.voltar = botao(_("Voltar"), "pill", ao_clicar=lambda: self._ir(-1))
        barra.append(self.voltar)
        self.etapa = rotulo("", "sutil", hexpand=True)
        self.etapa.set_halign(Gtk.Align.CENTER)
        barra.append(self.etapa)
        self.avancar = botao(_("Próximo"), "suggested-action", "pill", ao_clicar=lambda: self._ir(1))
        barra.append(self.avancar)
        tv.add_bottom_bar(barra)
        self.set_child(tv)
        self._mostrar()

    def _pagina(self, titulo: str, texto: str = "") -> Gtk.Box:
        p = vbox(14, margin_start=32, margin_end=32, margin_top=12, margin_bottom=12)
        p.append(rotulo(titulo, "titulo-dia", wrap=True))
        if texto:
            p.append(rotulo(texto, "sutil", wrap=True))
        return p

    def _passo_idioma(self) -> Gtk.Widget:
        p = self._pagina(
            _("Em que idioma você prefere estudar?"),
            _("As rotas nesse idioma aparecem primeiro. Dá para trocar depois nas Preferências."),
        )
        g = Adw.PreferencesGroup()
        grupo = None
        for cod, nome in IDIOMAS:
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=lingua(cod) == lingua(self.idioma))
            if grupo:
                check.set_group(grupo)
            grupo = grupo or check
            linha = Adw.ActionRow(use_markup=False, title=nome, activatable_widget=check)
            linha.add_prefix(check)
            check.connect("toggled", self._trocou_idioma, cod)
            g.add(linha)
        p.append(g)
        return p

    def _trocou_idioma(self, check, cod: str) -> None:
        if check.get_active() and cod != self.idioma:
            self.idioma = cod
            self.seletor.listar(self._catalogo(), self.seletor.escolhida or self.rota)

    def _catalogo(self) -> list[ResumoRota]:
        self._horas_rota.clear()
        return self.servico.catalogo(self.idioma)

    def _passo_rota(self) -> Gtk.Widget:
        p = self._pagina(
            _("Escolha uma rota"),
            _("Cada rota é um currículo aberto, dividido em fases. O progresso de cada uma fica guardado."),
        )
        self.seletor = SeletorRota(
            self._catalogo(),
            self.rota,
            ao_escolher=lambda rid: self._mostrar(),
            janela=self.janela,
            fonte=self._catalogo,
        )
        p.append(self.seletor)
        return p

    def _passo_rotina(self) -> Gtk.Widget:
        p = self._pagina(
            _("Como é a sua rotina?"),
            _("A meta de estudo de cada dia depende do tipo de dia: trabalho, folga, férias."),
        )
        g = Adw.PreferencesGroup()
        opcoes = (
            ("fixa", _("Escala fixa"), _("Os mesmos dias se repetem: 5x2, 6x1, 12x36 ou 24x48")),
            ("irregular", _("Escala irregular"), _("Cada mês é diferente: você pinta os dias no calendário")),
            ("ics", _("Agenda online"), _("Os plantões já estão numa agenda (Google Agenda, iCal)")),
        )
        grupo = None
        for cod, titulo, sub in opcoes:
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=cod == self.rotina)
            if grupo:
                check.set_group(grupo)
            grupo = grupo or check
            linha = Adw.ActionRow(use_markup=False, title=titulo, subtitle=sub, activatable_widget=check)
            linha.add_prefix(check)
            check.connect("toggled", lambda c, cod=cod: c.get_active() and self._trocou_rotina(cod))
            g.add(linha)
        p.append(g)
        return p

    def _trocou_rotina(self, cod: str) -> None:
        self.rotina = cod
        self.detalhe.set_visible_child_name(cod)

    def _passo_detalhe(self) -> Gtk.Widget:
        self.detalhe = Gtk.Stack(vhomogeneous=False)

        p = self._pagina(_("Escala fixa"), _("Escolha o ciclo e o primeiro dia de trabalho dele."))
        g = Adw.PreferencesGroup()
        self.ciclo = Adw.ComboRow(title=_("Ciclo"), model=Gtk.StringList.new(list(CICLOS)))
        self.ciclo.connect("notify::selected", lambda *_: self._montar_metas())
        g.add(self.ciclo)
        self.inicio_ciclo = Adw.EntryRow(
            title=_("Primeiro dia de trabalho ({formato})").format(formato=datas.formato()), text=datas.br(date.today())
        )
        g.add(self.inicio_ciclo)
        p.append(g)
        self.g_metas = Adw.PreferencesGroup(title=_("Meta de estudo por tipo de dia"), description=_("Em minutos."))
        p.append(self.g_metas)
        self.spins: dict[str, Adw.SpinRow] = {}
        self._montar_metas()
        self.detalhe.add_named(p, "fixa")

        p = self._pagina(
            _("Escala irregular"),
            _(
                "Ao terminar, a Agenda abre no modo de pintar o mês: escolha um tipo de dia e toque nos dias. "
                "Os dias que você não pintar seguem a semana padrão, de segunda a sexta."
            ),
        )
        self.detalhe.add_named(p, "irregular")

        p = self._pagina(
            _("Agenda online"),
            _(
                "Ao terminar, abre a configuração da agenda. Cole o endereço secreto iCal e o Waytempo lê os "
                "plantões de lá; os dias sem evento seguem a semana padrão."
            ),
        )
        self.detalhe.add_named(p, "ics")
        self.detalhe.set_visible_child_name(self.rotina)
        return self.detalhe

    def _ciclo_escolhido(self) -> str:
        return list(CICLOS)[self.ciclo.get_selected()]

    def _montar_metas(self) -> None:
        antes = {tid: int(s.get_value()) for tid, s in self.spins.items()}
        for s in self.spins.values():
            self.g_metas.remove(s)
        self.spins = {}
        perfil = perfil_ciclo(self.base, self._ciclo_escolhido(), date.today())
        usados = set(CICLOS[self._ciclo_escolhido()]) | {"ferias"}
        for t in perfil.tipos:
            if t.id not in usados:
                continue
            s = Adw.SpinRow.new_with_range(0, 600, 5)
            s.set_title(t.nome)
            s.set_value(antes.get(t.id, self.servico.config["metas"].get(t.id, t.meta)))
            s.connect("notify::value", lambda *_: self._atualizar_prazo())
            self.g_metas.add(s)
            self.spins[t.id] = s

    def _inicio_ciclo(self) -> date | None:
        try:
            return datas.ler(self.inicio_ciclo.get_text())
        except ValueError:
            return None

    def _perfil(self):
        if self.rotina == "fixa":
            return perfil_ciclo(
                self.base,
                self._ciclo_escolhido(),
                self._inicio_ciclo() or date.today(),
                {tid: int(s.get_value()) for tid, s in self.spins.items()},
            )
        return self.servico.perfil

    def _metas(self) -> dict[str, int]:
        return {} if self.rotina == "fixa" else self.servico.metas_tipo()

    def _passo_prazo(self) -> Gtk.Widget:
        p = self._pagina(_("Prazo ou ritmo"), _("Você pode mudar isso depois nas Preferências."))
        g = Adw.PreferencesGroup()
        self.inicio = Adw.EntryRow(
            title=_("Quando você começa ({formato})").format(formato=datas.formato()),
            text=datas.br(self.servico.config.inicio),
        )
        g.add(self.inicio)
        p.append(g)
        g = Adw.PreferencesGroup()
        prazo = self.servico.config.prazo
        self.com_prazo = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=prazo is not None)
        self.no_ritmo = Gtk.CheckButton(valign=Gtk.Align.CENTER, group=self.com_prazo, active=prazo is None)
        linha = Adw.ActionRow(use_markup=False, title=_("Até uma data"), activatable_widget=self.com_prazo)
        linha.add_prefix(self.com_prazo)
        g.add(linha)
        self.prazo = Adw.EntryRow(
            title=_("Até quando quer terminar? ({formato})").format(formato=datas.formato()),
            text=datas.br(prazo) if prazo else "",
        )
        g.add(self.prazo)
        linha = Adw.ActionRow(
            use_markup=False, title=_("No meu ritmo"), subtitle=_("Sem prazo"), activatable_widget=self.no_ritmo
        )
        linha.add_prefix(self.no_ritmo)
        g.add(linha)
        p.append(g)
        self.conta = rotulo("", wrap=True)
        p.append(self.conta)
        for w in (self.com_prazo, self.no_ritmo):
            w.connect("toggled", lambda *_: self._atualizar_prazo())
        self.prazo.connect("changed", lambda *_: self._atualizar_prazo())
        self.prazo.connect("entry-activated", lambda *_: self._atualizar_prazo())
        self.prazo.connect("changed", lambda w: self.com_prazo.set_active(True) if w.get_text() else None)
        self.inicio.connect("changed", lambda *_: self._atualizar_prazo())
        return p

    def _horas(self) -> float:
        rid = self.seletor.escolhida or self.rota or self.servico.rota_id
        if rid not in self._horas_rota:
            cur = (
                self.servico.curriculo
                if rid == self.servico.curriculo.rota
                else Curriculo.carregar(self.servico.pasta_rota(rid))
            )
            self._horas_rota[rid] = horas_restantes(cur, self.servico.estado.concluidos_set())
        return self._horas_rota[rid]

    def _data_prazo(self) -> date | None:
        try:
            return datas.ler(self.prazo.get_text())
        except ValueError:
            return None

    def _data_inicio(self) -> date | None:
        try:
            return datas.ler(self.inicio.get_text())
        except ValueError:
            return None

    def _atualizar_prazo(self) -> None:
        if not hasattr(self, "conta"):
            return
        horas = self._horas()
        hoje = max(self.servico.hoje(), self._data_inicio() or self.servico.hoje())
        perfil = self._perfil()
        metas = self._metas()
        partes = [_("Faltam {h} horas de estudo nesta rota.").format(h=round(horas))]
        if self.com_prazo.get_active():
            fim = self._data_prazo()
            if fim is None:
                partes.append(_("Digite a data no formato {formato}.").format(formato=datas.formato()))
            elif fim < hoje:
                partes.append(_("A data já passou."))
            else:
                plano = plano_ate(perfil, metas, horas, hoje, fim)
                if not plano.dias_com_meta:
                    partes.append(_("Até lá não há nenhum dia com meta de estudo."))
                else:
                    partes.append(
                        ngettext(
                            "É {dias} dia com meta até lá: precisa de {min} nesse dia.",
                            "São {dias} dias com meta até lá: precisa de {min} por dia de estudo.",
                            plano.dias_com_meta,
                        ).format(dias=plano.dias_com_meta, min=duracao(plano.minutos_por_dia))
                    )
                    if plano.minutos_do_perfil < horas * 60:
                        partes.append(_("Isso passa das metas que você definiu; aumente as metas ou o prazo."))
        else:
            fim = termino_no_ritmo(perfil, metas, horas, hoje)
            if fim is None:
                partes.append(_("Com as metas atuais a rota não termina; defina metas maiores que zero."))
            else:
                partes.append(_("Cumprindo as metas, você termina por volta de {data}.").format(data=datas.br(fim)))
        self.conta.set_text(" ".join(partes))

    def _passo_jogo(self) -> Gtk.Widget:
        p = self._pagina(
            _("Modo jogo"),
            _(
                "Com o modo jogo, cada sessão rende XP e moedas, cada fase termina num chefão e há conquistas e "
                "uma loja. Sem ele, o app mostra só o progresso, as metas e as revisões."
            ),
        )
        g = Adw.PreferencesGroup()
        self.jogo = Adw.SwitchRow(
            title=_("Modo jogo"),
            subtitle=_("XP, moedas, loja, chefões e conquistas"),
            active=bool(self.servico.config["geral"].get("modo_jogo", True)),
        )
        g.add(self.jogo)
        p.append(g)
        return p

    def _passo_resumo(self) -> Gtk.Widget:
        p = self._pagina(_("Tudo pronto"), _("Confira e toque em Começar."))
        self.g_resumo = Adw.PreferencesGroup()
        p.append(self.g_resumo)
        self._linhas_resumo: list[Gtk.Widget] = []
        return p

    def _montar_resumo(self) -> None:
        for linha in self._linhas_resumo:
            self.g_resumo.remove(linha)
        rid = self.seletor.escolhida
        nome = next((r.nome for r in self._catalogo() if r.id == rid), rid)
        rotinas = {
            "fixa": _("Escala fixa {ciclo}").format(ciclo=self._ciclo_escolhido()),
            "irregular": _("Escala irregular: pintar o mês na Agenda"),
            "ics": _("Agenda online: configurar a seguir"),
        }
        prazo = self._data_prazo()
        itens = [
            (_("Idioma"), dict(IDIOMAS).get(self.idioma, self.idioma)),
            (_("Rota"), nome),
            (_("Rotina"), rotinas[self.rotina]),
            (_("Início"), self.inicio.get_text()),
            (_("Prazo"), datas.br(prazo) if self.com_prazo.get_active() and prazo else _("No meu ritmo")),
            (_("Modo jogo"), _("Ligado") if self.jogo.get_active() else _("Desligado")),
        ]
        self._linhas_resumo = []
        for titulo, valor in itens:
            linha = Adw.ActionRow(use_markup=False, title=titulo, subtitle=valor)
            linha.add_css_class("property")
            self.g_resumo.add(linha)
            self._linhas_resumo.append(linha)

    def _erro_do_passo(self) -> str:
        nome = self.passos[self.indice][0]
        if nome == "rota" and not self.seletor.escolhida:
            return _("Escolha uma rota para continuar.")
        if nome == "detalhe" and self.rotina == "fixa" and self._inicio_ciclo() is None:
            return _("Digite o primeiro dia de trabalho no formato {formato}.").format(formato=datas.formato())
        if nome == "prazo":
            if self._data_inicio() is None:
                return _("Digite a data de início no formato {formato}.").format(formato=datas.formato())
            if self.com_prazo.get_active():
                prazo = self._data_prazo()
                if prazo is None:
                    return _("Digite o prazo no formato {formato} ou escolha No meu ritmo.").format(
                        formato=datas.formato()
                    )
                if prazo < date.today():
                    return _("O prazo já passou. Escolha uma data a partir de hoje.")
        return ""

    def _ir(self, passo: int) -> None:
        if passo > 0:
            erro = self._erro_do_passo()
            if erro:
                self.etapa.set_text(erro)
                return
            if self.indice == len(self.passos) - 1:
                self._concluir()
                return
        self.indice = max(0, min(len(self.passos) - 1, self.indice + passo))
        self.pilha.set_transition_type(
            Gtk.StackTransitionType.SLIDE_LEFT if passo > 0 else Gtk.StackTransitionType.SLIDE_RIGHT
        )
        self._mostrar()

    def _mostrar(self) -> None:
        nome = self.passos[self.indice][0]
        if nome == "prazo":
            self._atualizar_prazo()
        if nome == "resumo":
            self._montar_resumo()
        self.pilha.set_visible_child_name(nome)
        self.voltar.set_sensitive(self.indice > 0)
        ultimo = self.indice == len(self.passos) - 1
        self.avancar.set_label(_("Começar") if ultimo else _("Próximo"))
        self.etapa.set_text(_("Passo {n} de {total}").format(n=self.indice + 1, total=len(self.passos)))

    def _concluir(self) -> None:
        if self.rotina == "fixa" and mod_config.ARQ_ESCALA.exists() and not self._mesma_escala():
            confirmar(
                self,
                _("Substituir a escala?"),
                _("Já existe um arquivo de escala ({arq}). Ele será trocado pelo ciclo escolhido.").format(
                    arq=mod_config.ARQ_ESCALA
                ),
                _("Substituir"),
                self._gravar,
                destrutivo=True,
            )
            return
        self._gravar()

    def _mesma_escala(self) -> bool:
        try:
            atual = perfil_de_dados(tomllib.loads(mod_config.ARQ_ESCALA.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return False
        return atual == self._perfil()

    def _gravar(self) -> None:
        if self.janela.sessao.ativa:
            self.janela.mostrar_toast(_("Termine a sessão antes de começar a rota."))
            return
        cfg = self.servico.config
        g = cfg.dados["geral"]
        g["idioma"] = self.idioma
        g["inicio"] = (self._data_inicio() or cfg.inicio).isoformat()
        prazo = self._data_prazo()
        g["prazo"] = prazo.isoformat() if self.com_prazo.get_active() and prazo else ""
        g["boas_vindas"] = True
        if self.rotina == "fixa":
            perfil = self._perfil()
            for tid in self.spins:
                cfg.dados["metas"].pop(tid, None)
            arq = mod_config.ARQ_ESCALA
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp = arq.with_suffix(".tmp")
            tmp.write_text(perfil_para_toml(perfil), encoding="utf-8")
            tmp.replace(arq)
        cfg.salvar()
        if self.rotina == "fixa":
            self.servico.recarregar_escala()
        rid = self.seletor.escolhida
        jogo = self.jogo.get_active()
        rotina = self.rotina
        janela = self.janela
        self.close()
        janela.trocar_rota(rid)
        if jogo != bool(cfg["geral"].get("modo_jogo", True)):
            janela.trocar_modo_jogo(jogo)
        if rotina == "irregular":
            janela.ir("agenda", pintar=True)
        elif rotina == "ics":
            janela.configurar_agenda()


class DialogoRota(Adw.Dialog):
    def __init__(self, janela, ao_trocar=None):
        super().__init__(title=_("Trocar rota"), content_width=600, content_height=620)
        self.janela = janela
        self.ao_trocar = ao_trocar
        servico = janela.servico
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        hb.pack_start(botao(_("Cancelar"), ao_clicar=self.close))
        self.trocar = botao(_("Trocar"), "suggested-action", ao_clicar=self._trocar)
        self.trocar.set_sensitive(False)
        hb.pack_end(self.trocar)
        tv.add_top_bar(hb)
        corpo = vbox(14, margin_start=24, margin_end=24, margin_top=12, margin_bottom=24)
        corpo.append(
            rotulo(
                _("O progresso da rota atual fica guardado: se voltar para ela, tudo estará como deixou."),
                "sutil",
                wrap=True,
            )
        )
        atual = servico.curriculo.rota
        self.seletor = SeletorRota(
            servico.catalogo(),
            atual,
            ao_escolher=lambda rid: self.trocar.set_sensitive(rid != atual),
            janela=janela,
            fonte=servico.catalogo,
        )
        corpo.append(self.seletor)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sw.set_child(corpo)
        tv.set_content(sw)
        self.set_child(tv)

    def _trocar(self) -> None:
        rid = self.seletor.escolhida
        self.close()
        if self.janela.trocar_rota(rid) and self.ao_trocar:
            self.ao_trocar()
