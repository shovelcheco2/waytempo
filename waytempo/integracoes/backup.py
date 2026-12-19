from __future__ import annotations

import zipfile
from datetime import date, datetime
from pathlib import Path

from waytempo.core.importar import converter_linhas

PASTAS = ("sync", "Anotações", "Certificados")


def criar(estudos: Path, destino: Path, config: Path | None = None) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    arq = destino / f"waytempo-{datetime.now():%Y-%m-%d-%H%M}.zip"
    with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in PASTAS:
            base = estudos / nome
            if not base.exists():
                continue
            for f in base.rglob("*"):
                if f.is_file() and ".git" not in f.parts:
                    z.write(f, f.relative_to(estudos).as_posix())
        if config and config.exists():
            z.write(config, "config/config.toml")
    return arq


def limpar_antigos(destino: Path, manter: int) -> None:
    zips = sorted(destino.glob("waytempo-*.zip"))
    for z in zips[:-manter] if manter > 0 else []:
        z.unlink(missing_ok=True)


def precisa_semanal(destino: Path, hoje: date) -> bool:
    zips = sorted(destino.glob("waytempo-*.zip"))
    if not zips:
        return True
    try:
        ultimo = datetime.strptime(zips[-1].stem[8:18], "%Y-%m-%d").date()
    except ValueError:
        return True
    return (hoje - ultimo).days >= 7


def importar(arquivo: Path, estudos: Path, substituir: bool = False, guarda: Path | None = None) -> int:
    n = 0
    if substituir and (estudos / "sync").exists():
        import shutil

        destino = (guarda or estudos / "Backups") / f"sync-antes-de-importar-{datetime.now():%Y%m%d%H%M%S}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(estudos / "sync"), str(destino))
    with zipfile.ZipFile(arquivo) as z:
        nomes = [i for i in z.namelist() if not i.endswith("/")]
        for nome in nomes:
            partes = Path(nome).parts
            if not partes or partes[0] not in PASTAS or ".." in partes or Path(nome).is_absolute():
                continue
            alvo = estudos / nome
            if partes[0] == "sync":
                dados = converter_linhas(z.read(nome).decode("utf-8"))
                if substituir:
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    alvo.write_text(dados, encoding="utf-8")
                else:
                    importado = estudos / "sync" / f"importado-{Path(nome).stem}-{datetime.now():%Y%m%d%H%M%S}.jsonl"
                    importado.parent.mkdir(parents=True, exist_ok=True)
                    importado.write_text(dados, encoding="utf-8")
                n += 1
            elif substituir or not alvo.exists():
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(z.read(nome))
                n += 1
    return n
