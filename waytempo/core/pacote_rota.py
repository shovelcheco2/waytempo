from __future__ import annotations

import json
import shutil
from pathlib import Path

ANTERIOR = ".anterior"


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


def toml(d: dict, prefixo: str = "", manter: frozenset[str] = frozenset()) -> str:
    """`manter` lista chaves gravadas mesmo vazias: sem `requer`, o tópico depende do anterior da trilha."""
    linhas = []
    blocos = []
    for k, v in d.items():
        if (v is None or v == "" or v == [] or v == {}) and k not in manter:
            continue
        nome = f"{prefixo}.{k}" if prefixo else k
        if isinstance(v, dict) and not prefixo:
            blocos.append(f"[{nome}]\n" + toml(v, nome, manter))
        elif k in TABELAS and isinstance(v, list):
            blocos += [f"[[{nome}]]\n" + toml(x, nome, manter) for x in v]
        else:
            linhas.append(f"{k} = {_valor(v)}")
    return "".join(f"{x}\n" for x in linhas) + "".join("\n" + b for b in blocos)


def escrever(pasta: Path, rota: dict, fases: list[dict], manter: frozenset[str] = frozenset()) -> Path:
    from .trilha import Curriculo

    pasta = Path(pasta)
    temp = pasta.with_name(pasta.name + ".novo")
    if temp.exists():
        shutil.rmtree(temp)
    temp.mkdir(parents=True)
    (temp / "rota.toml").write_text(toml(rota, manter=manter), encoding="utf-8")
    for f in fases:
        (temp / f"fase-{f['id']}.toml").write_text(toml(f, manter=manter), encoding="utf-8")
    try:
        Curriculo.carregar(temp)
    except Exception:
        shutil.rmtree(temp)
        raise
    if pasta.exists():
        shutil.rmtree(pasta)
    temp.rename(pasta)
    return pasta


def nova_versao(pasta: Path, rota: dict, fases: list[dict], manter: frozenset[str] = frozenset()) -> Path:
    """Grava por cima guardando a versão atual em `.anterior`, dentro da pasta, onde a listagem não a vê."""
    pasta = Path(pasta)
    guardada = pasta.with_name(pasta.name + ANTERIOR)
    if guardada.exists():
        shutil.rmtree(guardada)
    shutil.copytree(pasta, guardada, ignore=shutil.ignore_patterns(ANTERIOR))
    try:
        escrever(pasta, rota, fases, manter)
    except Exception:
        shutil.rmtree(guardada)
        raise
    guardada.rename(pasta / ANTERIOR)
    return pasta


def tem_anterior(pasta: Path) -> bool:
    return (Path(pasta) / ANTERIOR / "rota.toml").is_file()


def desfazer(pasta: Path) -> None:
    pasta = Path(pasta)
    if not tem_anterior(pasta):
        raise ValueError("rota sem versão anterior")
    fora = pasta.with_name(pasta.name + ANTERIOR)
    if fora.exists():
        shutil.rmtree(fora)
    (pasta / ANTERIOR).rename(fora)
    shutil.rmtree(pasta)
    fora.rename(pasta)
