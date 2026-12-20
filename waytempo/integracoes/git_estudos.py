from __future__ import annotations

import socket
from datetime import datetime
from gettext import gettext as _
from pathlib import Path

from ..core import datas
from .processo import rodar, tem

IGNORAR = "Materiais/\nBackups/\n*.parcial\n**/.obsidian/workspace*.json\n**/.trash/\n"


def disponivel() -> bool:
    return tem("git")


def eh_repo(pasta: Path) -> bool:
    return (pasta / ".git").exists()


def tem_remoto(pasta: Path) -> bool:
    return (
        disponivel() and eh_repo(pasta) and bool(rodar(["git", "-C", str(pasta), "remote"], timeout=10).stdout.strip())
    )


def puxar(pasta: Path) -> str | None:
    if not tem_remoto(pasta):
        return None
    r = rodar(["git", "-C", str(pasta), "pull", "--rebase", "--autostash", "-q"], timeout=60)
    return None if r.returncode == 0 else (r.stderr.strip().splitlines() or [_("falha no pull")])[-1]


def enviar(pasta: Path) -> str | None:
    if not disponivel() or not eh_repo(pasta):
        return None
    garantir_identidade(pasta)
    rodar(["git", "-C", str(pasta), "add", "-A"], timeout=30)
    if rodar(["git", "-C", str(pasta), "diff", "--cached", "--quiet"], timeout=30).returncode != 0:
        quando = f"{datas.br(datetime.now().date())} {datetime.now():%H:%M}"
        msg = _("Progresso e anotações ({maquina}, {quando})").format(maquina=socket.gethostname(), quando=quando)
        r = rodar(["git", "-C", str(pasta), "commit", "-q", "-m", msg], timeout=30)
        if r.returncode != 0:
            return r.stderr.strip() or _("falha no commit")
    if tem_remoto(pasta):
        r = rodar(["git", "-C", str(pasta), "push", "-q"], timeout=60)
        if r.returncode != 0:
            return (r.stderr.strip().splitlines() or [_("falha no push")])[-1]
    return None


def garantir_identidade(pasta: Path) -> None:
    if not disponivel() or rodar(["git", "-C", str(pasta), "config", "user.email"], timeout=10).stdout.strip():
        return
    r = rodar(["gh", "api", "user", "--jq", ".id, .login"], timeout=20) if tem("gh") else None
    if r and r.returncode == 0 and len(r.stdout.split()) == 2:
        uid, login = r.stdout.split()
        rodar(["git", "-C", str(pasta), "config", "user.name", login], timeout=10)
        rodar(["git", "-C", str(pasta), "config", "user.email", f"{uid}+{login}@users.noreply.github.com"], timeout=10)


def criar(pasta: Path, nome: str = "estudos") -> tuple[bool, str]:
    if not disponivel():
        return False, _("Git não encontrado.")
    if not tem("gh"):
        return False, _("GitHub CLI não encontrado.")
    pasta.mkdir(parents=True, exist_ok=True)
    gi = pasta / ".gitignore"
    if not gi.exists():
        gi.write_text(IGNORAR, encoding="utf-8")
    if not eh_repo(pasta):
        r = rodar(["git", "-C", str(pasta), "init", "-q", "-b", "main"], timeout=20)
        if r.returncode != 0:
            return False, r.stderr.strip()
    garantir_identidade(pasta)
    gi.write_text(IGNORAR, encoding="utf-8")
    rodar(["git", "-C", str(pasta), "rm", "-r", "-q", "--cached", "."], timeout=30)
    rodar(["git", "-C", str(pasta), "add", "-A"], timeout=30)
    tem_commit = rodar(["git", "-C", str(pasta), "rev-parse", "HEAD"], timeout=10).returncode == 0
    if not tem_commit:
        r = rodar(["git", "-C", str(pasta), "commit", "-q", "-m", _("Início dos estudos")], timeout=30)
        if r.returncode != 0:
            return False, (r.stderr or r.stdout).strip() or _("falha no commit")
    if tem_remoto(pasta):
        return True, _("Repositório já tinha remoto.")
    r = rodar(
        [
            "gh",
            "repo",
            "create",
            nome,
            "--private",
            "--source",
            str(pasta),
            "--remote",
            "origin",
            "--push",
            "--description",
            _("Anotações, certificados e progresso de estudos"),
        ],
        timeout=120,
    )
    return r.returncode == 0, (r.stdout + r.stderr).strip()
