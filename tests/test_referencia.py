"""Referencia: lo que se anonimiza hoy en los documentos de prueba (todos ficticios).

Cualquier cambio en la detección hace fallar este test y muestra la diferencia.
Si el cambio es intencionado (una mejora), se revisa y se actualiza la referencia:

    ACTUALIZAR_REFERENCIA=1 python -m pytest tests/test_referencia.py
"""
import json
import os
import sys
from pathlib import Path

import pytest

from conftest import PLANTILLA, RAIZ
from generar_fixtures import crear_escritura, crear_hoja_cotejo

sys.path.insert(0, str(RAIZ / "tools"))
from regresion import a_json, resumen  # noqa: E402

REFERENCIA = RAIZ / "tests" / "referencia"

CASOS = {
    "escritura_ficticia": lambda d: crear_escritura(d / "escritura.pdf"),
    "hoja_cotejo_sintetica": lambda d: crear_hoja_cotejo(d / "hoja.pdf"),
    "plantilla_compraventa": lambda d: PLANTILLA,
}


@pytest.mark.parametrize("caso", CASOS)
def test_referencia(caso, tmp_path):
    actual = resumen(CASOS[caso](tmp_path))
    ruta = REFERENCIA / f"{caso}.json"
    if os.environ.get("ACTUALIZAR_REFERENCIA") or not ruta.exists():
        ruta.write_text(a_json(actual), encoding="utf-8")
        pytest.skip(f"referencia guardada en {ruta.name}")
    esperado = json.loads(ruta.read_text(encoding="utf-8"))
    assert actual == esperado, f"La detección de «{caso}» ha cambiado respecto a la referencia"
