from datetime import date

import pytest

from waytempo.config import Config


def test_prazo_vazio_por_padrao(tmp_path):
    assert Config(tmp_path / "config.toml").prazo is None


def test_prazo_definido(tmp_path):
    c = Config(tmp_path / "config.toml")
    c.definir("geral", "prazo", "2028-03-01")
    assert Config(tmp_path / "config.toml").prazo == date(2028, 3, 1)


def test_sync_desligado_por_padrao(tmp_path):
    assert Config(tmp_path / "config.toml")["sync"]["ativo"] is False


def _xdg_responde(monkeypatch, saida):
    import subprocess

    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0 if saida else 1, stdout=saida, stderr="")
    )


def test_documentos_usa_xdg_user_dir(tmp_path, monkeypatch):
    from waytempo import config

    monkeypatch.setenv("HOME", str(tmp_path))
    _xdg_responde(monkeypatch, str(tmp_path / "Papeis") + "\n")
    assert config._documentos() == tmp_path / "Papeis"


@pytest.mark.parametrize(
    "existentes, esperado", [(["Documentos"], "Documentos"), (["Documents"], "Documents"), ([], "")]
)
def test_documentos_sem_xdg_cai_nas_pastas_conhecidas_ou_no_home(tmp_path, monkeypatch, existentes, esperado):
    from waytempo import config

    monkeypatch.setenv("HOME", str(tmp_path))
    for nome in existentes:
        (tmp_path / nome).mkdir()
    _xdg_responde(monkeypatch, str(tmp_path) + "\n")
    assert config._documentos() == tmp_path / esperado
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(existentes)


def test_documentos_sem_o_comando_xdg_user_dir(tmp_path, monkeypatch):
    import subprocess

    from waytempo import config

    def falta(*a, **k):
        raise FileNotFoundError

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(subprocess, "run", falta)
    assert config._documentos() == tmp_path
