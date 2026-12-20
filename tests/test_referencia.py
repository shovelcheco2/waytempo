import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import referencia  # noqa: E402

from waytempo.core import importar  # noqa: E402
from waytempo.core.eventos import Registro  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "dados" / "referencia"


def _copia(tmp_path) -> Path:
    pasta = tmp_path / "ref"
    shutil.copytree(FIXTURE, pasta)
    return pasta


def test_confere_sem_tocar_na_pasta(tmp_path):
    pasta = _copia(tmp_path)
    antes = {p.relative_to(pasta): p.read_bytes() for p in pasta.rglob("*") if p.is_file()}
    assert referencia.conferir(pasta) == 0
    assert {p.relative_to(pasta): p.read_bytes() for p in pasta.rglob("*") if p.is_file()} == antes


def test_conferir_aponta_diferenca(tmp_path):
    pasta = _copia(tmp_path)
    Registro(pasta / "sync", "pc").adicionar("topico_reaberto", {"topico": "cs50-s0"}, datetime(2027, 3, 9, tzinfo=UTC))
    assert referencia.conferir(pasta) == 1


def test_esquecer_de_qualificar_o_atual_falha(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(importar, "COM_TOPICO", importar.COM_TOPICO - {"atual"})
    assert referencia.conferir(_copia(tmp_path)) == 1
    assert "atual: 'cs50-s2' → 'SEM-ROTA:cs50-s2'" in capsys.readouterr().out


def test_esquecer_de_qualificar_posicao_e_anotacao_falha(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(importar, "COM_TOPICO", importar.COM_TOPICO - {"posicao", "anotacao_bonus"})
    assert referencia.conferir(_copia(tmp_path)) == 1
    saida = capsys.readouterr().out
    assert "posicoes" in saida and "anotacao_bonus" in saida


def test_diferencas_aninhadas():
    assert referencia.diferencas({"a": {"b": 1}}, {"a": {"b": 2}, "c": 3}) == ["a.b: 1 → 2", "c: novo 3"]


def test_perfil_da_pasta_entra_na_conferencia(tmp_path, capsys):
    pasta = _copia(tmp_path)
    perfil = pasta / "perfil.toml"
    perfil.write_text(perfil.read_text(encoding="utf-8").replace('codigo = "PLANTÃO"', 'codigo = "OUTRO"', 1))
    assert referencia.conferir(pasta) == 1
