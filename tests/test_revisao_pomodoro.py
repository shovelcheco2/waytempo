from datetime import datetime, timedelta, timezone

from waytempo.core.pomodoro import Config, Fase, Timer
from waytempo.core.revisao import Baralho, intervalo_legivel

T0 = datetime(2027, 3, 8, 20, 0, tzinfo=timezone.utc)


def test_cartao_novo_vence_na_criacao():
    b = Baralho()
    b.criar("c1", "O que faz git rebase?", "Reaplica commits", "git", T0)
    assert [c.id for c in b.pendentes(T0)] == ["c1"]


def test_bom_empurra_o_vencimento():
    b = Baralho()
    b.criar("c1", "f", "v", "t", T0)
    c = b.revisar("c1", "bom", T0)
    assert c.vence > T0
    assert b.pendentes(T0) == []


def test_intervalos_crescem_com_acertos():
    b = Baralho()
    b.criar("c1", "f", "v", "t", T0)
    quando = T0
    intervalos = []
    for _ in range(4):
        c = b.revisar("c1", "bom", quando)
        intervalos.append(c.vence - quando)
        quando = c.vence
    assert intervalos[-1] > intervalos[0]
    assert intervalos[-1] > timedelta(days=3)


def test_de_novo_vence_logo():
    b = Baralho()
    b.criar("c1", "f", "v", "t", T0)
    quando = T0
    for _ in range(3):
        quando = b.revisar("c1", "bom", quando).vence
    c = b.revisar("c1", "de_novo", quando)
    assert c.vence - quando < timedelta(days=1)


def test_previsao_ordenada_por_nota():
    b = Baralho()
    b.criar("c1", "f", "v", "t", T0)
    p = b.previsao("c1", T0)
    assert p["de_novo"] <= p["dificil"] <= p["bom"] <= p["facil"]


def test_intervalo_legivel():
    assert intervalo_legivel(T0, T0 + timedelta(minutes=10)) == "10 min"
    assert intervalo_legivel(T0, T0 + timedelta(days=4)) == "4 d"
    assert intervalo_legivel(T0, T0 + timedelta(days=62)) == "2 meses"


def test_pomodoro_ciclo_completo():
    t = Timer(Config(foco=1500, pausa_curta=300, pausa_longa=900, ciclos_ate_longa=2))
    t.iniciar(0)
    assert t.restante(100) == 1400
    bloco = t.tick(1500)
    assert bloco.segundos == 1500
    assert t.fase == Fase.PAUSA_CURTA
    assert t.tick(1800) is None
    assert t.fase == Fase.FOCO
    t.tick(3300)
    assert t.fase == Fase.PAUSA_LONGA


def test_pausar_congela_o_tempo():
    t = Timer()
    t.iniciar(0)
    t.pausar(600)
    assert t.decorrido(5000) == 600
    t.retomar(5000)
    assert t.decorrido(5300) == 900


def test_parar_registra_foco_parcial():
    t = Timer()
    t.iniciar(0)
    b = t.parar(700)
    assert b.segundos == 700
    assert t.fase == Fase.PARADO


def test_menos_de_um_minuto_nao_conta():
    t = Timer()
    t.iniciar(0)
    assert t.parar(30) is None


def test_modo_livre_pausa_proporcional():
    t = Timer(Config(pausa_livre_divisor=5))
    t.iniciar(0, livre=True)
    assert t.restante(9999) is None
    t.avancar(3000)
    assert t.fase == Fase.PAUSA_CURTA
    assert t.duracao() == 600
    t.tick(3600)
    assert t.fase == Fase.LIVRE
