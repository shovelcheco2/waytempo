import tomllib
from datetime import date, timedelta
from pathlib import Path

import pytest

from waytempo.core.escala import Escala, carregar_perfil, pascoa, perfil_de_dados, semana

PADRAO = Path(__file__).resolve().parent.parent / "data" / "escala-padrao.toml"
SEG = date(2027, 3, 8)

PERFIL = """
[[tipos]]
id = "indisponivel"
nome = "Indisponível"
meta = 0

[[tipos]]
id = "plantao"
nome = "Plantão"
meta = 15
hachura = true

[[tipos]]
id = "ferias"
nome = "Férias"
meta = 150

[[tipos]]
id = "folga"
nome = "Folga"
meta = 120

[[tipos]]
id = "posto"
nome = "Posto"
meta = 60
feriado_vira = "folga"

[[ciclo]]
tipo = "posto"
detalhe = "manhã"

[[ciclo]]
tipo = "posto"
detalhe = "tarde"

[[ciclo]]
tipo = "posto"

[[ciclo]]
tipo = "posto"

[[ciclo]]
tipo = "folga"

[[ciclo]]
tipo = "plantao"
codigo = "SÁBADO"

[[ciclo]]
tipo = "folga"

[[regras]]
comeca = "VIAG"
tipo = "indisponivel"
detalhe = "viagem"

[[regras]]
regex = '^\\s*(?:→|->)\\s*(\\w+)'
tipo = "plantao"
codigo = "→{0}"
detalhe = "cobrindo {0}"

[[regras]]
regex = '^\\s*(\\w+)\\s*(?:→|->)'
tipo = "folga"
codigo = "{0}→"

[[regras]]
regex = '^\\s*\\$\\s*(\\w+)'
tipo = "plantao"
codigo = "${0}"

[[regras]]
comeca = "C9h"
tipo = "plantao"

[[regras]]
regex = '^\\s*DMG\\b'
tipo = "plantao"
codigo = "DMG"

[[regras]]
regex = '(?i)^\\s*Plant[aã]o\\b'
tipo = "plantao"

[[regras]]
contem = "noturno"
tipo = "plantao"
codigo = "NOITE"
dia_seguinte = true
"""


def perfil(texto=PERFIL, **extra):
    d = tomllib.loads(texto)
    d.update(extra)
    return perfil_de_dados(d)


def escala(**extra):
    return Escala(perfil(**extra))


def ciclo(*tipos):
    return [{"tipo": t} for t in tipos]


@pytest.mark.parametrize(
    "titulo,tipo,codigo",
    [
        ("Plantão", "plantao", "PLANTÃO"),
        ("plantao extra", "plantao", "PLANTÃO"),
        ("DMG", "plantao", "DMG"),
        ("→Ana", "plantao", "→Ana"),
        ("→ Lia", "plantao", "→Lia"),
        ("->Bia", "plantao", "→Bia"),
        ("Ana→", "folga", "Ana→"),
        ("Bia ->", "folga", "Bia→"),
        ("$Ana", "plantao", "$Ana"),
        ("c9h", "plantao", "C9H"),
        ("  VIAG congresso", "indisponivel", "VIAG"),
        ("Turno noturno", "plantao", "NOITE"),
    ],
)
def test_codigos_da_agenda(titulo, tipo, codigo):
    r = perfil().interpretar_titulo(titulo)
    assert r is not None
    regra, cod, _ = r
    assert regra.tipo == tipo and cod == codigo


@pytest.mark.parametrize(
    "titulo",
    ["Aniversário da mãe", "Domingo no sítio", "Reunião", "VIAGx", "dmg", "Ana", "Ir VIAG amanhã", "Reunião C9h", ""],
)
def test_titulos_sem_codigo_sao_ignorados(titulo):
    assert perfil().interpretar_titulo(titulo) is None


def test_detalhe_usa_grupos_da_regex():
    assert perfil().interpretar_titulo("→Ana")[1:] == ("→Ana", "cobrindo Ana")
    assert perfil().interpretar_titulo("VIAG")[1:] == ("VIAG", "viagem")


def test_codigo_padrao_de_cada_forma():
    p = perfil()
    assert p.interpretar_titulo("Plantão")[1] == "PLANTÃO"
    assert p.interpretar_titulo("viag")[1] == "VIAG"
    assert escala().dia(SEG).codigo == "POSTO"
    assert escala().dia(SEG + timedelta(days=5)).codigo == "SÁBADO"


