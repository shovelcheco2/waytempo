from __future__ import annotations

import json
import socket
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def agora() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Evento:
    tipo: str
    dados: dict = field(default_factory=dict)
    ts: datetime = field(default_factory=agora)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    maquina: str = ""

    def para_json(self) -> str:
        return json.dumps(
            {"id": self.id, "ts": self.ts.isoformat(), "maquina": self.maquina, "tipo": self.tipo, "dados": self.dados},
            ensure_ascii=False,
            sort_keys=True,
        )

    @classmethod
    def de_json(cls, linha: str) -> Evento:
        d = json.loads(linha)
        return cls(
            tipo=d["tipo"],
            dados=d.get("dados", {}),
            ts=datetime.fromisoformat(d["ts"]),
            id=d["id"],
            maquina=d.get("maquina", ""),
        )


def nome_maquina() -> str:
    nome = socket.gethostname().split(".")[0] or "maquina"
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in nome)


def ler_pasta(pasta: Path) -> dict[str, Evento]:
    eventos: dict[str, Evento] = {}
    for arq in sorted(Path(pasta).glob("*.jsonl")):
        for linha in arq.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if not linha:
                continue
            try:
                ev = Evento.de_json(linha)
            except (ValueError, KeyError):
                continue
            eventos[ev.id] = ev
    return eventos


class Registro:

    def __init__(self, pasta: Path, maquina: str | None = None):
        self.pasta = Path(pasta)
        self.maquina = maquina or nome_maquina()
        self.pasta.mkdir(parents=True, exist_ok=True)
        self._eventos: list[Evento] = []
        self._ids: set[str] = set()
        self.recarregar()

    @property
    def arquivo(self) -> Path:
        return self.pasta / f"{self.maquina}.jsonl"

    def recarregar(self) -> None:
        eventos = ler_pasta(self.pasta)
        self._eventos = sorted(eventos.values(), key=lambda e: (e.ts, e.id))
        self._ids = set(eventos)

    def adicionar(self, tipo: str, dados: dict | None = None, ts: datetime | None = None) -> Evento:
        ev = Evento(tipo=tipo, dados=dados or {}, ts=ts or agora(), maquina=self.maquina)
        with self.arquivo.open("a", encoding="utf-8") as f:
            f.write(ev.para_json() + "\n")
        self._ids.add(ev.id)
        if self._eventos and ev.ts < self._eventos[-1].ts:
            self._eventos.append(ev)
            self._eventos.sort(key=lambda e: (e.ts, e.id))
        else:
            self._eventos.append(ev)
        return ev

    def todos(self, tipo: str | None = None) -> list[Evento]:
        if tipo is None:
            return list(self._eventos)
        return [e for e in self._eventos if e.tipo == tipo]

    def __len__(self) -> int:
        return len(self._eventos)
