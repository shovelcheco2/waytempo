from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from gi.repository import GLib, GObject

from .config import DIR_DADOS
from .core.pomodoro import Config as ConfigTimer
from .core.pomodoro import Fase, Timer


ARQ_ABERTA = DIR_DADOS / "sessao-aberta.json"


def sessao_interrompida() -> dict | None:
    try:
        d = json.loads(ARQ_ABERTA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ARQ_ABERTA.unlink(missing_ok=True)
    return d if int(d.get("segundos", 0)) >= 60 else None


class Sessao(GObject.Object):
    __gsignals__ = {
        "mudou": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "fase-trocada": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
    }

    def __init__(self, servico):
        super().__init__()
        self.servico = servico
        self.timer = Timer(self._config())
        self.topico: str = ""
        self._fonte = 0
        self._salvo = 0.0

    def _config(self) -> ConfigTimer:
        c = self.servico.config["pomodoro"]
        return ConfigTimer(int(c["foco"]) * 60, int(c["pausa_curta"]) * 60, int(c["pausa_longa"]) * 60, int(c["ciclos"]))

    @property
    def ativa(self) -> bool:
        return self.timer.fase != Fase.PARADO

    @property
    def em_foco(self) -> bool:
        return self.timer.fase in (Fase.FOCO, Fase.LIVRE)

    def iniciar(self, topico: str = "", livre: bool = False) -> None:
        if self.ativa:
            self.parar()
        self.timer.config = self._config()
        self.timer.ciclos = 0
        self.topico = topico or self.topico
        self.timer.iniciar(time.time(), livre)
        self._ligar()
        self.emit("mudou")

    def pausar_ou_retomar(self) -> None:
        if self.timer.pausado:
            self.timer.retomar(time.time())
        else:
            self.timer.pausar(time.time())
        self.emit("mudou")

    def pular(self) -> None:
        antes = self.timer.fase
        self._gravar(self.timer.avancar(time.time()))
        self.emit("fase-trocada", antes.value, self.timer.fase.value)
        self.emit("mudou")

    def parar(self) -> None:
        self._gravar(self.timer.parar(time.time()))
        self._desligar()
        self.emit("mudou")

    def trocar_topico(self, tid: str) -> None:
        if self.em_foco and tid != self.topico:
            agora = time.time()
            self._gravar(self.timer.parar(agora))
            livre = self.timer.livre
            self.topico = tid
            self.timer.iniciar(agora, livre)
        else:
            self.topico = tid
        self.emit("mudou")

    def decorrido(self) -> float:
        return self.timer.decorrido(time.time())

    def restante(self) -> float | None:
        return self.timer.restante(time.time())

    def fracao(self) -> float:
        d = self.timer.duracao()
        if not d:
            return min(1.0, self.decorrido() / 3600)
        return min(1.0, self.decorrido() / d)

    def texto_relogio(self) -> str:
        r = self.restante()
        s = int(self.decorrido() if r is None else r + 0.999)
        h, resto = divmod(s, 3600)
        m, s = divmod(resto, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    def _gravar(self, bloco) -> None:
        ARQ_ABERTA.unlink(missing_ok=True)
        self._salvo = 0.0
        if bloco:
            inicio = datetime.fromtimestamp(bloco.inicio, timezone.utc)
            self.servico.registrar_foco(inicio, bloco.segundos, self.topico, "livre" if self.timer.livre else "foco")

    def _ligar(self) -> None:
        if not self._fonte:
            self._fonte = GLib.timeout_add(500, self._tick)

    def _anotar(self) -> None:
        agora = time.time()
        if agora - self._salvo < 15:
            return
        self._salvo = agora
        if self.em_foco and not self.timer.pausado:
            seg = int(self.decorrido())
            d = {"fim": datetime.now(timezone.utc).isoformat(), "segundos": seg, "topico": self.topico}
            try:
                ARQ_ABERTA.write_text(json.dumps(d), encoding="utf-8")
            except OSError:
                pass

    def _desligar(self) -> None:
        ARQ_ABERTA.unlink(missing_ok=True)
        if self._fonte:
            GLib.source_remove(self._fonte)
            self._fonte = 0

    def _tick(self) -> bool:
        antes = self.timer.fase
        bloco = self.timer.tick(time.time())
        if bloco is not None or self.timer.fase != antes:
            self._gravar(bloco)
            self._salvo = 0.0
            ARQ_ABERTA.unlink(missing_ok=True)
            self.emit("fase-trocada", antes.value, self.timer.fase.value)
        self._anotar()
        self.emit("mudou")
        return True
