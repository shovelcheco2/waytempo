import os
import subprocess
import sys
from datetime import date, datetime
from gettext import gettext as _
from pathlib import Path

import pytest

from waytempo import i18n
from waytempo.core import datas, revisao

RAIZ = Path(__file__).resolve().parent.parent
PO = RAIZ / "scripts" / "po.py"


@pytest.fixture
def idioma(tmp_path, monkeypatch):
    subprocess.run([sys.executable, str(PO), "compilar", "--destino", str(tmp_path)], check=True, capture_output=True)
    monkeypatch.setenv("WAYTEMPO_LOCALE", str(tmp_path))
    monkeypatch.delenv("WAYTEMPO_IDIOMA", raising=False)
    monkeypatch.setenv("LANGUAGE", os.environ.get("LANGUAGE", ""))
    yield i18n.configurar
    i18n.configurar("pt_BR")


def test_pt_br_mantem_o_texto_do_codigo(idioma):
    assert idioma("pt_BR") == "pt-BR"
    assert _("Meta de hoje") == "Meta de hoje"
    assert datas.br(date(2027, 1, 5)) == "05/01/2027"
    assert datas.data_longa(date(2026, 12, 20)) == "Domingo, 20 de dezembro"
    assert datas.mes_ano(date(2026, 12, 20)) == "dezembro de 2026"
    assert revisao.intervalo_legivel(datetime(2026, 1, 1), datetime(2027, 6, 1)) == "1,4 anos"


def test_en_us_traduz_textos_e_datas(idioma):
    assert idioma("en_US") == "en"
    assert _("Meta de hoje") == "Today's goal"
    assert revisao.ROTULOS["facil"] == "Easy"
    assert datas.br(date(2027, 1, 5)) == "01/05/2027"
    assert datas.ler("01/05/2027") == date(2027, 1, 5)
    assert datas.ler("2027-01-05") == date(2027, 1, 5)
    assert datas.data_longa(date(2026, 12, 20)) == "Sunday, December 20"
    assert datas.data_curta(date(2026, 12, 20)) == "Dec 20"
    assert revisao.intervalo_legivel(datetime(2026, 1, 1), datetime(2027, 6, 1)) == "1.4 years"


def test_idioma_sem_catalogo_cai_no_ingles(idioma, monkeypatch):
    monkeypatch.setenv("LANGUAGE", "fr_FR")
    assert idioma() == "en"
    assert _("Meta de hoje") == "Today's goal"


def test_variavel_do_app_vence_o_sistema(idioma, monkeypatch):
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    monkeypatch.setenv("WAYTEMPO_IDIOMA", "en_US")
    assert idioma() == "en"


def test_fragmentos_validos_e_campos_de_format_batem():
    r = subprocess.run([sys.executable, str(PO), "checar"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
