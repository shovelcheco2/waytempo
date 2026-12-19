from __future__ import annotations

import json
from datetime import datetime

from .processo import rodar, tem


def disponivel() -> bool:
    return tem("gh") and rodar(["gh", "auth", "status"], timeout=15).returncode == 0


def usuario() -> str:
    r = rodar(["gh", "api", "user", "--jq", ".login"], timeout=20)
    return r.stdout.strip() if r.returncode == 0 else ""


def repos() -> list[dict]:
    r = rodar(
        ["gh", "repo", "list", "--limit", "200", "--json", "nameWithOwner,isPrivate,updatedAt,description"], timeout=30
    )
    return json.loads(r.stdout) if r.returncode == 0 else []


def criar(nome: str, descricao: str, pasta_pai: str, privado: bool = True) -> tuple[bool, str]:
    cmd = [
        "gh",
        "repo",
        "create",
        nome,
        "--private" if privado else "--public",
        "--description",
        descricao,
        "--clone",
        "--add-readme",
    ]
    r = rodar(cmd, cwd=pasta_pai, timeout=60)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def commits(repo: str, desde: datetime | None = None) -> list[dict]:
    caminho = f"repos/{repo}/commits?per_page=100"
    if desde:
        caminho += "&since=" + desde.strftime("%Y-%m-%dT%H:%M:%SZ")
    r = rodar(["gh", "api", caminho, "--paginate"], timeout=60)
    if r.returncode != 0:
        return []
    texto = r.stdout.strip().replace("][", ",")
    try:
        itens = json.loads(texto) if texto else []
    except json.JSONDecodeError:
        return []
    return [
        {
            "sha": c["sha"],
            "data": c["commit"]["author"]["date"],
            "mensagem": c["commit"]["message"].splitlines()[0][:120],
            "url": c.get("html_url", ""),
        }
        for c in itens
    ]


def tem_readme(repo: str) -> bool:
    return rodar(["gh", "api", f"repos/{repo}/readme", "--silent"], timeout=20).returncode == 0


def ci_verde(repo: str) -> bool:
    r = rodar(["gh", "run", "list", "-R", repo, "--limit", "1", "--json", "conclusion"], timeout=30)
    try:
        runs = json.loads(r.stdout)
    except json.JSONDecodeError:
        return False
    return bool(runs) and runs[0].get("conclusion") == "success"
