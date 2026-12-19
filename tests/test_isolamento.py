from pathlib import Path

from waytempo import config


def _caminhos_padrao() -> list[Path]:
    pastas = [Path(p) for p in config.PADRAO["pastas"].values() if p]
    return [config.DIR_CONFIG, config.DIR_DADOS, config.ESTUDOS, *pastas]


def test_nao_compartilha_dados_com_o_sinapse():
    for p in _caminhos_padrao():
        partes = {parte.lower() for parte in p.parts}
        assert "sinapse" not in partes, p
        assert "estudos" not in partes, p


def test_identificadores_proprios():
    assert config.APP_ID == "io.github.shovelcheco2.Waytempo"
    assert config.NOME == "waytempo"
