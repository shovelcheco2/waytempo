from __future__ import annotations

import threading
from gettext import gettext as _
from pathlib import Path

from gi.repository import Adw, GLib, Gtk

from ..integracoes import agenda, chaveiro, github
from .comum import botao, modo_jogo, rotulo, vbox


class DialogoRepo(Adw.Dialog):
    def __init__(self, janela, fid: int):
        super().__init__(title=_("Repositório da Fase {n}").format(n=fid), content_width=560)
        self.janela, self.fid = janela, fid
        self.servico = janela.servico
        fase = self.servico.curriculo.fase(fid)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        corpo = vbox(14, margin_top=6, margin_bottom=20, margin_start=18, margin_end=18)
        corpo.append(
            rotulo(
                _("O Waytempo lê os commits desse repositório pelo GitHub CLI (XP e requisitos automáticos do chefão).")
                if modo_jogo(self.servico)
                else _(
                    "O Waytempo lê os commits desse repositório pelo GitHub CLI (requisitos automáticos do projeto)."
                ),
                "sutil",
                wrap=True,
            )
        )

        g = Adw.PreferencesGroup(title=_("Usar um que já existe"))
        self.combo = Adw.ComboRow(title=_("Repositório"), model=Gtk.StringList.new([_("Carregando…")]), sensitive=False)
        g.add(self.combo)
        self.manual = Adw.EntryRow(title=_("Repositório (dono/nome)"), visible=False)
        g.add(self.manual)
        self.pasta = Adw.EntryRow(
            title=_("Pasta local (opcional)"),
            text=self.servico.config["projetos"].get(self.servico.curriculo.chave_fase(fid), ""),
        )
        g.add(self.pasta)
        b = botao(_("Vincular"), "suggested-action", ao_clicar=self._vincular)
        b.set_halign(Gtk.Align.END)
        corpo.append(g)
        corpo.append(b)

        self.g_criar = g2 = Adw.PreferencesGroup(
            title=_("Criar um novo, privado"), description=_("Cria no GitHub com README e clona na pasta de projetos.")
        )
        nome_padrao = self.servico.curriculo.repositorios.get(fid, f"fase-{fid}")
        self.nome = Adw.EntryRow(title=_("Nome"), text=nome_padrao)
        g2.add(self.nome)
        corpo.append(g2)
        self.b_criar = botao(_("Criar repositório privado"), ao_clicar=self._criar)
        self.b_criar.set_halign(Gtk.Align.END)
        self.b_criar.set_sensitive(False)
        corpo.append(self.b_criar)
        self.desc = _("Projeto da Fase {n}: {nome}").format(n=fid, nome=fase.chefao.nome if fase.chefao else fase.nome)

        tv.set_content(corpo)
        self.set_child(tv)
        self.repos: list[str] = []
        threading.Thread(target=self._carregar, daemon=True).start()

    def _carregar(self) -> None:
        ok = github.disponivel()
        repos = [r["nameWithOwner"] for r in github.repos()] if ok else []
        GLib.idle_add(self._carregou, ok, repos)

    def _carregou(self, ok: bool, repos: list[str]) -> None:
        if not ok:
            self.combo.set_visible(False)
            self.manual.set_visible(True)
            self.g_criar.set_description(_("Requer o GitHub CLI (gh) com login"))
            self.nome.set_sensitive(False)
            return
        self.b_criar.set_sensitive(True)
        self.repos = repos
        self.combo.set_model(Gtk.StringList.new(repos or [_("Nenhum repositório")]))
        self.combo.set_sensitive(bool(repos))
        atual = self.servico.estado.repos.get(self.fid)
        if atual in repos:
            self.combo.set_selected(repos.index(atual))

    def _vincular(self) -> None:
        if self.manual.get_visible():
            repo = self.manual.get_text().strip().strip("/")
            if repo.count("/") != 1 or "" in repo.split("/") or " " in repo:
                self.janela.mostrar_toast(_("Escreva o repositório como dono/nome."))
                return
        elif self.repos:
            repo = self.repos[self.combo.get_selected()]
        else:
            return
        pasta = self.pasta.get_text().strip()
        if pasta and not Path(pasta).expanduser().is_dir():
            self.janela.mostrar_toast(_("Essa pasta não existe."))
            return
        self.servico.vincular_repo(self.fid, repo, str(Path(pasta).expanduser()) if pasta else "")
        self.janela.mostrar_toast(_("Fase {n} vinculada a {repo}").format(n=self.fid, repo=repo))
        self.janela.sincronizar()
        self.close()

    def _criar(self) -> None:
        nome = self.nome.get_text().strip()
        if not nome:
            return
        self.b_criar.set_sensitive(False)
        self.b_criar.set_label(_("Criando…"))
        pai = self.servico.config.pasta("projetos")
        pai.mkdir(parents=True, exist_ok=True)

        def trabalho():
            ok, msg = github.criar(nome, self.desc, str(pai))
            usuario = github.usuario() if ok else ""
            GLib.idle_add(fim, ok, msg, usuario)

        def fim(ok, msg, usuario):
            if not ok:
                self.janela.mostrar_toast(
                    _("Não deu: {erro}").format(erro=msg.splitlines()[-1] if msg else _("erro")), 6
                )
                self.b_criar.set_sensitive(True)
                self.b_criar.set_label(_("Criar repositório privado"))
                return
            self.servico.vincular_repo(self.fid, f"{usuario}/{nome}", str(pai / nome))
            self.janela.mostrar_toast(_("Criado e clonado em {pasta}").format(pasta=pai / nome))
            self.close()

        threading.Thread(target=trabalho, daemon=True).start()


