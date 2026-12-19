#!/usr/bin/env python3
import argparse
import json
import shutil
import sys
import tomllib
from datetime import date, datetime, time, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from waytempo.config import DIR_RECURSOS, dump_toml  # noqa: E402
from waytempo.core.escala import Escala, TipoDia  # noqa: E402
from waytempo.core.estado import Estado  # noqa: E402
from waytempo.core.eventos import Registro  # noqa: E402
from waytempo.core.trilha import Curriculo  # noqa: E402
from waytempo.integracoes.agenda import eventos_do_ics  # noqa: E402

PASTA_PADRAO = RAIZ / ".referencia"
DIAS_FUTUROS = 60


def estado_congelado(pasta: Path) -> Estado:
    p = tomllib.loads((pasta / "parametros.toml").read_text(encoding="utf-8"))
    hoje = date.fromisoformat(p["hoje"])
    escala = Escala(feriados_facultativos=p["facultativos"], usar_feriados=p["feriados"])
    ics = pasta / "agenda.ics"
    if ics.exists():
        escala.definir_agenda(eventos_do_ics(ics.read_bytes(), hoje - timedelta(days=400), hoje + timedelta(days=120)))
    metas = {TipoDia(k): int(v) for k, v in p["metas"].items()}
    return Estado(
        Registro(pasta / "sync", "referencia"),
        Curriculo.carregar(DIR_RECURSOS / "trilha"),
        escala,
        hoje,
        datetime.combine(hoje, time(23, 59)).astimezone(),
        date.fromisoformat(p["inicio"]),
        metas,
    )


def instantaneo(e: Estado) -> dict:
    seq = e.planejador.sequencia()
    dias = {}
    d = e.inicio
    while d <= e.hoje + timedelta(days=DIAS_FUTUROS):
        dm = e.planejador.dia(d)
        dias[d.isoformat()] = {
            "tipo": dm.dia.tipo.value, "codigo": dm.dia.codigo, "origem": dm.dia.origem,
            "meta": dm.meta, "feito": dm.feito, "status": dm.status, "itens": dm.itens,
        }
        d += timedelta(days=1)
    prev = e.previsao()
    return {
        "xp": e.xp,
        "moedas": e.moedas,
        "nivel": e.nivel,
        "ganhos": [[g.data.isoformat(), g.origem, g.descricao, g.xp, g.moedas] for g in e.ganhos()],
        "concluidos": {k: v.isoformat() for k, v in sorted(e.concluidos.items())},
        "exercicios": sorted(e.exercicios),
        "requisitos": {str(k): sorted(v) for k, v in sorted(e.requisitos.items())},
        "repos": {str(k): v for k, v in sorted(e.repos.items())},
        "conquistas": {k: v.isoformat() for k, v in sorted(e.conquistas.items())},
        "compras": [[c.item, c.data.isoformat()] for c in e.compras],
        "cartoes": len(e.baralho.cartoes),
        "atual": e.atual,
        "minutos_topico": dict(sorted(e.minutos_topico.items())),
        "metricas": {k: round(v, 6) for k, v in sorted(e.metricas().items())},
        "sequencia": {
            "atual": seq.atual, "melhor": seq.melhor, "congelamentos": seq.congelamentos,
            "congelados": [x.isoformat() for x in seq.congelados],
        },
        "semanas_cumpridas": [x.isoformat() for x in e.planejador.semanas_cumpridas()],
        "previsao": [round(prev.horas_restantes, 6), round(prev.horas_semana, 6), prev.data.isoformat() if prev.data else None],
        "dias": dias,
    }


def diferencas(a, b, caminho: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            sub = f"{caminho}.{k}" if caminho else k
            if k not in a:
                out.append(f"{sub}: novo {b[k]!r}")
            elif k not in b:
                out.append(f"{sub}: sumiu (era {a[k]!r})")
            else:
                out.extend(diferencas(a[k], b[k], sub))
        return out
    return [] if a == b else [f"{caminho}: {a!r} → {b!r}"]


def capturar(sync: Path, agenda: Path | None, config: Path, pasta: Path, hoje: date | None = None) -> None:
    if pasta.exists():
        sys.exit(f"{pasta} já existe; apague antes de capturar de novo")
    (pasta / "sync").mkdir(parents=True)
    for arq in sorted(sync.glob("*.jsonl")):
        shutil.copyfile(arq, pasta / "sync" / arq.name)
    if agenda and agenda.exists():
        shutil.copyfile(agenda, pasta / "agenda.ics")
    cfg = tomllib.loads(config.read_text(encoding="utf-8"))
    parametros = {
        "hoje": (hoje or date.today()).isoformat(),
        "inicio": cfg["geral"]["inicio"],
        "metas": cfg["metas"],
        "feriados": cfg["escala"]["feriados"],
        "facultativos": cfg["escala"]["facultativos"],
    }
    (pasta / "parametros.toml").write_text(dump_toml(parametros), encoding="utf-8")
    ref = instantaneo(estado_congelado(pasta))
    (pasta / "referencia.json").write_text(json.dumps(ref, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"referência em {pasta}: {ref['xp']} XP, {len(ref['concluidos'])} tópicos, {len(ref['dias'])} dias")


def conferir(pasta: Path) -> int:
    esperado = json.loads((pasta / "referencia.json").read_text(encoding="utf-8"))
    difs = diferencas(esperado, json.loads(json.dumps(instantaneo(estado_congelado(pasta)), ensure_ascii=False)))
    for linha in difs:
        print(linha)
    print("igual à referência" if not difs else f"{len(difs)} diferenças")
    return 1 if difs else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Congela o estado calculado a partir de uma cópia do log e confere se continua igual.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capturar")
    c.add_argument("--sync", type=Path, required=True)
    c.add_argument("--agenda", type=Path)
    c.add_argument("--config", type=Path, required=True)
    c.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    v = sub.add_parser("conferir")
    v.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    a = ap.parse_args()
    if a.cmd == "capturar":
        capturar(a.sync, a.agenda, a.config, a.pasta)
        return 0
    return conferir(a.pasta)


if __name__ == "__main__":
    sys.exit(main())
