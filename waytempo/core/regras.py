from math import ceil

from .escala import TipoDia

META_PADRAO = {
    TipoDia.POSTO: 60,
    TipoDia.FOLGA: 120,
    TipoDia.PLANTAO: 15,
    TipoDia.INDISPONIVEL: 0,
    TipoDia.FERIAS: 150,
}

XP = {
    "topico": 10,
    "anotacao": 15,
    "exercicio_manual": 25,
    "exercism": {"easy": 20, "medium": 35, "hard": 50},
    "foco_bloco": 10,
    "revisoes_zeradas": 20,
    "commit": 5,
    "commit_teto_dia": 30,
    "chefao_derrotado": 500,
}
BONUS_EVIDENCIA = 0.5
MINUTOS_BLOCO_FOCO = 25

MOEDAS = {
    "foco_bloco": 5,
    "topico": 1,
    "exercicio_manual": 3,
    "exercism": {"easy": 3, "medium": 4, "hard": 5},
    "revisoes_zeradas": 2,
    "commit": 1,
    "commit_teto_dia": 5,
    "semana_cumprida": 20,
    "requisito_chefao": 10,
    "chefao_derrotado": 150,
}

DIAS_POR_CONGELAMENTO = 7
MAX_CONGELAMENTOS = 3
DIAS_LIVRES_SEM_ACRESCIMO = 3
ACRESCIMO_DIA_LIVRE = 0.5
PRECO_TROCAR_DIA = 10


def preco_dia_livre(meta_minutos: int) -> int:
    return ceil(meta_minutos / 3) if meta_minutos > 0 else 0


def xp_total_para_nivel(nivel: int) -> int:
    return 45 * (nivel - 1) ** 2


def nivel_de_xp(xp: int) -> int:
    n = 1
    while xp_total_para_nivel(n + 1) <= xp:
        n += 1
    return n
