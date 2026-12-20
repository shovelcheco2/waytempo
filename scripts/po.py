#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PO = RAIZ / "po"
PARTES = PO / "partes"
CATALOGO = PO / "en_US.po"
BUILD = RAIZ / "build"
POT = BUILD / "waytempo.pot"
LOCALE = BUILD / "locale"
DOMINIO = "waytempo"
CAMPO = re.compile(r"\{(\w*)[^{}]*\}")
CABECALHO = """msgid ""
msgstr ""
"Project-Id-Version: Waytempo\\n"
"Language: en_US\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

"""

# Textos de data/ que a interface mostra: o código os passa por gettext ao carregar.
CAMPOS_DADOS = {
    "conquistas.toml": ("conquista", ("nome", "descricao")),
    "escala-padrao.toml": ("tipos", ("nome",)),
}


def _rodar(*cmd: str) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{cmd[0]} falhou:\n{r.stderr.strip()}")


def _exigir(*binarios: str) -> None:
    faltam = [b for b in binarios if not shutil.which(b)]
    if faltam:
        sys.exit(f"Falta o gettext ({', '.join(faltam)}): sudo apt install gettext")


def _aspas(texto: str) -> str:
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def _pot_dados() -> str:
    linhas = []
    vistos: dict[str, list[str]] = {}
    for nome, (tabela, campos) in CAMPOS_DADOS.items():
        dados = tomllib.loads((RAIZ / "data" / nome).read_text(encoding="utf-8"))
        for item in dados.get(tabela, []):
            for campo in campos:
                if item.get(campo):
                    vistos.setdefault(item[campo], []).append(f"data/{nome}")
    for texto, refs in vistos.items():
        linhas.append(f'#: {" ".join(sorted(set(refs)))}\nmsgid {_aspas(texto)}\nmsgstr ""\n')
    return CABECALHO + "\n".join(linhas)


def extrair() -> Path:
    _exigir("xgettext", "msgcat")
    BUILD.mkdir(exist_ok=True)
    fontes = sorted(str(p.relative_to(RAIZ)) for p in (RAIZ / "waytempo").rglob("*.py"))
    with tempfile.TemporaryDirectory() as tmp:
        codigo, dados = Path(tmp) / "codigo.pot", Path(tmp) / "dados.pot"
        subprocess.run(
            [
                "xgettext",
                "-L",
                "Python",
                "-k_",
                "-kN_",
                "-kngettext:1,2",
                "--from-code=UTF-8",
                "--add-comments=Tradutores:",
                "--package-name=Waytempo",
                "-o",
                str(codigo),
                *fontes,
            ],
            cwd=RAIZ,
            check=True,
        )
        dados.write_text(_pot_dados(), encoding="utf-8")
        _rodar("msgcat", "--use-first", "-o", str(POT), str(codigo), str(dados))
    print(f"{POT.relative_to(RAIZ)}: {len(_ler(POT)) - 1} textos")
    return POT


def _com_cabecalho(parte: Path, destino: Path) -> Path:
    destino.write_text(CABECALHO + parte.read_text(encoding="utf-8"), encoding="utf-8")
    return destino


def juntar() -> None:
    _exigir("msgcat", "msgmerge", "msgattrib")
    pot = extrair()
    partes = sorted(PARTES.glob("*.po"))
    if not partes:
        sys.exit("Nenhum fragmento em po/partes/")
    with tempfile.TemporaryDirectory() as tmp:
        prontas = [str(_com_cabecalho(p, Path(tmp) / p.name)) for p in partes]
        junto = Path(tmp) / "junto.po"
        _rodar("msgcat", "--use-first", "-o", str(junto), *prontas)
        _rodar("msgmerge", "--quiet", "--no-fuzzy-matching", "--no-wrap", "-o", str(CATALOGO), str(junto), str(pot))
    _rodar("msgattrib", "--no-obsolete", "--no-wrap", "-o", str(CATALOGO), str(CATALOGO))
    print(f"{CATALOGO.relative_to(RAIZ)}: {len(partes)} fragmentos")
    faltando()


def _ler(po: Path) -> dict[str | tuple[str, str], list[str]]:
    return _ler_texto(po.read_text(encoding="utf-8"))


def _ler_texto(texto: str) -> dict[str | tuple[str, str], list[str]]:
    """Lê um PO sem o gettext instalado; como o msgfmt, ignora entradas fuzzy e obsoletas."""
    entradas: dict[str | tuple[str, str], list[str]] = {}
    blocos = texto.split("\n\n")
    for bloco in blocos:
        campos: dict[str, str] = {}
        campo = ""
        fuzzy = False
        for linha in bloco.splitlines():
            linha = linha.strip()
            if linha.startswith("#,"):
                fuzzy = fuzzy or "fuzzy" in linha
            elif linha.startswith("#") or not linha:
                continue
            elif linha.startswith('"'):
                campos[campo] += ast.literal_eval(linha)
            else:
                campo, _sep, valor = linha.partition(" ")
                campos[campo] = ast.literal_eval(valor)
        if "msgid" not in campos or (fuzzy and campos["msgid"]):
            continue
        formas = [campos[k] for k in sorted(k for k in campos if k.startswith("msgstr"))]
        chave = (campos["msgid"], campos["msgid_plural"]) if "msgid_plural" in campos else campos["msgid"]
        entradas[chave] = formas
    return entradas


