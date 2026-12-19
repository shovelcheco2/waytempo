from pathlib import Path

import pytest

from waytempo.core.trilha import Curriculo

DADOS = Path(__file__).parent / "dados"


@pytest.fixture
def curriculo():
    return Curriculo.carregar(DADOS)