def test_ciclo_de_sete_com_inicio_numa_segunda_segue_o_dia_da_semana():
    e = Escala(perfil(ciclo=[{"tipo": "posto", "codigo": str(i)} for i in range(7)]), usar_feriados=False)
    d = date(2023, 12, 1)
    while d < date(2029, 1, 1):
        assert e.dia(d).codigo == str(d.weekday())
        d += timedelta(days=13)


def test_semana_do_perfil():
    e = escala()
    tipos = [e.dia(d).tipo for d in semana(SEG)]
    assert tipos == ["posto"] * 4 + ["folga", "plantao", "folga"]
    assert e.dia(SEG).detalhe == "manhã"
    assert e.dia(SEG + timedelta(days=1)).detalhe == "tarde"
    assert e.dia(SEG).origem == "escala"


def test_ciclo_12x36():
    e = escala(ciclo=ciclo("plantao", "folga"), ciclo_inicio="2027-03-01")
    tipos = [e.dia(date(2027, 3, 1) + timedelta(days=i)).tipo for i in range(6)]
    assert tipos == ["plantao", "folga"] * 3
    assert e.dia(date(2027, 2, 28)).tipo == "folga"


def test_ciclo_6x1():
    e = escala(ciclo=ciclo(*["posto"] * 6, "folga"), ciclo_inicio="2027-03-03")
    tipos = [e.dia(date(2027, 3, 3) + timedelta(days=i)).tipo for i in range(14)]
    assert tipos == (["posto"] * 6 + ["folga"]) * 2


def test_agenda_sobrescreve_ciclo():
    e = escala()
    sab, dom = date(2027, 3, 13), date(2027, 3, 14)
    e.definir_agenda([(sab, "Bia→"), (dom, "DMG")])
    assert e.dia(sab).tipo == "folga"
    assert e.dia(dom).tipo == "plantao"
    assert e.dia(dom).origem == "agenda"


def test_dia_seguinte_marca_os_dois_dias():
    e = escala()
    e.definir_agenda([(SEG, "Turno noturno"), (SEG + timedelta(days=3), "Plantão")])
    assert [e.dia(SEG + timedelta(days=i)).codigo for i in range(5)] == [
        "NOITE",
        "NOITE",
        "POSTO",
        "PLANTÃO",
        "FOLGA",
    ]


def test_prioridade_segue_a_ordem_dos_tipos():
    e = escala()
    d = date(2027, 3, 13)
    e.definir_agenda([(d, "Bia→"), (d, "→Lia")])
    assert e.dia(d).tipo == "plantao"
    e.definir_agenda([(d, "→Lia"), (d, "VIAG")])
    assert e.dia(d).tipo == "indisponivel"

    d2 = tomllib.loads(PERFIL)
    d2["tipos"] = [t for t in d2["tipos"] if t["id"] == "folga"] + [t for t in d2["tipos"] if t["id"] != "folga"]
    e = Escala(perfil_de_dados(d2))
    e.definir_agenda([(d, "→Lia"), (d, "Bia→")])
    assert e.dia(d).tipo == "folga"


def test_ajuste_manual_vence_tudo():
    e = escala()
    d = date(2027, 3, 13)
    e.definir_agenda([(d, "→Ana")])
    e.ajustes[d] = "ferias"
    assert (e.dia(d).tipo, e.dia(d).codigo, e.dia(d).detalhe, e.dia(d).origem) == (
        "ferias",
        "FÉRIAS",
        "ajuste manual",
        "manual",
    )


def test_ajuste_com_tipo_desconhecido_e_ignorado():
    e = escala()
    sab, seg = date(2027, 3, 13), SEG
    e.definir_agenda([(sab, "Bia→")])
    e.ajustes[sab] = "sumiu"
    e.ajustes[seg] = "sumiu"
    assert (e.dia(sab).tipo, e.dia(sab).origem) == ("folga", "agenda")
    assert (e.dia(seg).tipo, e.dia(seg).origem) == ("posto", "escala")


def test_feriado_so_via_feriado_vira():
    e = escala()
    tiradentes = date(2027, 4, 21)
    assert (e.dia(tiradentes).tipo, e.dia(tiradentes).codigo) == ("folga", "FERIADO")
    assert e.dia(tiradentes).detalhe == "Tiradentes" and e.dia(tiradentes).origem == "feriado"
    natal_sabado = date(2027, 12, 25)
    assert natal_sabado.weekday() == 5
    assert e.dia(natal_sabado).tipo == "plantao"


