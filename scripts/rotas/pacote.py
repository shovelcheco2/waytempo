from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO = RAIZ / "data" / "rotas"


def _valor(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {_valor(x)}" for k, x in v.items()) + " }"
    if isinstance(v, (list, tuple)):
        if any(isinstance(x, dict) for x in v):
            return "[\n" + "".join(f"  {_valor(x)},\n" for x in v) + "]"
        return "[" + ", ".join(_valor(x) for x in v) + "]"
    raise TypeError(f"valor sem formato TOML: {v!r}")


TABELAS = {"trilhas", "topicos", "cursos", "conquista"}


def toml(d: dict, prefixo: str = "") -> str:
    linhas = []
    blocos = []
    for k, v in d.items():
        if v is None or v == "" or v == [] or v == {}:
            continue
        nome = f"{prefixo}.{k}" if prefixo else k
        if isinstance(v, dict) and not prefixo:
            blocos.append(f"[{nome}]\n" + toml(v, nome))
        elif k in TABELAS and isinstance(v, list):
            blocos += [f"[[{nome}]]\n" + toml(x, nome) for x in v]
        else:
            linhas.append(f"{k} = {_valor(v)}")
    return "".join(f"{x}\n" for x in linhas) + "".join("\n" + b for b in blocos)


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