def _escrever_mo(entradas: dict, destino: Path) -> None:
    pares = []
    for chave, formas in entradas.items():
        if not any(formas) and chave != "":
            continue
        if isinstance(chave, tuple):
            pares.append(("\0".join(chave), "\0".join(formas)))
        else:
            pares.append((chave, formas[0]))
    pares.sort(key=lambda p: p[0].encode())
    ids = [k.encode() for k, _v in pares]
    strs = [v.encode() for _k, v in pares]
    n = len(pares)
    inicio_ids = 7 * 4
    inicio_strs = inicio_ids + n * 8
    dados = inicio_strs + n * 8
    tab_ids, tab_strs, corpo = [], [], b""
    for b in ids:
        tab_ids += [len(b), dados + len(corpo)]
        corpo += b + b"\0"
    for b in strs:
        tab_strs += [len(b), dados + len(corpo)]
        corpo += b + b"\0"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(
        struct.pack("Iiiiiii", 0x950412DE, 0, n, inicio_ids, inicio_strs, 0, 0)
        + struct.pack(f"{2 * n}i", *tab_ids)
        + struct.pack(f"{2 * n}i", *tab_strs)
        + corpo
    )


def compilar(destino: Path = LOCALE) -> Path:
    if CATALOGO.exists():
        entradas = _ler(CATALOGO)
    else:
        # Sem o catálogo juntado, os fragmentos bastam: a instalação não depende do gettext.
        entradas = _ler_texto(CABECALHO)
        for parte in sorted(PARTES.glob("*.po")):
            for chave, formas in _ler(parte).items():
                entradas.setdefault(chave, formas)
    mo = destino / "en_US" / "LC_MESSAGES" / f"{DOMINIO}.mo"
    _escrever_mo(entradas, mo)
    print(mo)
    return mo


def faltando() -> int:
    pot = _ler(extrair()) if not POT.exists() else _ler(POT)
    feitas = _ler(CATALOGO) if CATALOGO.exists() else {}
    sem = [k for k in pot if k != "" and not any(feitas.get(k, []))]
    for k in sem:
        print(f"sem tradução: {k[0] if isinstance(k, tuple) else k!r}")
    print(f"{len(pot) - 1 - len(sem)} de {len(pot) - 1} traduzidos")
    return len(sem)


def campos_trocados(po: Path) -> list[str]:
    """O msgfmt não confere os campos de str.format: um {nome} trocado só quebraria ao abrir a tela."""
    erros = []
    for chave, formas in _ler(po).items():
        original = chave[0] if isinstance(chave, tuple) else chave
        esperados = set(CAMPO.findall(original))
        for forma in formas:
            if forma and set(CAMPO.findall(forma)) - esperados:
                erros.append(f"{po.name}: {original!r} -> {forma!r}")
    return erros


def checar(estrito: bool) -> int:
    _exigir("msgfmt")
    arquivos = sorted(PARTES.glob("*.po")) + ([CATALOGO] if CATALOGO.exists() else [])
    with tempfile.TemporaryDirectory() as tmp:
        for parte in sorted(PARTES.glob("*.po")):
            _rodar("msgfmt", "--check", "-o", "/dev/null", str(_com_cabecalho(parte, Path(tmp) / parte.name)))
    if CATALOGO.exists():
        _rodar("msgfmt", "--check", "-o", "/dev/null", str(CATALOGO))
    trocados = [e for arq in arquivos for e in campos_trocados(arq)]
    for e in trocados:
        print(f"campo de format que não existe no original: {e}")
    extrair()
    sem = faltando()
    return 1 if trocados or (estrito and sem) else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Catálogo de traduções do Waytempo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("extrair", help="gera build/waytempo.pot a partir do código e de data/")
    sub.add_parser("juntar", help="junta po/partes/*.po em po/en_US.po, alinhado ao .pot")
    c = sub.add_parser("compilar", help="gera o .mo (sem precisar do gettext instalado)")
    c.add_argument("--destino", type=Path, default=LOCALE)
    k = sub.add_parser("checar", help="msgfmt --check nos fragmentos e no catálogo; lista o que falta traduzir")
    k.add_argument("--estrito", action="store_true", help="sai com erro se faltar tradução")
    a = ap.parse_args()
    if a.cmd == "extrair":
        extrair()
    elif a.cmd == "juntar":
        juntar()
    elif a.cmd == "compilar":
        compilar(a.destino)
    else:
        return checar(a.estrito)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
