"""Cobertura: qué caracteres exactos se tapan en los documentos de prueba ficticios.

Es más estricta que la referencia de detección: no mira las etiquetas, sino que ningún
carácter que antes se tapaba quede ahora a la vista. Un cambio en las etiquetas no debe
tocarla. Si un cambio tapa MÁS (una mejora), se revisa y se actualiza con
ACTUALIZAR_REFERENCIA=1; si destapa algo, es una regresión.
"""
import json
import os
import sys

import pytest

from conftest import PLANTILLA, RAIZ
from generar_fixtures import crear_escritura, crear_hoja_cotejo

sys.path.insert(0, str(RAIZ / "tools"))
from regresion import _indices, cobertura  # noqa: E402

REFERENCIA = RAIZ / "tests" / "referencia"

CASOS = {
    "escritura_ficticia": lambda d: crear_escritura(d / "escritura.pdf"),
    "hoja_cotejo_sintetica": lambda d: crear_hoja_cotejo(d / "hoja.pdf"),
    "plantilla_compraventa": lambda d: PLANTILLA,
}


@pytest.mark.parametrize("caso", CASOS)
def test_cobertura(caso, tmp_path):
    actual = cobertura(CASOS[caso](tmp_path))
    ruta = REFERENCIA / f"cobertura_{caso}.json"
    if os.environ.get("ACTUALIZAR_REFERENCIA") or not ruta.exists():
        ruta.write_text(json.dumps(actual) + "\n", encoding="utf-8")
        pytest.skip(f"cobertura guardada en {ruta.name}")
    esperado = json.loads(ruta.read_text(encoding="utf-8"))
    assert actual["texto"] == esperado["texto"], "el texto leído del documento ha cambiado"
    destapados = _indices(esperado["tapado"]) - _indices(actual["tapado"])
    assert not destapados, f"«{caso}»: {len(destapados)} caracteres que antes se tapaban quedan a la vista"
    assert actual["tapado"] == esperado["tapado"], f"«{caso}» tapa más que antes: revisa y actualiza la referencia"
