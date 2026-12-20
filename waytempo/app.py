from __future__ import annotations

import sys
from gettext import gettext as _

from . import i18n
from .config import APP_ID, DIR_DADOS


def _servico():
    from .integracoes import agenda
    from .servico import Servico

    s = Servico()
    if s.config["escala"]["agenda_ativa"]:
        s.agenda, s.agenda_status = agenda.carregar(None, DIR_DADOS / "agenda.ics", *s.agenda_janela())
    return s


def _cli(args: list[str]) -> int | None:
    if "--lembretes" in args:
        from . import lembretes

        for titulo, corpo in lembretes.verificar(_servico()):
            print(f"{titulo}: {corpo}")
        return 0
    if "--enviar" in args:
        from .integracoes import git_estudos

        s = _servico()
        if s.config["sync"]["ativo"]:
            erro = git_estudos.enviar(s.pasta_estudos)
            if erro:
                print(erro, file=sys.stderr)
                return 1
        return 0
    if "--pausar" in args:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio

        app = Gio.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        app.register(None)
        if not app.get_is_remote():
            print(_("O Waytempo não está aberto."), file=sys.stderr)
            return 1
        app.activate_action("pausar", None)
        return 0
    if "--versao" in args or "--version" in args:
        from . import __version__

        print(f"Waytempo {__version__}")
        return 0
    return None


def main(argv: list[str] | None = None) -> int:
    i18n.configurar()
    args = list(sys.argv[1:] if argv is None else argv)
    r = _cli(args)
    if r is not None:
        return r

    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib

    from .servico import Servico
    from .ui import tema

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
            GLib.set_application_name("Waytempo")
            self.janela = None

        def do_startup(self):
            Adw.Application.do_startup(self)
            tema.carregar()
            sair = Gio.SimpleAction.new("sair", None)
            sair.connect("activate", lambda *_: self.janela.close() if self.janela else self.quit())
            self.add_action(sair)
            pausar = Gio.SimpleAction.new("pausar", None)
            pausar.connect("activate", lambda *_: self.janela.pausar_global() if self.janela else None)
            self.add_action(pausar)
            self.set_accels_for_action("app.sair", ["<Ctrl>q"])
            self.set_accels_for_action("win.show-help-overlay", ["<Ctrl>question"])

        def do_activate(self):
            if self.janela is None:
                from .ui.janela import Janela

                self.janela = Janela(self, Servico())
            self.janela.present()

    return App().run([sys.argv[0]])
