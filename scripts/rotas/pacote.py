from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from waytempo.core.pacote_rota import toml

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO = RAIZ / "data" / "rotas"


def commit_da_fonte(pasta: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(pasta), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


def gravar(rota: dict, fases: list[dict], destino: Path | None = None) -> Path:
    pasta = destino or CATALOGO / rota["id"]
    if pasta.exists():
        shutil.rmtree(pasta)
    pasta.mkdir(parents=True)
    (pasta / "rota.toml").write_text(toml(rota), encoding="utf-8")
    for f in fases:
        (pasta / f"fase-{f['id']}.toml").write_text(toml(f), encoding="utf-8")
    from waytempo.core.trilha import Curriculo

    Curriculo.carregar(pasta)
    return pasta
