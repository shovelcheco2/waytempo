from datetime import date

from waytempo.core.selecao import Selecao, entre

MARCO = [date(2027, 3, d) for d in range(1, 32)]


def d(n: int) -> date:
    return date(2027, 3, n)


def test_entre_aceita_qualquer_ordem():
    assert entre(d(3), d(1)) == [d(1), d(2), d(3)]


def test_alternar_marca_e_desmarca():
    s = Selecao(MARCO)
    s.alternar(d(5))
    s.alternar(d(9))
    assert s.ordenados() == [d(5), d(9)]
    s.alternar(d(5))
    assert s.ordenados() == [d(9)]


def test_dia_fora_do_mes_nao_entra():
    s = Selecao(MARCO)
    s.alternar(date(2027, 4, 1))
    assert len(s) == 0
    s.alternar(d(30))
    s.comecar(date(2027, 4, 2), intervalo=True)
    assert s.ordenados() == [d(30)]


def test_shift_pega_o_intervalo_a_partir_da_ancora_para_os_dois_lados():
    s = Selecao(MARCO)
    s.alternar(d(10))
    s.comecar(d(13), intervalo=True)
    assert s.ordenados() == [d(10), d(11), d(12), d(13)]
    s.comecar(d(8), intervalo=True)
    assert s.ordenados() == [d(8), d(9), d(10), d(11), d(12), d(13)]


def test_shift_sem_ancora_alterna_o_dia():
    s = Selecao(MARCO)
    s.comecar(d(4), intervalo=True)
    assert s.ordenados() == [d(4)]


def test_arrastar_marca_o_trecho_e_volta_atras():
    s = Selecao(MARCO)
    s.alternar(d(1))
    s.comecar(d(10))
    s.estender(d(14))
    assert s.ordenados() == [d(1), d(10), d(11), d(12), d(13), d(14)]
    s.estender(d(11))
    assert s.ordenados() == [d(1), d(10), d(11)]


def test_arrastar_a_partir_de_dia_marcado_desmarca():
    s = Selecao(MARCO)
    for n in range(5, 10):
        s.alternar(d(n))
    s.comecar(d(6))
    s.estender(d(8))
    assert s.ordenados() == [d(5), d(9)]


def test_limpar_esquece_a_ancora():
    s = Selecao(MARCO)
    s.alternar(d(3))
    s.limpar()
    s.comecar(d(6), intervalo=True)
    assert s.ordenados() == [d(6)]


def test_arrasto_que_salta_para_fora_do_mes_vai_ate_o_fim():
    from datetime import date

    from waytempo.core.selecao import Selecao, entre

    s = Selecao(entre(date(2027, 3, 1), date(2027, 3, 31)))
    s.comecar(date(2027, 3, 29))
    s.estender(date(2027, 4, 4))
    assert s.ordenados() == [date(2027, 3, 29), date(2027, 3, 30), date(2027, 3, 31)]
