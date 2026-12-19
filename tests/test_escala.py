from datetime import date

import pytest

from waytempo.core.escala import Escala, TipoDia, interpretar_titulo, pascoa, semana


@pytest.mark.parametrize(
    "titulo,tipo,codigo",
    [
        ("Plantão", TipoDia.PLANTAO, "PLANTÃO"),
        ("Plantao extra UPA", TipoDia.PLANTAO, "PLANTÃO"),
        ("DOM", TipoDia.PLANTAO, "DOM"),
        ("→Ana", TipoDia.PLANTAO, "→Ana"),
        ("→ Lia", TipoDia.PLANTAO, "→Lia"),
        ("->Bia", TipoDia.PLANTAO, "→Bia"),
        ("Ana→", TipoDia.FOLGA, "Ana→"),
        ("Bia ->", TipoDia.FOLGA, "Bia→"),
        ("$Ana", TipoDia.PLANTAO, "$Ana"),
        ("C7h", TipoDia.PLANTAO, "C7h"),
        ("SSA congresso", TipoDia.INDISPONIVEL, "SSA"),
    ],
)
def test_codigos_da_agenda(titulo, tipo, codigo):
    r = interpretar_titulo(titulo)
    assert r is not None
    assert r[0] == tipo and r[1] == codigo


@pytest.mark.parametrize("titulo", ["Aniversário da mãe", "Domingo no sítio", "Reunião", ""])
def test_titulos_sem_codigo_sao_ignorados(titulo):
    assert interpretar_titulo(titulo) is None


def test_escala_fixa():
    e = Escala()
    seg = date(2027, 3, 8)
    tipos = [e.dia(d).tipo for d in semana(seg)]
    assert tipos == [TipoDia.POSTO] * 4 + [TipoDia.FOLGA, TipoDia.PLANTAO, TipoDia.FOLGA]
    assert e.dia(seg).detalhe == "manhã"
    assert e.dia(date(2027, 3, 9)).detalhe == "tarde"
    assert e.dia(date(2027, 3, 13)).codigo == "UPA"


def test_agenda_sobrescreve_escala():
    e = Escala()
    sab, dom = date(2027, 3, 13), date(2027, 3, 14)
    e.definir_agenda([(sab, "Bia→"), (dom, "DOM")])
    assert e.dia(sab).tipo == TipoDia.FOLGA
    assert e.dia(dom).tipo == TipoDia.PLANTAO
    assert e.dia(dom).origem == "agenda"


def test_domingo_sem_evento_e_folga():
    assert Escala().dia(date(2027, 3, 14)).tipo == TipoDia.FOLGA


def test_ocupado_vence_livre_no_mesmo_dia():
    e = Escala()
    d = date(2027, 3, 13)
    e.definir_agenda([(d, "Bia→"), (d, "→Lia")])
    assert e.dia(d).tipo == TipoDia.PLANTAO


def test_ajuste_manual_vence_tudo():
    e = Escala()
    d = date(2027, 3, 13)
    e.definir_agenda([(d, "→Ana")])
    e.ajustes[d] = TipoDia.FERIAS
    assert e.dia(d).tipo == TipoDia.FERIAS


def test_feriado_vira_folga_so_em_dia_de_posto():
    e = Escala()
    assert e.dia(date(2027, 4, 21)).tipo == TipoDia.FOLGA
    assert e.dia(date(2027, 4, 21)).codigo == "FERIADO"
    natal_sabado = date(2027, 12, 25)
    assert natal_sabado.weekday() == 5
    assert e.dia(natal_sabado).tipo == TipoDia.PLANTAO


def test_pascoa():
    assert pascoa(2027) == date(2027, 3, 28)
    assert pascoa(2028) == date(2028, 4, 16)
