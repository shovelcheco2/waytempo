from datetime import date

from waytempo.config import Config


def test_prazo_vazio_por_padrao(tmp_path):
    assert Config(tmp_path / "config.toml").prazo is None


def test_prazo_definido(tmp_path):
    c = Config(tmp_path / "config.toml")
    c.definir("geral", "prazo", "2028-03-01")
    assert Config(tmp_path / "config.toml").prazo == date(2028, 3, 1)
