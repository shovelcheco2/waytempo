import os
import tempfile

# Config e pastas são calculadas na importação a partir de HOME e XDG: sem isto um
# teste distraído cria pastas e grava dados na casa real de quem roda a suíte.
_CASA = tempfile.mkdtemp(prefix="waytempo-testes-")
os.environ["HOME"] = _CASA
for _var, _sub in (
    ("XDG_CONFIG_HOME", ".config"),
    ("XDG_DATA_HOME", ".local/share"),
    ("XDG_CACHE_HOME", ".cache"),
    ("XDG_STATE_HOME", ".local/state"),
):
    os.environ[_var] = os.path.join(_CASA, _sub)

from pathlib import Path

import pytest

from waytempo.core.trilha import Curriculo

DADOS = Path(__file__).parent / "dados"


@pytest.fixture
def curriculo():
    return Curriculo.carregar(DADOS)
