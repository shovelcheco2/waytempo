from pathlib import Path

from waytempo.core.escala import carregar_perfil
from waytempo.ui.boas_vindas import texto_escala, texto_rota
from waytempo.ui.inicio import aviso_opcional

RAIZ = Path(__file__).resolve().parent.parent
PADRAO = carregar_perfil(RAIZ / "data" / "escala-padrao.toml")
COM_HACHURA = carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")


def test_texto_rota_vem_das_fases(curriculo):
    t = texto_rota(curriculo, "Algo")
    primeira, ultima = curriculo.fases[0], curriculo.fases[-1]
    assert f"{len(curriculo.fases)} fases" in t
    assert (primeira.curto or primeira.nome) in t and (ultima.curto or ultima.nome) in t
    assert ("chefão" in t) == any(f.chefao for f in curriculo.fases)
    assert "Algo" in t


def test_texto_escala_usa_metas_efetivas_e_so_cita_tipo_opcional_se_houver():
    t = texto_escala(PADRAO, {"trabalho": 45})
    assert "trabalho 45" in t and "folga 120" in t and "indisponível" not in t
    assert "nunca bloqueia" not in t
    assert "Plantão nunca bloqueia" in texto_escala(COM_HACHURA, {})


def test_aviso_opcional_some_sem_tipo_hachurado():
    assert aviso_opcional(PADRAO) == ""
    assert aviso_opcional(COM_HACHURA).startswith("Plantão:")
