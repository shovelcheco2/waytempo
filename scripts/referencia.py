#!/usr/bin/env python3
# A referência se captura com o scripts/referencia.py do commit 5db5d28 (numa worktree temporária), para não sair do código que ela testa.
import argparse
import json
import sys
import tempfile
import tomllib
from datetime import date, datetime, time, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from waytempo.config import DIR_RECURSOS  # noqa: E402
from waytempo.core.escala import Escala, carregar_perfil  # noqa: E402
from waytempo.core.estado import Estado  # noqa: E402
from waytempo.core.eventos import Registro, ler_pasta  # noqa: E402
from waytempo.core.importar import ROTA_SINAPSE, importar  # noqa: E402
from waytempo.core.trilha import Curriculo  # noqa: E402
from waytempo.integracoes.agenda import eventos_do_ics  # noqa: E402

PASTA_PADRAO = RAIZ / ".referencia"
DIAS_FUTUROS = 60


def estado_congelado(pasta: Path, sync: Path) -> Estado:
    p = tomllib.loads((pasta / "parametros.toml").read_text(encoding="utf-8"))
    hoje = date.fromisoformat(p["hoje"])
    perfil = pasta / "perfil.toml"
    perfil = carregar_perfil(perfil if perfil.exists() else DIR_RECURSOS / "escala-padrao.toml")
    escala = Escala(perfil, feriados_facultativos=p["facultativos"], usar_feriados=p["feriados"])
    ics = pasta / "agenda.ics"
    if ics.exists():
        escala.definir_agenda(eventos_do_ics(ics.read_bytes(), hoje - timedelta(days=400), hoje + timedelta(days=120)))
    metas = {k: int(v) for k, v in p["metas"].items()}
    return Estado(
        Registro(sync, "referencia"),
        Curriculo.carregar(DIR_RECURSOS / "rotas" / "sinapse-dev"),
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
            "tipo": dm.dia.tipo,
            "codigo": dm.dia.codigo,
            "origem": dm.dia.origem,
            "meta": dm.meta,
            "feito": dm.feito,
            "status": dm.status,
            "itens": dm.itens,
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
        "minutos_fase": {k: v for k, v in sorted(e.minutos_fase.items()) if v},
        "anotacao_bonus": sorted(e.anotacao_bonus),
        "posicoes": sorted(e.posicoes),
        "metricas": {k: round(v, 6) for k, v in sorted(e.metricas().items())},
        "sequencia": {
            "atual": seq.atual,
            "melhor": seq.melhor,
            "congelamentos": seq.congelamentos,
            "congelados": [x.isoformat() for x in seq.congelados],
        },
        "semanas_cumpridas": [x.isoformat() for x in e.planejador.semanas_cumpridas()],
        "previsao": [
            round(prev.horas_restantes, 6),
            round(prev.horas_semana, 6),
            prev.data.isoformat() if prev.data else None,
        ],
        "dias": dias,
    }


PREFIXO = f"{ROTA_SINAPSE}/"


# A referência guarda os ids como o Sinapse gravava. Tira-se só o prefixo `sinapse-dev/` que o importador põe;
# um id que chegou sem ele vira `SEM-ROTA:<id>` e aparece como diferença.
def _sem_prefixo(x):
    if not isinstance(x, str) or not x:
        return x
    return x.removeprefix(PREFIXO) if x.startswith(PREFIXO) else f"SEM-ROTA:{x}"


def _fase_numero(chave: str) -> str:
    rota, _, fase = chave.partition("/")
    return fase.removeprefix("fase-") if rota == ROTA_SINAPSE and fase.startswith("fase-") else f"SEM-ROTA:{chave}"


def sem_rota(inst: dict) -> dict:
    s = _sem_prefixo
    return {
        **inst,
        "ganhos": [[d, o, s(desc) if o == "anotacao" else desc, xp, m] for d, o, desc, xp, m in inst["ganhos"]],
        "concluidos": {s(k): v for k, v in inst["concluidos"].items()},
        "requisitos": {k: sorted(s(r) for r in v) for k, v in inst["requisitos"].items()},
        "atual": s(inst["atual"]),
        "minutos_topico": {s(k): v for k, v in inst["minutos_topico"].items()},
        "minutos_fase": {_fase_numero(k): v for k, v in inst["minutos_fase"].items()},
        "anotacao_bonus": sorted(s(t) for t in inst["anotacao_bonus"]),
        "posicoes": sorted(s(t) for t in inst["posicoes"]),
        "metricas": {
            (f"requisito:{s(k.removeprefix('requisito:'))}" if k.startswith("requisito:") else k): v
            for k, v in inst["metricas"].items()
        },
    }


# O instantâneo do commit 5db5d28 não tem estes campos; saem do log bruto e dos minutos por tópico já congelados.
def completar(esperado: dict, pasta: Path) -> dict:
    eventos = ler_pasta(pasta / "sync").values()
    cur = Curriculo.carregar(DIR_RECURSOS / "rotas" / "sinapse-dev")
    fases: dict[str, int] = {}
    for tid, m in esperado["minutos_topico"].items():
        t = cur.topico(PREFIXO + tid)
        if t and m:
            fases[str(t.fase)] = fases.get(str(t.fase), 0) + m
    extra = {
        "minutos_fase": dict(sorted(fases.items())),
        "anotacao_bonus": sorted({e.dados["topico"] for e in eventos if e.tipo == "anotacao_bonus"}),
        "posicoes": sorted({e.dados["topico"] for e in eventos if e.tipo == "posicao"}),
    }
    return {**extra, **esperado}


def instantaneo_importado(pasta: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        importar(pasta / "sync", Path(tmp))
        inst = instantaneo(estado_congelado(pasta, Path(tmp)))
    return json.loads(json.dumps(sem_rota(inst), ensure_ascii=False))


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


def conferir(pasta: Path) -> int:
    esperado = completar(json.loads((pasta / "referencia.json").read_text(encoding="utf-8")), pasta)
    difs = diferencas(esperado, instantaneo_importado(pasta))
    for linha in difs:
        print(linha)
    print("igual à referência" if not difs else f"{len(difs)} diferenças")
    return 1 if difs else 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Confere se o estado calculado do log importado continua igual à referência congelada."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("conferir")
    v.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    return conferir(ap.parse_args().pasta)


if __name__ == "__main__":
    sys.exit(main())
