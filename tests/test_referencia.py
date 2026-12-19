import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import referencia  # noqa: E402

from waytempo.core.eventos import Registro  # noqa: E402

HOJE = date(2027, 3, 10)

CONFIG = """[geral]
inicio = "2027-03-01"

[metas]
posto = 60
folga = 120
plantao = 15
indisponivel = 0
ferias = 150

[escala]
feriados = true
facultativos = true
"""


def _log(pasta: Path) -> None:
    r = Registro(pasta, "pc")
    ts = datetime(2027, 3, 2, 15, tzinfo=timezone.utc)
    r.adicionar("foco", {"segundos": 3600, "topico": "cs50-s0", "tipo": "foco"}, ts)
    r.adicionar("topico_concluido", {"topico": "cs50-s0"}, ts)
    r.adicionar("escala_ajuste", {"data": "2027-03-05", "tipo": "plantao"}, ts)


def test_captura_e_confere_sem_tocar_na_origem(tmp_path):
    origem = tmp_path / "origem"
    _log(origem)
    antes = {p.name: p.read_bytes() for p in origem.iterdir()}
    (tmp_path / "config.toml").write_text(CONFIG)
    pasta = tmp_path / "ref"
    referencia.capturar(origem, None, tmp_path / "config.toml", pasta, HOJE)

    assert {p.name: p.read_bytes() for p in origem.iterdir()} == antes
    ref = json.loads((pasta / "referencia.json").read_text())
    assert ref["concluidos"] == {"cs50-s0": "2027-03-02"}
    assert ref["dias"]["2027-03-05"]["tipo"] == "plantao"
    assert ref["xp"] > 0
    assert referencia.conferir(pasta) == 0


def test_conferir_aponta_diferenca(tmp_path):
    origem = tmp_path / "origem"
    _log(origem)
    (tmp_path / "config.toml").write_text(CONFIG)
    pasta = tmp_path / "ref"
    referencia.capturar(origem, None, tmp_path / "config.toml", pasta, HOJE)
    Registro(pasta / "sync", "pc").adicionar("topico_reaberto", {"topico": "cs50-s0"}, datetime(2027, 3, 3, tzinfo=timezone.utc))
    assert referencia.conferir(pasta) == 1


def test_diferencas_aninhadas():
    assert referencia.diferencas({"a": {"b": 1}}, {"a": {"b": 2}, "c": 3}) == ["a.b: 1 → 2", "c: novo 3"]
