from datetime import date
from pathlib import Path

import pytest

from waytempo.config import Config
from waytempo.core import catalogo
from waytempo.core.escala import CICLOS, carregar_perfil, perfil_ciclo, perfil_de_dados, perfil_para_toml
from waytempo.core.ritmo import plano_ate, termino_no_ritmo

RAIZ = Path(__file__).resolve().parent.parent
ROTAS = RAIZ / "data" / "rotas"
PADRAO = carregar_perfil(RAIZ / "data" / "escala-padrao.toml")


def test_catalogo_lista_rotas_do_idioma_primeiro():
    pt = catalogo.listar(ROTAS, "pt-BR")
    assert {r.id for r in pt} >= {"sinapse-dev", "universidade-livre", "ossu-cs"}
    idiomas = [catalogo.lingua(r.idioma) for r in pt]
    assert idiomas == sorted(idiomas, key=lambda i: i != "pt")
    en = catalogo.listar(ROTAS, "en")
    assert catalogo.lingua(en[0].idioma) == "en"
    assert all(r.horas > 0 and r.fases > 0 and r.licenca and r.atribuicao and r.descricao for r in pt)


def test_rota_padrao_existe_para_cada_idioma():
    for idioma in ("pt-BR", "en", "de"):
        assert (ROTAS / catalogo.rota_padrao(idioma) / "rota.toml").is_file()
    assert catalogo.rota_padrao("pt-BR") == "universidade-livre"
    assert catalogo.rota_padrao("fr") == "ossu-cs"


def test_config_nova_fica_sem_rota(tmp_path):
    arq = tmp_path / "config.toml"
    assert Config(arq)["geral"]["rota"] == ""
    assert Config(arq)["geral"]["rota"] == ""


def test_config_antiga_sem_a_chave_segue_na_rota_pessoal(tmp_path):
    arq = tmp_path / "config.toml"
    arq.write_text('[geral]\ninicio = "2027-03-01"\nboas_vindas = true\n')
    c = Config(arq)
    assert c["geral"]["rota"] == "sinapse-dev"
    c.salvar()
    assert Config(arq)["geral"]["rota"] == "sinapse-dev"


def test_idioma_vem_do_sistema_quando_nao_gravado(tmp_path, monkeypatch):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    c = Config(tmp_path / "config.toml")
    assert c.idioma == "pt-BR"
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert c.idioma == "en"
    c.definir("geral", "idioma", "pt-BR")
    assert c.idioma == "pt-BR"


@pytest.fixture
def servico(tmp_path, monkeypatch):
    monkeypatch.setattr("waytempo.servico.DIR_DADOS", tmp_path / "dados")
    monkeypatch.setattr("waytempo.servico.ARQ_ESCALA", tmp_path / "escala.toml")
    est = tmp_path / "Estudos"
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        '[geral]\ninicio = "2027-03-01"\nmaquina = "teste"\nrota = ""\nidioma = "pt-BR"\n[pastas]\n'
        + "".join(
            f'{k} = "{est / k}"\n' for k in ("estudos", "anotacoes", "materiais", "certificados", "backups", "projetos")
        )
    )
    from waytempo.servico import Servico

    return Servico(Config(cfg), hoje=lambda: date(2027, 3, 16))


def test_sem_rota_escolhida_usa_a_padrao_do_idioma(servico):
    assert not servico.rota_escolhida
    assert servico.curriculo.rota == "universidade-livre"


def test_trocar_rota_recarrega_e_avisa(servico):
    avisos = []
    servico.ouvir(lambda: avisos.append(servico.curriculo.rota))
    servico.concluir_topico(servico.curriculo.topicos()[0].id)
    antes = servico.estado.concluidos_set()
    servico.trocar_rota("ossu-cs")
    assert servico.rota_escolhida and servico.config["geral"]["rota"] == "ossu-cs"
    assert avisos[-1] == "ossu-cs"
    assert servico.estado.curriculo.rota == "ossu-cs"
    assert not servico.estado.concluidos_set() & {t.id for t in servico.curriculo.topicos()}
    assert any(c.id.startswith("ossu-cs/") for c in servico.conquistas) or servico.curriculo.conquistas == []
    servico.trocar_rota("universidade-livre")
    assert servico.estado.concluidos_set() == antes
    with pytest.raises(ValueError):
        servico.trocar_rota("nao-existe")


def test_recarregar_escala_le_o_arquivo_novo(servico, tmp_path):
    p = perfil_ciclo(servico.perfil, "12x36", date(2027, 3, 1), {"trabalho": 30})
    (tmp_path / "escala.toml").write_text(perfil_para_toml(p))
    servico.recarregar_escala()
    assert servico.perfil == p


def test_perfil_vai_e_volta_pelo_toml():
    import tomllib

    for perfil in (PADRAO, carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")):
        assert perfil_de_dados(tomllib.loads(perfil_para_toml(perfil))) == perfil


@pytest.mark.parametrize("nome", CICLOS)
def test_ciclos_prontos(nome):
    inicio = date(2027, 3, 1)
    p = perfil_ciclo(PADRAO, nome, inicio, {"trabalho": 40, "folga": 100})
    assert len(p.ciclo) == len(CICLOS[nome])
    assert p.entrada(inicio).tipo == "trabalho"
    assert p.tipo("trabalho").meta == 40 and p.tipo("folga").meta == 100
    assert ("pos" in [t.id for t in p.tipos]) == (nome == "24x48")
    import tomllib

    assert perfil_de_dados(tomllib.loads(perfil_para_toml(p))) == p


def test_plano_com_prazo_divide_pelas_horas_dos_dias_com_meta():
    p = perfil_ciclo(PADRAO, "5x2", date(2027, 3, 1), {"trabalho": 60, "folga": 0})
    plano = plano_ate(p, {}, 10, date(2027, 3, 1), date(2027, 3, 14))
    assert plano.dias_com_meta == 10
    assert plano.minutos_por_dia == 60
    assert plano.minutos_do_perfil == 600
    assert plano_ate(p, {}, 10, date(2027, 3, 6), date(2027, 3, 7)).dias_com_meta == 0
    assert plano_ate(p, {}, 1, date(2027, 3, 1), date(2027, 3, 7)).minutos_por_dia == 12


def test_termino_no_ritmo_soma_as_metas_do_perfil():
    p = perfil_ciclo(PADRAO, "5x2", date(2027, 3, 1), {"trabalho": 60, "folga": 120})
    assert termino_no_ritmo(p, {}, 5, date(2027, 3, 1)) == date(2027, 3, 5)
    assert termino_no_ritmo(p, {}, 9, date(2027, 3, 1)) == date(2027, 3, 7)
    assert termino_no_ritmo(p, {"folga": 0}, 6, date(2027, 3, 1)) == date(2027, 3, 8)
    sem_meta = perfil_ciclo(PADRAO, "5x2", date(2027, 3, 1), {"trabalho": 0, "folga": 0})
    assert termino_no_ritmo(sem_meta, {}, 1, date(2027, 3, 1)) is None


def test_legenda_da_rota_no_seletor():
    from waytempo.ui.assistente import legenda_rota

    r = next(r for r in catalogo.listar(ROTAS, "en") if r.id == "ossu-cs")
    texto = legenda_rota(r)
    assert texto.startswith("English") and "3 fases" in texto and "MIT" in texto
