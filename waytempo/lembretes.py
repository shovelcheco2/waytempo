from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, time
from gettext import gettext as _
from gettext import ngettext

from .config import DIR_DADOS

ARQ = DIR_DADOS / "lembretes.json"


def _hora(txt: str) -> time:
    try:
        h, m = (int(x) for x in txt.strip().split(":"))
        return time(h, m)
    except ValueError:
        return time(20, 0)


def _duracao(minutos: int) -> str:
    h, m = divmod(int(minutos), 60)
    return f"{h}h{m:02d}" if h and m else f"{h}h" if h else _("{m} min").format(m=m)


def _enviar(titulo: str, corpo: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(
            ["notify-send", "--app-name=Waytempo", "--icon=io.github.shovelcheco2.Waytempo", titulo, corpo], timeout=10
        )


def verificar(servico, agora: datetime | None = None) -> list[tuple[str, str]]:
    agora = agora or datetime.now()
    cfg = servico.config["notificacoes"]
    if not cfg["ativas"]:
        return []
    try:
        enviados = json.loads(ARQ.read_text())
    except Exception:
        enviados = {}
    hoje = agora.date().isoformat()
    enviados = {k: v for k, v in enviados.items() if v == hoje}
    e = servico.estado
    dm = e.planejador.dia(agora.date())
    msgs: list[tuple[str, str, str]] = []
    tipo = e.escala.tipo(dm.dia.tipo)
    silencioso = bool(tipo and tipo.silencioso)
    if agora.time() >= _hora(cfg["lembrete_hora"]) and not silencioso and dm.feito < dm.meta:
        msgs.append(
            (
                "meta",
                _("Meta de hoje"),
                _("Faltam {tempo}. Se não der, a semana ainda compensa.").format(tempo=_duracao(dm.meta - dm.feito)),
            )
        )
    pend = len(e.baralho.pendentes(e.agora))
    if pend >= int(cfg["revisoes_minimo"]) and not silencioso:
        corpo = ngettext(
            "{n} cartão esperando. Uns 10 minutos resolvem.", "{n} cartões esperando. Uns 10 minutos resolvem.", pend
        ).format(n=pend)
        msgs.append(("revisao", _("Revisões"), corpo))
    if agora.weekday() == 6:
        if agora.time() >= _hora(cfg["planejamento_domingo"]):
            msgs.append(
                (
                    "planejar",
                    _("Semana nova amanhã"),
                    _("Dá uma olhada na agenda: trocas na escala, dias livres para comprar."),
                )
            )
    fase = e.fase_atual()
    repo = e.repos.get(fase)
    if repo:
        datas = [c["dia"] for c in e.commits.values() if c["repo"] == repo]
        dias = int(cfg["dias_sem_commit"])
        if datas and (agora.date() - max(datas)).days >= dias and not silencioso:
            msgs.append(
                (
                    "commit",
                    _("Projeto da fase"),
                    ngettext(
                        "{n} dia sem commit em {repo}. Um commit pequeno já conta.",
                        "{n} dias sem commit em {repo}. Um commit pequeno já conta.",
                        dias,
                    ).format(n=dias, repo=repo.split("/")[-1]),
                )
            )
    saida = []
    for chave, titulo, corpo in msgs:
        if chave in enviados:
            continue
        _enviar(titulo, corpo)
        enviados[chave] = hoje
        saida.append((titulo, corpo))
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(enviados))
    return saida
