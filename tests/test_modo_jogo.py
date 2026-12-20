from datetime import date
from pathlib import Path

from waytempo.config import Config
from waytempo.core.escala import carregar_perfil
from waytempo.ui.boas_vindas import texto_como_estudar, texto_escala, texto_rota
from waytempo.ui.estatisticas import minutos_por_semana
from waytempo.ui.janela import PAGINAS, atalhos_paginas, paginas_visiveis

PADRAO = carregar_perfil(Path(__file__).parent.parent / "data" / "escala-padrao.toml")


def test_modo_jogo_ligado_por_padrao(tmp_path):
    assert Config(tmp_path / "config.toml")["geral"]["modo_jogo"] is True


def test_modo_jogo_desligado_persiste(tmp_path):
    arq = tmp_path / "config.toml"
    c = Config(arq)
    c.definir("geral", "modo_jogo", False)
    assert Config(arq)["geral"]["modo_jogo"] is False


def test_sem_modo_jogo_conquistas_e_loja_somem():
    assert "conquistas" in paginas_visiveis(True) and "loja" in paginas_visiveis(True)
    sem = paginas_visiveis(False)
    assert "conquistas" not in sem and "loja" not in sem
    assert {"inicio", "trilha", "agenda", "revisao", "estatisticas", "foco"} <= set(sem)


def test_atalhos_seguem_a_ordem_visivel_sem_buracos():
    for jogo in (True, False):
        visiveis = paginas_visiveis(jogo)
        mapa = atalhos_paginas(jogo)
        assert set(mapa) == {n for n, _c in PAGINAS}
        usados = [mapa[n][0] for n in visiveis[:9]]
        assert usados == [f"<Ctrl>{i + 1}" for i in range(len(usados))]
        assert all(mapa[n] == [] for n in mapa if n not in visiveis[:9])
    assert atalhos_paginas(False)["biblioteca"] == ["<Ctrl>8"]
    assert atalhos_paginas(True)["conquistas"] == ["<Ctrl>8"]


def test_textos_sem_modo_jogo_nao_falam_de_xp_moedas_ou_chefao(curriculo):
    textos = [
        texto_rota(curriculo, "Algo", False),
        texto_escala(PADRAO, {}, False),
        texto_como_estudar(False),
    ]
    for t in textos:
        for termo in ("XP", "moeda", "chefão"):
            assert termo not in t
    assert "moedas" in texto_escala(PADRAO, {})
    assert "XP" in texto_como_estudar()


def test_minutos_por_semana_agrupa_por_segunda():
    hoje = date(2027, 3, 17)
    semanas = minutos_por_semana(
        {date(2027, 3, 15): 30, date(2027, 3, 17): 20, date(2027, 3, 9): 45, date(2026, 1, 1): 99}, hoje, 3
    )
    assert semanas == [(date(2027, 3, 1), 0), (date(2027, 3, 8), 45), (date(2027, 3, 15), 50)]