def test_tipo_sem_feriado_vira_nao_folga_no_feriado():
    d = tomllib.loads(PERFIL)
    for t in d["tipos"]:
        t.pop("feriado_vira", None)
    assert Escala(perfil_de_dados(d)).dia(date(2027, 4, 21)).tipo == "posto"


def test_feriados_desligados():
    e = Escala(perfil(), usar_feriados=False)
    assert e.dia(date(2027, 4, 21)).tipo == "posto"


def test_agenda_vence_feriado():
    e = escala()
    e.definir_agenda([(date(2027, 4, 21), "Plantão")])
    assert e.dia(date(2027, 4, 21)).tipo == "plantao"


@pytest.mark.parametrize(
    "mexer,trecho",
    [
        (lambda d: d["tipos"].append(dict(d["tipos"][0])), "repetido"),
        (lambda d: d["tipos"][0].update(id="Com Espaço"), "a-z"),
        (lambda d: d["ciclo"].append({"tipo": "nada"}), "'nada' não existe"),
        (lambda d: d["regras"].append({"comeca": "X", "tipo": "nada"}), "'nada' não existe"),
        (lambda d: d["tipos"][0].update(feriado_vira="nada"), "feriado_vira 'nada'"),
        (lambda d: d["regras"].append({"comeca": "X", "contem": "Y", "tipo": "folga"}), "exatamente uma"),
        (lambda d: d["regras"].append({"tipo": "folga"}), "exatamente uma"),
        (lambda d: d["regras"].append({"regex": "(", "tipo": "folga"}), "regex inválida"),
        (lambda d: d["regras"].append({"regex": "x", "tipo": "folga", "codigo": "{1}"}), "grupo"),
        (lambda d: d.update(ciclo=[]), "[[ciclo]]"),
        (lambda d: d.pop("ciclo"), "[[ciclo]]"),
        (lambda d: d.update(tipos=[]), "[[tipos]]"),
        (lambda d: d["tipos"][0].update(cor="roxo"), "cor"),
        (lambda d: d.update(regras=[1]), "regras #1: tem de ser uma tabela"),
        (lambda d: d["ciclo"].append("posto"), "ciclo #8: tem de ser uma tabela"),
        (lambda d: d["tipos"].insert(1, ["x"]), "tipos #2: tem de ser uma tabela"),
        (lambda d: d.update(regras={"comeca": "X"}), "'regras' tem de ser uma lista"),
        (lambda d: d.update(ciclo="posto"), "'ciclo' tem de ser uma lista"),
        (lambda d: d.update(tipos=3), "'tipos' tem de ser uma lista"),
        (lambda d: d["tipos"][0].update(meta=-1), "meta"),
        (lambda d: d.update(ciclo_inicio="ontem"), "ciclo_inicio"),
    ],
)
def test_validacao_recusa_perfil_ruim(mexer, trecho):
    d = tomllib.loads(PERFIL)
    mexer(d)
    with pytest.raises(ValueError, match=None) as erro:
        perfil_de_dados(d)
    assert trecho in str(erro.value)


def test_erro_de_arquivo_cita_o_caminho(tmp_path):
    arq = tmp_path / "escala.toml"
    arq.write_text('[[tipos]]\nid = "a"\nnome = "A"\n')
    with pytest.raises(ValueError, match="escala.toml"):
        carregar_perfil(arq)


def test_perfil_padrao_e_5x2_sem_regras():
    p = carregar_perfil(PADRAO)
    assert [t.id for t in p.tipos] == ["indisponivel", "ferias", "folga", "trabalho"]
    assert p.metas() == {"indisponivel": 0, "ferias": 150, "folga": 120, "trabalho": 60}
    assert p.regras == () and p.hachurados() == frozenset()
    e = Escala(p)
    assert [e.dia(d).tipo for d in semana(SEG)] == ["trabalho"] * 5 + ["folga"] * 2
    assert e.dia(SEG).codigo == "TRABALHO"
    assert e.dia(date(2027, 4, 21)).tipo == "folga"


def test_pascoa():
    assert pascoa(2027) == date(2027, 3, 28)
    assert pascoa(2028) == date(2028, 4, 16)


def test_regras_que_nao_sao_tabelas_no_toml():
    with pytest.raises(ValueError, match="regras #1"):
        perfil(PERFIL.split("[[regras]]")[0].replace("[[tipos]]", "regras = [1]\n\n[[tipos]]", 1))
