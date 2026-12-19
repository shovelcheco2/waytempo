from __future__ import annotations

import json
import urllib.request
from pathlib import Path

API = "https://api.exercism.org/v2"
CONFIG_CLI = Path.home() / ".config" / "exercism" / "user.json"


def token() -> str | None:
    try:
        return json.loads(CONFIG_CLI.read_text())["token"] or None
    except Exception:
        return None


def workspace() -> Path:
    try:
        return Path(json.loads(CONFIG_CLI.read_text())["workspace"])
    except Exception:
        return Path.home() / "exercism"


def _get(caminho: str, tk: str) -> dict:
    req = urllib.request.Request(f"{API}{caminho}", headers={"Authorization": f"Bearer {tk}", "User-Agent": "Waytempo"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def solucoes(tk: str) -> list[dict]:
    out, pagina = [], 1
    while True:
        d = _get(f"/solutions?page={pagina}&per_page=100", tk)
        out.extend(d.get("results", []))
        meta = d.get("meta", {})
        if pagina >= meta.get("total_pages", 1):
            return out
        pagina += 1


def exercicios(trilha: str, tk: str) -> list[dict]:
    return _get(f"/tracks/{trilha}/exercises", tk).get("exercises", [])


def normalizar(sol: dict, dificuldades: dict[tuple[str, str], str]) -> dict | None:
    trilha = (sol.get("track") or {}).get("slug") or sol.get("track_slug")
    ex = (sol.get("exercise") or {}).get("slug") or sol.get("exercise_slug")
    status = sol.get("status", "")
    if not trilha or not ex or status not in ("published", "completed", "iterated"):
        return None
    titulo = (sol.get("exercise") or {}).get("title") or ex
    return {
        "id": f"exercism:{trilha}/{ex}",
        "fonte": "exercism",
        "titulo": f"{titulo} ({trilha})",
        "trilha": trilha,
        "dificuldade": dificuldades.get((trilha, ex), "easy"),
        "url": sol.get("url", ""),
    }


def proximo_recomendado(trilha: str, tk: str, feitos: set[str]) -> str | None:
    for e in exercicios(trilha, tk):
        if e.get("is_unlocked") and f"exercism:{trilha}/{e['slug']}" not in feitos:
            return e["slug"]
    return None
