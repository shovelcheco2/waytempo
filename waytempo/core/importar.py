from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from gettext import gettext as _
from pathlib import Path

from .eventos import Evento, ler_pasta
from .trilha import chave_fase, qualificar

ROTA_SINAPSE = "sinapse-dev"

COM_TOPICO = {
    "topico_concluido",
    "topico_reaberto",
    "atual",
    "posicao",
    "anotacao_bonus",
    "exercicio",
    "cartao_criado",
    "foco",
}
COM_FASE = {"requisito", "repo_vinculado"}


def _fase(valor, rota: str) -> str:
    if isinstance(valor, str) and "/" in valor:
        return valor
    return chave_fase(rota, int(valor))


def converter(ev: Evento, rota: str = ROTA_SINAPSE) -> Evento:
    d = dict(ev.dados)
    if ev.tipo in COM_TOPICO and isinstance(d.get("topico"), str):
        d["topico"] = qualificar(rota, d["topico"])
    if ev.tipo in COM_FASE:
        d["fase"] = _fase(d["fase"], rota)
    if ev.tipo == "requisito":
        d["requisito"] = qualificar(rota, d["requisito"])
    return ev if d == ev.dados else replace(ev, dados=d)


def converter_linhas(texto: str, rota: str = ROTA_SINAPSE) -> str:
    out = []
    for linha in texto.splitlines():
        try:
            out.append(converter(Evento.de_json(linha), rota).para_json())
        except (ValueError, KeyError, TypeError):
            out.append(linha)
    return "".join(f"{x}\n" for x in out)


def _arquivo_de(destino: Path, maquina: str) -> Path:
    # Arquivo próprio do importador: o `<maquina>.jsonl` do destino é o que a outra máquina sincroniza.
    arq = destino / f"importado-{maquina.replace('/', '-') or 'sem-maquina'}.jsonl"
    if arq.is_symlink() or arq.resolve().parent != destino:
        raise ValueError(_("destino inválido: {arquivo}").format(arquivo=arq))
    return arq


def importar(origem: Path, destino: Path, rota: str = ROTA_SINAPSE) -> int:
    origem, destino = Path(origem).resolve(), Path(destino).resolve()
    if destino == origem or destino.is_relative_to(origem):
        raise ValueError(_("o destino não pode ser a origem nem ficar dentro dela"))
    destino.mkdir(parents=True, exist_ok=True)
    existentes = ler_pasta(destino)
    novos: dict[str, list[Evento]] = defaultdict(list)
    for ev in sorted(ler_pasta(origem).values(), key=lambda e: (e.ts, e.id)):
        if ev.id not in existentes:
            novos[ev.maquina].append(converter(ev, rota))
    for maquina, evs in novos.items():
        with _arquivo_de(destino, maquina).open("a", encoding="utf-8") as f:
            f.writelines(ev.para_json() + "\n" for ev in evs)
    return sum(len(v) for v in novos.values())
