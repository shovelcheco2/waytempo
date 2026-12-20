from __future__ import annotations

import shutil
from datetime import date
from gettext import gettext as _
from pathlib import Path

from gi.repository import Adw, Gio, Gtk

from ..core import datas
from ..i18n import N_
from ..integracoes import ferramentas
from .comum import botao, confirmar, hbox, limpar, rolavel, rotulo, vbox

STATUS = {"feita": N_("Feita"), "pendente": N_("Pendente"), "manual": N_("Terminar manualmente")}


class PaginaBiblioteca(Gtk.Box):
    titulo = N_("Biblioteca")
    icone = "folder-documents-symbolic"

    def __init__(self, janela):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.janela = janela
        self.servico = janela.servico
        self.corpo = vbox(18)
        self.append(rolavel(self.corpo, 900))

    def atualizar(self) -> None:
        limpar(self.corpo)
        s = self.servico
        e = s.estado
        cab = hbox(8)
        cab.append(rotulo(_("Biblioteca"), "titulo-dia", hexpand=True))
        cab.append(
            botao(
                _("Abrir pasta de estudos"),
                "flat",
                icone="folder-open-symbolic",
                ao_clicar=lambda: ferramentas.abrir_url(s.pasta_estudos.as_uri()),
            )
        )
        self.corpo.append(cab)

        g = Adw.PreferencesGroup(
            title=_("Materiais para ler offline"),
            description=_("Só downloads gratuitos e legais, com a licença indicada."),
        )
        for t in s.curriculo.topicos():
            for d in t.downloads:
                destino = s.material(t, d.arquivo)
                row = Adw.ActionRow(
                    use_markup=False,
                    title=d.titulo,
                    subtitle=_("Fase {fase} · {licenca}").format(fase=t.fase, licenca=d.licenca),
                )
                if destino.exists():
                    b = botao(_("Abrir"), "flat", ao_clicar=lambda p=destino: ferramentas.abrir_url(p.as_uri()))
                else:
                    b = botao(_("Ver no tópico"), "flat", ao_clicar=lambda tid=t.id: self.janela.abrir_topico(tid))
                b.set_valign(Gtk.Align.CENTER)
                row.add_suffix(b)
                g.add(row)
        self.corpo.append(g)

        g = Adw.PreferencesGroup(title=_("Certificados"))
        add = botao(_("Adicionar"), "flat", icone="list-add-symbolic", ao_clicar=self._novo_certificado)
        g.set_header_suffix(add)
        if not e.certificados:
            g.add(
                Adw.ActionRow(
                    use_markup=False,
                    title=_("Nenhum certificado ainda"),
                    subtitle=_("Adicione os certificados dos cursos que concluir."),
                )
            )
        for c in e.certificados:
            row = Adw.ActionRow(
                use_markup=False,
                title=c["nome"],
                subtitle=f"{c.get('emissor', '')} · {datas.br(date.fromisoformat(c['data']))}",
            )
            if c.get("arquivo"):
                b = Gtk.Button(
                    icon_name="document-open-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Abrir arquivo")
                )
                b.add_css_class("flat")
                b.connect(
                    "clicked",
                    lambda *_, a=c["arquivo"]: ferramentas.abrir_url((s.config.pasta("certificados") / a).as_uri()),
                )
                row.add_suffix(b)
            rm = Gtk.Button(
                icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Remover do registro")
            )
            rm.add_css_class("flat")
            rm.connect(
                "clicked",
                lambda *_, cc=c: confirmar(
                    self,
                    _("Remover certificado?"),
                    _("O arquivo continua na pasta Certificados."),
                    _("Remover"),
                    lambda: s.evento("certificado_removido", {"id": cc["id"]}),
                    destrutivo=True,
                ),
            )
            row.add_suffix(rm)
            g.add(row)
        self.corpo.append(g)

        if not s.curriculo.cursos:
            return
        g = Adw.PreferencesGroup(
            title=_("Inscrições"),
            description=_(
                "Login, senha, código e CAPTCHA são sempre seus. "
                "Nada pago é aceito: se só houver opção paga, fica pendente."
            ),
        )
        for curso in s.curriculo.cursos:
            atual = e.inscricoes.get(curso.id, {}).get("status", "pendente")
            row = Adw.ComboRow(
                title=curso.nome, subtitle=curso.nota, model=Gtk.StringList.new([_(v) for v in STATUS.values()])
            )
            row.set_subtitle_lines(3)
            row.set_selected(list(STATUS).index(atual))
            row.connect("notify::selected", lambda r, *_, c=curso.id: self._status(c, list(STATUS)[r.get_selected()]))
            b = Gtk.Button(
                icon_name="adw-external-link-symbolic",
                valign=Gtk.Align.CENTER,
                tooltip_text=_("Abrir página de inscrição"),
            )
            b.add_css_class("flat")
            b.connect("clicked", lambda *_, u=curso.url: ferramentas.abrir_url(u))
            row.add_suffix(b)
            g.add(row)
        self.corpo.append(g)

    def _status(self, curso: str, status: str) -> None:
        if self.servico.estado.inscricoes.get(curso, {}).get("status", "pendente") != status:
            self.servico.evento("inscricao", {"curso": curso, "status": status})

    def _novo_certificado(self) -> None:
        DialogoCertificado(self.janela).present(self.janela)


