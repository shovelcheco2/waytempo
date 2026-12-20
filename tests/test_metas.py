from datetime import date, timedelta
from pathlib import Path

from waytempo.core.escala import Escala, carregar_perfil
from waytempo.core.metas import Compra, Planejador

PERFIL = carregar_perfil(Path(__file__).parent / "dados" / "escala.toml")

SEG = date(2027, 3, 8)


def plan(minutos=None, compras=None, hoje=None, inicio=SEG, escala=None):
    return Planejador(escala or Escala(PERFIL), minutos or {}, compras or [], hoje or SEG + timedelta(days=6), inicio)


def dias(n, minutos, ini=SEG):
    return {ini + timedelta(days=i): minutos for i in range(n)}


def test_metas_da_semana_padrao():
    p = plan()
    s = p.semana(SEG)
    assert [d.meta for d in s.dias] == [60, 60, 60, 60, 120, 15, 120]
    assert s.meta == 495
    assert s.dias_hachurados == 1


def test_plantao_nao_quebra_sequencia_quando_meta_cumprida():
    m = {SEG + timedelta(days=i): v for i, v in enumerate([60, 60, 60, 60, 120, 15, 120])}
    s = plan(m, hoje=SEG + timedelta(days=7)).sequencia()
    assert s.atual == 7


def test_dia_livre_comprado_e_neutro():
    m = {SEG + timedelta(days=i): v for i, v in enumerate([60, 60, 60, 60, 120, 0, 120])}
    sab = SEG + timedelta(days=5)
    p = plan(m, [Compra("dia_livre", sab, 5)], hoje=SEG + timedelta(days=7))
    assert p.dia(sab).status == "livre"
    assert p.sequencia().atual == 6


def test_dia_perdido_compensado_pela_semana():
    m = {SEG + timedelta(days=i): v for i, v in enumerate([0, 60, 60, 60, 200, 15, 120])}
    p = plan(m, hoje=SEG + timedelta(days=8))
    assert p.semana(SEG).cumprida
    assert p.dia(SEG).status == "compensado"
    assert p.sequencia().atual == 6


def test_dia_perdido_na_semana_corrente_fica_pendente():
    m = {SEG: 0, SEG + timedelta(days=1): 60}
    p = plan(m, hoje=SEG + timedelta(days=2))
    assert p.dia(SEG).status == "pendente"
    assert p.sequencia().atual == 1


def test_semana_nao_cumprida_quebra_sequencia_sem_congelamento():
    m = {SEG + timedelta(days=i): v for i, v in enumerate([60, 60, 0, 0, 0, 0, 0])}
    p = plan(m, hoje=SEG + timedelta(days=8))
    s = p.sequencia()
    assert s.atual == 0
    assert s.melhor == 2


def test_congelamento_ganho_e_usado_automaticamente():
    ini = SEG
    m = {ini + timedelta(days=i): 200 for i in range(7)}
    m[ini + timedelta(days=7)] = 0
    for i, v in zip(range(8, 14), [60, 60, 60, 120, 15, 120], strict=True):
        m[ini + timedelta(days=i)] = v
    p = plan(m, hoje=ini + timedelta(days=15), inicio=ini)
    s = p.sequencia()
    assert not p.semana(ini + timedelta(days=7)).cumprida
    assert s.congelados == [ini + timedelta(days=7)]
    assert s.atual == 13
    assert p.dia(ini + timedelta(days=7)).status == "congelado"


def test_maximo_de_congelamentos():
    m = dias(35, 200)
    s = plan(m, hoje=SEG + timedelta(days=35)).sequencia()
    assert s.congelamentos == 3


def test_preco_proporcional_a_meta():
    p = plan(hoje=SEG)
    assert p.preco("dia_livre", SEG + timedelta(days=5)) == 5
    assert p.preco("dia_livre", SEG) == 20
    assert p.preco("dia_livre", SEG + timedelta(days=4)) == 40
    assert p.preco("meia_meta", SEG) == 10
    assert p.preco("trocar_dia", SEG) == 10


def test_quarto_dia_livre_da_semana_custa_mais():
    compras = [Compra("dia_livre", SEG + timedelta(days=i), 20) for i in range(3)]
    p = plan(compras=compras, hoje=SEG)
    assert p.preco("dia_livre", SEG + timedelta(days=3)) == 30


def test_nao_compra_para_o_passado():
    p = plan(hoje=SEG + timedelta(days=2))
    assert p.pode_comprar("dia_livre", SEG) is not None
    assert p.pode_comprar("dia_livre", SEG + timedelta(days=2)) is None


def test_nao_compra_dia_sem_meta():
    e = Escala(PERFIL)
    e.ajustes[SEG] = "indisponivel"
    p = plan(hoje=SEG, escala=e)
    assert p.pode_comprar("dia_livre", SEG) is not None


def test_trocar_dia_move_meta():
    p = plan(compras=[Compra("trocar_dia", SEG, 10, SEG + timedelta(days=4))], hoje=SEG)
    assert p.dia(SEG).meta == 0
    assert p.dia(SEG + timedelta(days=4)).meta == 180
    assert p.semana(SEG).meta == 495


def test_trocar_dia_so_na_mesma_semana():
    p = plan(hoje=SEG)
    assert p.pode_comprar("trocar_dia", SEG, SEG + timedelta(days=8)) is not None
    assert p.pode_comprar("trocar_dia", SEG, SEG + timedelta(days=3)) is None


def test_meia_meta():
    p = plan(compras=[Compra("meia_meta", SEG, 10)], hoje=SEG)
    assert p.dia(SEG).meta == 30


def test_dias_antes_do_inicio_sao_neutros():
    p = plan(inicio=SEG + timedelta(days=3), hoje=SEG + timedelta(days=6))
    assert p.dia(SEG).meta == 0
    assert p.dia(SEG).status == "neutro"


def test_indisponivel_tem_meta_zero():
    e = Escala(PERFIL)
    e.definir_agenda([(SEG, "Viagem")])
    assert plan(escala=e).dia(SEG).meta == 0
