import pytest

from waytempo.ui.tema import CLARO, ESCURO

SUPERFICIES = ("fundo", "vista", "lateral", "cabecalho", "cartao")
TEXTOS = ("texto", "texto2", "texto3", "destaque_txt", "sucesso_txt", "atencao_txt")
GRAFICOS = ("destaque", "sucesso", "atencao")
# Mesmas opacidades do CSS em tema.py: .sutil (sobre o primeiro plano {texto}) e os fundos tingidos de .risco, .etiqueta.ok e .dia-coluna.hoje.
ALFA_SUTIL = 0.7
FUNDOS_TINGIDOS = (("sucesso_txt", "sucesso", 0.16), ("destaque_txt", "destaque", 0.07))
TEXTO_AA = 4.5
GRAFICO_AA = 3.0


def _rgb(hexa: str) -> tuple[float, float, float]:
    h = hexa.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


def _hexa(rgb) -> str:
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def _misturar(frente: str, fundo: str, alfa: float) -> str:
    return _hexa(f * alfa + b * (1 - alfa) for f, b in zip(_rgb(frente), _rgb(fundo), strict=True))


def _luminancia(hexa: str) -> float:
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(hexa))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    claro, escuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def test_contraste_conhecido():
    assert contraste("#000000", "#ffffff") == pytest.approx(21)
    assert contraste("#7bcfc5", "#20262e") == pytest.approx(8.4, abs=0.05)


TEMAS = {"escuro": ESCURO, "claro": CLARO}


def _falhas(minimo: float, pares) -> list[str]:
    return [
        f"{tema}: {frente} sobre {fundo} = {contraste(a, b):.2f}"
        for tema, frente, fundo, a, b in pares
        if contraste(a, b) < minimo
    ]


def test_texto_aa():
    pares = [(t, cor, sup, p[cor], p[sup]) for t, p in TEMAS.items() for sup in SUPERFICIES for cor in TEXTOS]
    falhas = _falhas(TEXTO_AA, pares)
    assert not falhas, falhas


def test_texto_sutil_aa():
    pares = [
        (t, "sutil", sup, _misturar(p["texto"], p[sup], ALFA_SUTIL), p[sup])
        for t, p in TEMAS.items()
        for sup in SUPERFICIES
    ]
    falhas = _falhas(TEXTO_AA, pares)
    assert not falhas, falhas


def test_grafico_aa():
    pares = [(t, cor, sup, p[cor], p[sup]) for t, p in TEMAS.items() for sup in SUPERFICIES for cor in GRAFICOS]
    falhas = _falhas(GRAFICO_AA, pares)
    assert not falhas, falhas


def test_texto_sobre_fundo_tingido():
    pares = [
        (t, texto, f"{tinta} {alfa} sobre {sup}", p[texto], _misturar(p[tinta], p[sup], alfa))
        for t, p in TEMAS.items()
        for sup in SUPERFICIES
        for texto, tinta, alfa in FUNDOS_TINGIDOS
    ]
    falhas = _falhas(TEXTO_AA, pares)
    assert not falhas, falhas


def test_texto_sobre_destaque():
    pares = [(t, "sobre_destaque", "destaque", p["sobre_destaque"], p["destaque"]) for t, p in TEMAS.items()]
    falhas = _falhas(TEXTO_AA, pares)
    assert not falhas, falhas