class DialogoCertificado(Adw.Dialog):
    def __init__(self, janela):
        super().__init__(title=_("Novo certificado"), content_width=520)
        self.janela = janela
        self.arquivo = None
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        hb.pack_start(botao(_("Cancelar"), ao_clicar=self.close))
        hb.pack_end(botao(_("Salvar"), "suggested-action", ao_clicar=self._salvar))
        tv.add_top_bar(hb)
        g = Adw.PreferencesGroup(margin_top=12, margin_bottom=18, margin_start=18, margin_end=18)
        self.nome = Adw.EntryRow(title=_("Nome do curso"))
        self.emissor = Adw.EntryRow(title=_("Emissor"))
        self.data = Adw.EntryRow(
            title=_("Data ({formato})").format(formato=datas.formato()), text=datas.br(date.today())
        )
        self.r_arq = Adw.ActionRow(use_markup=False, title=_("Arquivo"), subtitle=_("PDF ou imagem"))
        self.r_arq.add_suffix(botao(_("Escolher"), "flat", ao_clicar=self._escolher))
        for w in (self.nome, self.emissor, self.data, self.r_arq):
            g.add(w)
        tv.set_content(g)
        self.set_child(tv)

    def _escolher(self) -> None:
        d = Gtk.FileDialog(title=_("Arquivo do certificado"))
        f = Gtk.FileFilter(name=_("PDF e imagens"))
        for m in ("application/pdf", "image/png", "image/jpeg"):
            f.add_mime_type(m)
        lista = Gio.ListStore.new(Gtk.FileFilter)
        lista.append(f)
        d.set_filters(lista)
        d.open(self.janela, None, self._escolheu)

    def _escolheu(self, d, res) -> None:
        try:
            f = d.open_finish(res)
        except Exception:
            return
        self.arquivo = f.get_path()
        self.r_arq.set_subtitle(f.get_basename())

    def _salvar(self) -> None:
        s = self.janela.servico
        nome = self.nome.get_text().strip()
        try:
            dia = datas.ler(self.data.get_text())
        except ValueError:
            self.janela.mostrar_toast(_("Data inválida. Use {formato}.").format(formato=datas.formato()))
            return
        if not nome:
            self.janela.mostrar_toast(_("Dê um nome ao certificado."))
            return
        arq = ""
        if self.arquivo:
            pasta = s.config.pasta("certificados")
            pasta.mkdir(parents=True, exist_ok=True)
            origem = Path(self.arquivo)
            destino = pasta / origem.name
            if origem.resolve() != destino.resolve():
                shutil.copy2(origem, destino)
            arq = destino.name
        s.evento(
            "certificado",
            {"nome": nome, "emissor": self.emissor.get_text().strip(), "data": dia.isoformat(), "arquivo": arq},
        )
        self.janela.mostrar_toast(_("Certificado registrado."))
        self.close()
