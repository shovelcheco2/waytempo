from __future__ import annotations

import os
import subprocess
import threading
from datetime import date
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from ..config import RAIZ_APP
from ..core import datas
from ..core.catalogo import e_do_usuario
from ..i18n import N_
from ..integracoes import ferramentas, git_estudos, github
from ..integracoes.processo import tem
from .assistente import nome_idioma
from .comum import botao, confirmar, modo_jogo
from .inicio import aviso_opcional
from .rotas import GrupoIA

_NOMES_ATALHOS = {
    "sessao": N_("Iniciar ou encerrar sessão"),
    "pausar": N_("Pausar ou retomar"),
    "terminal": N_("Abrir terminal na pasta do projeto"),
    "vscode": N_("Abrir o editor na pasta do projeto"),
    "novo-cartao": N_("Novo cartão"),
    "preferencias": N_("Preferências"),
    "sincronizar": N_("Sincronizar"),
}

SCRIPT_SETUP = RAIZ_APP / "scripts" / "setup-ambiente.sh"


class Preferencias(Adw.PreferencesDialog):
    def __init__(self, janela):
        super().__init__(title=_("Preferências"), search_enabled=True)
        self.janela = janela
        self.servico = janela.servico
        self.cfg = janela.servico.config
        self.add(self._estudo())
        self.add(self._integracoes())
        self.add(self._ferramentas())
        self.connect("closed", lambda *_: self.servico.mudou())

    def _spin(self, titulo, sub, secao, chave, minimo, maximo, passo=5, padrao=0):
        r = Adw.SpinRow.new_with_range(minimo, maximo, passo)
        r.set_title(titulo)
        if sub:
            r.set_subtitle(sub)
        r.set_value(int(self.cfg[secao].get(chave, padrao)))
        r.connect("notify::value", lambda w, *_: self.cfg.definir(secao, chave, int(w.get_value())))
        return r

    def _switch(self, titulo, sub, secao, chave):
        r = Adw.SwitchRow(title=titulo, subtitle=sub, active=bool(self.cfg[secao][chave]))
        r.connect("notify::active", lambda w, *_: self.cfg.definir(secao, chave, w.get_active()))
        return r

    def _estudo(self) -> Adw.PreferencesPage:
        p = Adw.PreferencesPage(title=_("Estudo"), icon_name="alarm-symbolic")
        self.g_rota = Adw.PreferencesGroup(title=_("Rota"))
        self._linhas_rota: list[Gtk.Widget] = []
        self._montar_rota()
        p.add(self.g_rota)
        p.add(GrupoIA(self.janela))
        g = Adw.PreferencesGroup(
            title=_("Meta diária por tipo de dia"),
            description=" ".join(filter(None, [_("Em minutos."), aviso_opcional(self.servico.perfil)])),
        )
        for tipo in self.servico.perfil.tipos:
            g.add(self._spin(tipo.nome, "", "metas", tipo.id, 0, 600, padrao=tipo.meta))
        p.add(g)
        g = Adw.PreferencesGroup()
        jogo = Adw.SwitchRow(
            title=_("Modo jogo"),
            subtitle=_("XP, moedas, loja, chefões e conquistas"),
            active=modo_jogo(self.servico),
        )
        jogo.connect("notify::active", lambda w, *_: self.janela.trocar_modo_jogo(w.get_active()))
        g.add(jogo)
        p.add(g)
        g = Adw.PreferencesGroup(
            title=_("Pomodoro"), description=_("O modo livre conta o tempo e sugere uma pausa de 1/5 do bloco.")
        )
        g.add(self._spin(_("Foco"), _("minutos"), "pomodoro", "foco", 5, 120))
        g.add(self._spin(_("Pausa curta"), _("minutos"), "pomodoro", "pausa_curta", 1, 30, 1))
        g.add(self._spin(_("Pausa longa"), _("minutos"), "pomodoro", "pausa_longa", 5, 60))
        g.add(self._spin(_("Blocos até a pausa longa"), "", "pomodoro", "ciclos", 2, 8, 1))
        p.add(g)
        g = Adw.PreferencesGroup(title=_("Escala"))
        g.add(
            self._switch(
                _("Feriados nacionais"), _("Dias de trabalho viram folga nos feriados nacionais"), "escala", "feriados"
            )
        )
        g.add(
            self._switch(
                _("Carnaval e Corpus Christi"), _("Pontos facultativos também viram folga"), "escala", "facultativos"
            )
        )
        r = Adw.ActionRow(
            use_markup=False, title=_("Agenda"), subtitle=_("Endereço secreto iCal, guardado no chaveiro")
        )
        b = botao(_("Configurar"), "flat", ao_clicar=self.janela.configurar_agenda)
        b.set_valign(Gtk.Align.CENTER)
        r.add_suffix(b)
        g.add(r)
        inicio = Adw.EntryRow(
            title=_("Início oficial da trilha ({formato})").format(formato=datas.formato()),
            text=datas.br(self.cfg.inicio),
            show_apply_button=True,
        )
        inicio.connect("apply", self._inicio)
        g.add(inicio)
        prazo = Adw.EntryRow(
            title=_("Prazo ({formato}; vazio = no seu ritmo)").format(formato=datas.formato()),
            text=datas.br(self.cfg.prazo) if self.cfg.prazo else "",
            show_apply_button=True,
        )
        prazo.connect("apply", self._prazo)
        g.add(prazo)
        p.add(g)
        silenciosos = [t.nome.lower() for t in self.servico.perfil.tipos if t.silencioso]
        g = Adw.PreferencesGroup(
            title=_("Notificações"),
            description=_("Lembretes gentis. Nenhum em dia de {tipos}.").format(tipos=", ".join(silenciosos))
            if silenciosos
            else _("Lembretes gentis."),
        )
        g.add(
            self._switch(_("Notificações"), _("Fim de bloco, lembrete da noite e revisões"), "notificacoes", "ativas")
        )
        hora = Adw.EntryRow(
            title=_("Lembrete da meta (HH:MM)"), text=self.cfg["notificacoes"]["lembrete_hora"], show_apply_button=True
        )
        hora.connect("apply", lambda w: self.cfg.definir("notificacoes", "lembrete_hora", w.get_text().strip()))
        g.add(hora)
        g.add(
            self._spin(
                _("Avisar revisões a partir de"), _("cartões pendentes"), "notificacoes", "revisoes_minimo", 1, 100, 1
            )
        )
        g.add(
            self._spin(
                _("Lembrar de commit depois de"),
                _("dias sem commit no projeto da fase"),
                "notificacoes",
                "dias_sem_commit",
                1,
                14,
                1,
            )
        )
        p.add(g)
        return p

    def _montar_rota(self) -> None:
        for linha in self._linhas_rota:
            self.g_rota.remove(linha)
        cur = self.servico.curriculo
        o = cur.origem
        r = Adw.ActionRow(use_markup=False, title=cur.nome, subtitle=cur.descricao)
        r.set_subtitle_lines(3)
        b = botao(_("Trocar rota"), "flat", ao_clicar=self._trocar_rota)
        b.set_valign(Gtk.Align.CENTER)
        r.add_suffix(b)
        idioma = Adw.ActionRow(
            use_markup=False, title=_("Idioma e licença"), subtitle=f"{nome_idioma(o.idioma)} · {o.licenca}"
        )
        idioma.add_css_class("property")
        linhas = [r, idioma]
        fonte = Adw.ActionRow(use_markup=False, title=_("Origem"), subtitle=o.atribuicao)
        fonte.add_css_class("property")
        fonte.set_subtitle_lines(0)
        if o.fonte_url:
            fonte.set_activatable(True)
            fonte.set_tooltip_text(o.fonte_url)
            fonte.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            fonte.connect("activated", lambda *_: ferramentas.abrir_url(o.fonte_url))
        linhas.append(fonte)
        if e_do_usuario(cur.rota):
            from .rotas import DialogoPreparar

            prep = Adw.ActionRow(
                use_markup=False,
                title=_("Preparar rota"),
                subtitle=_("Reorganiza a rota importada com o serviço configurado em IA (opcional)."),
            )
            prep.set_subtitle_lines(0)
            b = botao(
                _("Preparar…"),
                ao_clicar=lambda: DialogoPreparar(
                    self.janela, cur.rota, ao_aceitar=lambda _r: self._montar_rota()
                ).present(self),
            )
            b.set_valign(Gtk.Align.CENTER)
            prep.add_suffix(b)
            linhas.append(prep)
        for linha in linhas:
            self.g_rota.add(linha)
        self._linhas_rota = linhas

    def _trocar_rota(self) -> None:
        from .assistente import DialogoRota

        DialogoRota(self.janela, ao_trocar=self._montar_rota).present(self)

    def _inicio(self, w) -> None:
        try:
            d = datas.ler(w.get_text())
        except ValueError:
            self.add_toast(Adw.Toast(title=_("Data inválida. Use {formato}.").format(formato=datas.formato())))
            return
        self.cfg.definir("geral", "inicio", d.isoformat())
        w.set_text(datas.br(d))

    def _prazo(self, w) -> None:
        texto = w.get_text().strip()
        if not texto:
            self.cfg.definir("geral", "prazo", "")
            return
        try:
            d = datas.ler(texto)
        except ValueError:
            self.add_toast(Adw.Toast(title=_("Data inválida. Use {formato}.").format(formato=datas.formato())))
            return
        if d < date.today():
            self.add_toast(Adw.Toast(title=_("O prazo já passou.")))
            return
        self.cfg.definir("geral", "prazo", d.isoformat())
        w.set_text(datas.br(d))

    def _integracoes(self) -> Adw.PreferencesPage:
        p = Adw.PreferencesPage(title=_("Dados"), icon_name="folder-documents-symbolic")
        g = Adw.PreferencesGroup(title=_("Pastas"))
        for chave, nome in (
            ("estudos", _("Estudos")),
            ("anotacoes", _("Anotações")),
            ("materiais", _("Materiais")),
            ("certificados", _("Certificados")),
            ("backups", _("Backups")),
            ("projetos", _("Projetos da trilha")),
        ):
            r = Adw.ActionRow(use_markup=False, title=nome, subtitle=str(self.cfg.pasta(chave)), activatable=True)
            r.add_suffix(Gtk.Image(icon_name="folder-open-symbolic"))
            r.connect("activated", lambda _r, c=chave: ferramentas.abrir_url(self.cfg.pasta(c).as_uri()))
            g.add(r)
        p.add(g)
        tem_git = git_estudos.disponivel()
        g = Adw.PreferencesGroup(
            title=_("Sincronização entre computadores"),
            description=_(
                "A pasta Waytempo vira um repositório privado no GitHub: anotações, certificados e progresso vão juntos. "
                "Materiais e backups ficam de fora."
            )
            if tem_git
            else _("Para sincronizar entre computadores, instale o git."),
        )
        if tem_git:
            g.add(self._switch(_("Sincronizar"), _("Puxa ao abrir, envia ao fechar"), "sync", "ativo"))
        estudos = self.servico.pasta_estudos
        if git_estudos.tem_remoto(estudos):
            g.add(Adw.ActionRow(use_markup=False, title=_("Repositório"), subtitle=_("configurado")))
        elif tem_git:
            r = Adw.ActionRow(
                use_markup=False,
                title=_("Criar repositório privado “estudos”"),
                subtitle=_("No GitHub, pela sua conta do gh"),
            )
            b = botao(_("Criar"), "flat", ao_clicar=self._criar_repo)
            b.set_valign(Gtk.Align.CENTER)
            r.add_suffix(b)
            g.add(r)
            self._checar_gh(r, b)
        g.add(self._switch(_("Backup semanal"), _("Zip na pasta Backups"), "sync", "backup_semanal"))
        g.add(self._spin(_("Manter backups"), _("os mais recentes"), "sync", "manter_backups", 1, 52, 1))
        p.add(g)
        return p

    def _checar_gh(self, linha: Adw.ActionRow, b: Gtk.Button) -> None:
        def sem_gh():
            b.set_sensitive(False)
            linha.set_subtitle(_("Requer o GitHub CLI (gh) com login"))

        if not tem("gh"):
            sem_gh()
            return
        b.set_sensitive(False)

        def trabalho():
            ok = github.disponivel()
            GLib.idle_add(lambda: b.set_sensitive(True) if ok else sem_gh())

        threading.Thread(target=trabalho, daemon=True).start()

    def _criar_repo(self) -> None:
        def ok():
            pasta = self.servico.pasta_estudos

            def trabalho():
                res = git_estudos.criar(pasta)
                if res[0]:
                    GLib.idle_add(self.cfg.definir, "sync", "ativo", True)
                ultima = (res[1].splitlines() or [""])[-1][:120]
                texto = _("Pronto: {msg}").format(msg=ultima) if res[0] else _("Não deu: {erro}").format(erro=ultima)
                GLib.idle_add(lambda: self.add_toast(Adw.Toast(title=GLib.markup_escape_text(texto))))

            threading.Thread(target=trabalho, daemon=True).start()

        confirmar(
            self,
            _("Criar repositório privado?"),
            _("Cria “estudos” (privado) na sua conta do GitHub e envia a pasta Waytempo, sem Materiais e Backups."),
            _("Criar"),
            ok,
        )

    def _ferramentas(self) -> Adw.PreferencesPage:
        p = Adw.PreferencesPage(title=_("Ferramentas"), icon_name="utilities-terminal-symbolic")
        g = Adw.PreferencesGroup(
            title=_("Instaladas"),
            description=_("Faltou algo? O instalador abre num terminal visível e a senha é você quem digita."),
        )

        def checar():
            out = []
            env = {**os.environ, "PATH": os.environ.get("PATH", "") + ":" + ":".join(ferramentas.PATHS_EXTRA)}
            for _cli, nome, cmd, item in ferramentas.CLI:
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, env=env)
                    v = (r.stdout or r.stderr).strip().splitlines()[0][:60] if r.returncode == 0 else ""
                except Exception:
                    v = ""
                out.append((nome, v, item))
            GLib.idle_add(pronto, out)

        def pronto(out):
            for nome, v, item in out:
                r = Adw.ActionRow(use_markup=False, title=nome, subtitle=v or _("não encontrado"))
                if not v:
                    b = botao(
                        _("Instalar"),
                        "flat",
                        ao_clicar=lambda it=item: ferramentas.instalar(it, SCRIPT_SETUP, self.cfg.pasta("anotacoes")),
                    )
                    b.set_valign(Gtk.Align.CENTER)
                    r.add_suffix(b)
                else:
                    r.add_suffix(Gtk.Image(icon_name="object-select-symbolic"))
                g.add(r)

        threading.Thread(target=checar, daemon=True).start()
        p.add(g)
        g2 = Adw.PreferencesGroup(
            title=_("Atalhos"),
            description=_("Edite em ~/.config/waytempo/config.toml, seção [atalhos]. Ctrl+1 a Ctrl+9 trocam de tela."),
        )
        for acao, teclas in self.cfg["atalhos"].items():
            ok, chave, mods = Gtk.accelerator_parse(teclas)
            g2.add(
                Adw.ActionRow(
                    use_markup=False,
                    title=_(_NOMES_ATALHOS[acao]) if acao in _NOMES_ATALHOS else acao,
                    subtitle=Gtk.accelerator_get_label(chave, mods) if ok else teclas,
                )
            )
        p.add(g2)
        return p
