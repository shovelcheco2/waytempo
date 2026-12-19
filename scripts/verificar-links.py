#!/usr/bin/env python3
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (X11; Linux x86_64) Waytempo/verificador"
BLOQUEIAM_ROBOS = {"www.oreilly.com", "console.aws.amazon.com", "askubuntu.com"}


def urls() -> list[str]:
    achadas = set()
    for arq in (RAIZ / "data").rglob("*.toml"):
        achadas.update(re.findall(r'"(https?://[^"]+)"', arq.read_text(encoding="utf-8")))
    return sorted(achadas)


def checar(url: str) -> tuple[str, int | str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return url, r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return url, e.code, url
    except Exception as e:
        return url, type(e).__name__, url


def main() -> int:
    lista = urls()
    with ThreadPoolExecutor(8) as ex:
        resultados = list(ex.map(checar, lista))
    falhas = 0
    for url, status, final in resultados:
        host = urllib.request.urlparse(url).hostname
        if status == 200:
            if final.rstrip("/") != url.rstrip("/") and "release-assets" not in final:
                print(f"redireciona  {url}\n          -> {final}")
            continue
        if host in BLOQUEIAM_ROBOS and status in (401, 403):
            print(f"sem robôs    {url} ({status}, conferir no navegador)")
            continue
        falhas += 1
        print(f"FALHOU {status}  {url}")
    print(f"\n{len(lista)} links, {falhas} com problema")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
