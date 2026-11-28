import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))

from generar_fixtures import crear_escritura  # noqa: E402

PLANTILLA = RAIZ / "tests" / "datos" / "modelo-estandar-de-COMPRAVENTA.pdf"


@pytest.fixture(scope="session")
def escritura_ficticia(tmp_path_factory) -> Path:
    return crear_escritura(tmp_path_factory.mktemp("pdf") / "escritura_ficticia.pdf")
