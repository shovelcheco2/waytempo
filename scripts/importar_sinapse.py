#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from waytempo.core.importar import importar  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Converte o log do Sinapse para o formato do Waytempo, sem alterar a origem."
    )
    ap.add_argument("origem", type=Path, help="pasta sync do Sinapse")
    ap.add_argument("destino", type=Path, help="pasta sync do Waytempo")
    a = ap.parse_args()
    try:
        n = importar(a.origem, a.destino)
    except ValueError as e:
        sys.exit(str(e))
    print(f"{n} eventos importados em {a.destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
