import time
from datetime import UTC, date

import pytest

from waytempo.core import datas


@pytest.fixture
def recife(monkeypatch):
    monkeypatch.setenv("TZ", "America/Recife")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_le_formato_brasileiro_e_iso():
    assert datas.ler("15/12/2026") == date(2026, 12, 15)
    assert datas.ler("5-1-2027") == date(2027, 1, 5)
    assert datas.ler(" 2026-12-15 ") == date(2026, 12, 15)
    assert datas.br(date(2027, 1, 5)) == "05/01/2027"
    for ruim in ("12/15/2026", "2026/12/15", "amanhã", "31/02/2027"):
        with pytest.raises(ValueError):
            datas.ler(ruim)


def test_commit_de_noite_conta_no_dia_local(recife):
    assert datas.dia_local("2026-12-16T01:30:00Z") == date(2026, 12, 15)
    assert datas.dia_local("2026-12-15T12:00:00Z") == date(2026, 12, 15)


def test_foco_de_noite_conta_no_dia_local(recife, tmp_path):
    from datetime import datetime

    from waytempo.core.escala import Escala, carregar_perfil
    from waytempo.core.estado import Estado
    from waytempo.core.eventos import Registro

    reg = Registro(tmp_path)
    ts = datetime(2026, 12, 16, 1, 30, tzinfo=UTC)
    reg.adicionar("foco", {"inicio": ts.isoformat(), "segundos": 1800}, ts)
    reg.adicionar("commit", {"repo": "a/b", "sha": "1", "data": "2026-12-16T01:30:00Z", "mensagem": "m"}, ts)
    from pathlib import Path

    from waytempo.core.trilha import Curriculo

    cur = Curriculo.carregar(Path(__file__).parent / "dados")
    e = Estado(
        reg,
        cur,
        Escala(carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")),
        date(2026, 12, 16),
        ts,
        date(2026, 12, 1),
    )
    assert e.minutos == {date(2026, 12, 15): 30}
    assert next(iter(e.commits.values()))["dia"] == date(2026, 12, 15)
