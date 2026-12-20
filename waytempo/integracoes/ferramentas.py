from __future__ import annotations

import os
import shlex
import urllib.parse
from dataclasses import dataclass
from gettext import gettext as _
from pathlib import Path

from gi.repository import Gio

from ..i18n import N_
from .processo import soltar, tem


@dataclass(frozen=True)
class Ferramenta:
    id: str
    nome_original: str
    icone: str
    dica_original: str
    binario: str
    desktop: str = ""
    item_setup: str = ""
    grafica: bool = True

    @property
    def nome(self) -> str:
        return _(self.nome_original)

    @property
    def dica(self) -> str:
        return _(self.dica_original)


CATALOGO = {
    f.id: f
    for f in [
        Ferramenta(
            "vscode",
            "VS Code",
            "text-editor-symbolic",
            N_("Editor de código: abre a pasta do projeto atual"),
            "code",
            "code.desktop",
            "vscode",
        ),
        Ferramenta(
            "terminal",
            "Terminal",
            "utilities-terminal-symbolic",
            N_("Terminal (Ptyxis) na pasta do projeto atual"),
            "ptyxis",
            "org.gnome.Ptyxis.desktop",
        ),
        Ferramenta(
            "dbeaver",
            "DBeaver",
            "drive-multidisk-symbolic",
            N_("Cliente de banco de dados: abre a conexão do projeto"),
            "dbeaver",
            "dbeaver-ce.desktop",
            "dbeaver",
        ),
        Ferramenta(
            "bruno",
            "Bruno",
            "network-transmit-receive-symbolic",
            N_("Cliente de API para testar as rotas do projeto"),
            "bruno",
            "bruno.desktop",
            "bruno",
        ),
        Ferramenta(
            "obsidian",
            "Obsidian",
            "accessories-text-editor-symbolic",
            N_("Suas anotações, no mesmo vault do Waytempo"),
            "obsidian",
            "obsidian.desktop",
            "obsidian",
        ),
        Ferramenta(
            "navegador",
            N_("Navegador"),
            "web-browser-symbolic",
            N_("Abre o material do tópico atual no navegador padrão"),
            "xdg-open",
        ),
        Ferramenta(
            "docker",
            "Docker",
            "application-x-executable-symbolic",
            N_("Contêineres do projeto (docker compose ps)"),
            "docker",
            item_setup="docker",
            grafica=False,
        ),
    ]
}

CLI = [
    ("git", "git", ["git", "--version"], "base"),
    ("gh", "GitHub CLI", ["gh", "--version"], "base"),
    ("fnm", "fnm", ["fnm", "--version"], "fnm"),
    ("node", "Node.js", ["node", "--version"], "fnm"),
    ("docker", "Docker", ["docker", "--version"], "docker"),
    ("psql", "psql", ["psql", "--version"], "psql"),
    ("aws", "AWS CLI", ["aws", "--version"], "awscli"),
    ("go", "Go", ["go", "version"], "go"),
    ("exercism", "Exercism CLI", ["exercism", "version"], "exercism"),
    ("bru", "Bruno CLI", ["bru", "--version"], "bruno-cli"),
    ("code", "VS Code", ["code", "--version"], "vscode"),
    ("dbeaver", "DBeaver", ["dpkg-query", "-W", "-f=${Version}", "dbeaver-ce"], "dbeaver"),
    ("bruno", "Bruno", ["dpkg-query", "-W", "-f=${Version}", "bruno"], "bruno"),
    ("obsidian", "Obsidian", ["dpkg-query", "-W", "-f=${Version}", "obsidian"], "obsidian"),
]

PATHS_EXTRA = [
    "/usr/local/go/bin",
    str(Path.home() / "go/bin"),
    str(Path.home() / ".local/bin"),
    str(Path.home() / ".local/share/fnm/aliases/default/bin"),
]
_atual = os.environ.get("PATH", "").split(":")
os.environ["PATH"] = ":".join(_atual + [p for p in PATHS_EXTRA if p not in _atual])


def instalada(f: Ferramenta) -> bool:
    return tem(f.binario)


def comando_visivel(cmd: str) -> str:
    eco = shlex.quote(f"$ {cmd}")
    return f"printf '\\033[36m%s\\033[0m\\n' {eco}; {cmd}; printf '\\n'; exec bash"


def terminal(pasta: Path | str | None = None, comando: str | None = None, nova_janela: bool = False) -> None:
    pasta = str(pasta or Path.home())
    if not tem("ptyxis"):
        args = ["gnome-terminal", f"--working-directory={pasta}"]
        if comando:
            args += ["--", "bash", "-ic", comando_visivel(comando)]
        soltar(args)
        return
    args = ["ptyxis", "--new-window" if nova_janela else "--tab", "-d", pasta]
    if comando:
        args += ["--", "bash", "-ic", comando_visivel(comando)]
    soltar(args)


def abrir_url(url: str) -> None:
    soltar(["xdg-open", url])


def vscode(pasta: Path | str) -> None:
    soltar(["code", str(pasta)])


def obsidian(vault: Path, arquivo: Path | None = None) -> None:
    alvo = arquivo or vault
    soltar(["xdg-open", "obsidian://open?path=" + urllib.parse.quote(str(alvo))])


def abre_obsidian() -> bool:
    # O Flatpak do Obsidian não põe o binário no PATH, só registra o esquema obsidian://.
    return tem("obsidian") or Gio.AppInfo.get_default_for_uri_scheme("obsidian") is not None


def abrir_nota(vault: Path, arquivo: Path) -> None:
    if abre_obsidian():
        obsidian(vault, arquivo)
    else:
        soltar(["xdg-open", str(arquivo)])


def dbeaver(
    nome: str, banco: str = "app", usuario: str = "postgres", senha_no_compose: bool = True, porta: int = 5432
) -> None:
    con = f"driver=postgresql|host=localhost|port={porta}|database={banco}|user={usuario}|name={nome}|connect=false|save=true"
    soltar(["dbeaver", "-con", con])


def bruno() -> None:
    soltar(["bruno"])


def abrir(fid: str, pasta: Path | None = None, url: str | None = None, vault: Path | None = None) -> None:
    if fid == "vscode":
        vscode(pasta or Path.home())
    elif fid == "terminal":
        terminal(pasta)
    elif fid == "dbeaver":
        soltar(["dbeaver"])
    elif fid == "bruno":
        bruno()
    elif fid == "obsidian":
        obsidian(vault or Path.home())
    elif fid == "navegador":
        abrir_url(url or "https://roadmap.sh")
    elif fid == "docker":
        terminal(pasta, "docker compose ps")


def instalar(item: str, script: Path, anotacoes: Path) -> None:
    comando = f"WAYTEMPO_ANOTACOES={shlex.quote(str(anotacoes))} {shlex.quote(str(script))} --item {shlex.quote(item)}"
    terminal(script.parent.parent, comando, nova_janela=True)