class DialogoAgenda(Adw.Dialog):
    def __init__(self, janela):
        super().__init__(title=_("Agenda"), content_width=560)
        self.janela = janela
        self.servico = janela.servico
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        corpo = vbox(14, margin_top=6, margin_bottom=20, margin_start=18, margin_end=18)
        corpo.append(
            rotulo(
                _(
                    "O Waytempo lê só as exceções da escala (os códigos do seu perfil) pelo endereço secreto iCal da agenda. "
                    "No Google Agenda: Configurações → sua agenda → Integrar agenda → “Endereço secreto no formato iCal”. "
                    "O endereço fica no chaveiro do GNOME, nunca em arquivo."
                ),
                "sutil",
                wrap=True,
            )
        )
        g = Adw.PreferencesGroup()
        self.ativa = Adw.SwitchRow(title=_("Usar a agenda"), active=bool(self.servico.config["escala"]["agenda_ativa"]))
        g.add(self.ativa)
        self.url = Adw.PasswordEntryRow(title=_("Endereço secreto iCal"))
        if chaveiro.ler("agenda_ics"):
            self.url.set_title(_("Endereço secreto iCal (já guardado; cole outro para trocar)"))
        g.add(self.url)
        corpo.append(g)
        linha = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        linha.append(botao(_("Esquecer endereço"), "flat", ao_clicar=self._esquecer))
        linha.append(botao(_("Salvar"), "suggested-action", ao_clicar=self._salvar))
        corpo.append(linha)
        tv.set_content(corpo)
        self.set_child(tv)

    def _salvar(self) -> None:
        url = self.url.get_text().strip()
        if url:
            problema = agenda.problema_url(url)
            if problema:
                self.janela.mostrar_toast(problema, 6)
                return
            if not chaveiro.gravar("agenda_ics", url):
                self.janela.mostrar_toast(_("Não consegui gravar no chaveiro do GNOME."))
                return
        self.servico.config.definir("escala", "agenda_ativa", self.ativa.get_active())
        self.janela.sincronizar()
        self.janela.mostrar_toast(_("Agenda configurada. Lendo eventos…"))
        self.close()

    def _esquecer(self) -> None:
        chaveiro.apagar("agenda_ics")
        self.servico.config.definir("escala", "agenda_ativa", False)
        self.janela.mostrar_toast(_("Endereço apagado do chaveiro."))

        self.close()
