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


_MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

_CC = {
    "CC-BY-SA-4.0": ("Creative Commons Attribution-ShareAlike 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    "CC-BY-NC-SA-4.0": (
        "Creative Commons Attribution-NonCommercial-ShareAlike 4.0",
        "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    ),
}


def licenca(rota: dict, copyright: str = "") -> str:
    # A pasta da rota é obra derivada: vai com a licença da fonte, não com a MIT do app.
    cabecalho = (
        f"The files in this folder are derived from {rota['fonte']['url']}\n"
        f"at commit {rota['fonte']['commit']}.\n\n{rota['atribuicao']}\n\n"
    )
    if rota["licenca"] == "MIT":
        if not copyright:
            raise ValueError("fonte MIT precisa da linha de copyright")
        return cabecalho + f"MIT License\n\n{copyright}\n\n" + _MIT
    nome, url = _CC[rota["licenca"]]
    return (
        cabecalho + f"Licensed under the {nome} International License ({rota['licenca']}).\nFull text: {url}legalcode\n"
    )


def gravar(rota: dict, fases: list[dict], destino: Path | None = None, copyright: str = "") -> Path:
    pasta = destino or CATALOGO / rota["id"]
    if pasta.exists():
        shutil.rmtree(pasta)
    pasta.mkdir(parents=True)
    (pasta / "rota.toml").write_text(toml(rota), encoding="utf-8")
    (pasta / "LICENSE").write_text(licenca(rota, copyright), encoding="utf-8")
    for f in fases:
        (pasta / f"fase-{f['id']}.toml").write_text(toml(f), encoding="utf-8")
    from waytempo.core.trilha import Curriculo

    Curriculo.carregar(pasta)
    return pasta
