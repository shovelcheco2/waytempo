from __future__ import annotations

import json
import shutil
from gettext import gettext as _
from pathlib import Path

ANTERIOR = ".anterior"


def _valor(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        # O JSON já escapa U+0000..U+001F com as mesmas sequências do TOML; o DEL o TOML também proíbe cru.
        if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
            v = v.encode("utf-8", "replace").decode("utf-8")
        return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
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


NOVO, VELHO, COPIANDO = ".novo", ".velho", ".copiando"


def _irma(pasta: Path, sufixo: str) -> Path:
    return pasta.with_name(pasta.name + sufixo)


def _apagar(p: Path) -> None:
    if p.exists():
        shutil.rmtree(p)


def _trocar(pasta: Path, nova: Path) -> None:
    """Dois renames: em nenhum momento a única cópia boa está pela metade, e `recuperar` termina o que faltou."""
    velha = _irma(pasta, VELHO)
    _apagar(velha)
    if pasta.exists():
        pasta.rename(velha)
    nova.rename(pasta)
    _apagar(velha)


def recuperar(raiz: Path) -> None:
    """Conserta pastas deixadas pela metade por uma gravação interrompida."""
    raiz = Path(raiz)
    if not raiz.is_dir():
        return
    sufixos = (NOVO, ANTERIOR, VELHO, ANTERIOR + COPIANDO)
    nomes = {p.name.removesuffix(s) for p in raiz.iterdir() for s in sufixos if p.name.endswith(s)}
    for nome in nomes:
        pasta = raiz / nome
        try:
            _recuperar(pasta)
        except OSError:
            pass


def _recuperar(pasta: Path) -> None:
    novo, anterior, velho = _irma(pasta, NOVO), _irma(pasta, ANTERIOR), _irma(pasta, VELHO)
    _apagar(_irma(pasta, ANTERIOR + COPIANDO))
    # Com `.velho` presente a troca estava no meio: `.novo` já tinha sido validado. Sem ele, um `.novo` solto
    # é uma primeira gravação que não terminou e é descartado.
    if not pasta.exists() and velho.exists():
        for candidata in (novo, anterior, velho):
            if (candidata / "rota.toml").is_file():
                candidata.rename(pasta)
                break
    if not pasta.exists():
        _apagar(novo)
        return
    _apagar(novo)
    _apagar(velho)
    if anterior.exists():
        if (pasta / ANTERIOR).exists():
            _apagar(anterior)
        else:
            anterior.rename(pasta / ANTERIOR)


def escrever(pasta: Path, rota: dict, fases: list[dict], manter: frozenset[str] = frozenset()) -> Path:
    from .trilha import Curriculo

    pasta = Path(pasta)
    temp = _irma(pasta, NOVO)
    _apagar(temp)
    temp.mkdir(parents=True)
    try:
        (temp / "rota.toml").write_text(toml(rota, manter=manter), encoding="utf-8")
        for f in fases:
            (temp / f"fase-{f['id']}.toml").write_text(toml(f, manter=manter), encoding="utf-8")
        Curriculo.carregar(temp)
    except Exception:
        shutil.rmtree(temp)
        raise
    _trocar(pasta, temp)
    return pasta


def nova_versao(pasta: Path, rota: dict, fases: list[dict], manter: frozenset[str] = frozenset()) -> Path:
    """Grava por cima guardando a versão atual em `.anterior`, dentro da pasta, onde a listagem não a vê."""
    pasta = Path(pasta)
    guardada, copiando = _irma(pasta, ANTERIOR), _irma(pasta, ANTERIOR + COPIANDO)
    _apagar(guardada)
    _apagar(copiando)
    shutil.copytree(pasta, copiando, ignore=shutil.ignore_patterns(ANTERIOR))
    copiando.rename(guardada)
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
        raise ValueError(_("rota sem versão anterior"))
    fora = _irma(pasta, ANTERIOR)
    _apagar(fora)
    (pasta / ANTERIOR).rename(fora)
    _trocar(pasta, fora)
