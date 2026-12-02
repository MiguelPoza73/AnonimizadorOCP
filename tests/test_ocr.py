"""OCR de páginas escaneadas (con documentos ficticios).

La garantía principal: los documentos con texto digital dan exactamente el mismo
resultado con el OCR activado y desactivado. El OCR solo añade las páginas que
antes se quedaban sin anonimizar.
"""
import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.documento import TextoDocumento, plegar
from anonimizador.core.ocr import ocr_disponible
from anonimizador.core.redactor import anonimizar
from conftest import PLANTILLA
from generar_fixtures import crear_escritura, crear_escritura_escaneada, crear_hoja_cotejo

pytestmark = pytest.mark.skipif(not ocr_disponible(), reason="falta el modelo de idioma del OCR")

# Datos de la escritura ficticia que el OCR debe encontrar en la versión escaneada.
ESPERADOS = ["JUAN EJEMPLO PRUEBAS", "MARÍA INVENTADA DE LA SIMULACIÓN", "ALBERTO FICTICIO NOTARIAL",
             "87654321X", "9872023VH5797S0001WX", "Terrassa", "Sabadell"]


def _resumen(a):
    return [(e.categoria, e.valor, e.etiqueta, e.ocurrencias) for e in a.entidades]


@pytest.fixture(scope="module")
def escaneada(tmp_path_factory):
    return crear_escritura_escaneada(tmp_path_factory.mktemp("ocr") / "escaneada.pdf")


@pytest.mark.parametrize("crear", [
    lambda d: crear_escritura(d / "escritura.pdf"),
    lambda d: crear_hoja_cotejo(d / "hoja.pdf"),
    lambda d: PLANTILLA,
], ids=["escritura", "hoja_cotejo", "plantilla"])
def test_documentos_digitales_no_cambian_con_ocr(crear, tmp_path):
    ruta = crear(tmp_path)
    con, sin = analizar(ruta, ocr=True), analizar(ruta, ocr=False)
    assert con.texto.paginas_ocr == []
    assert _resumen(con) == _resumen(sin)
    assert con.avisos == sin.avisos


def test_escritura_escaneada_se_lee_y_anonimiza(escaneada, tmp_path):
    a = analizar(escaneada)
    assert a.texto.paginas_ocr == [1, 2, 3] and a.texto.paginas_sin_texto == []
    assert any("OCR" in av for av in a.avisos)
    valores = " | ".join(plegar(e.valor) for e in a.entidades)
    for dato in ESPERADOS:
        assert plegar(dato) in valores, dato

    r = anonimizar(a, tmp_path / "salida.pdf")
    assert r.correcto, r.pendientes
    # Se vuelve a leer el resultado por OCR: los datos ya no están en la imagen.
    with pymupdf.open(r.ruta_salida) as doc:
        salida = plegar(TextoDocumento.desde_pdf(doc, forzar_ocr={0, 1, 2}).texto)
    for dato in ESPERADOS:
        assert plegar(dato) not in salida, dato
    assert "parte a" in salida and "[notario]" in salida  # las etiquetas sí están


def test_escritura_mixta(tmp_path):
    """Solo la página 2 escaneada: las demás se leen como texto digital."""
    a = analizar(crear_escritura_escaneada(tmp_path / "mixta.pdf", paginas={1}))
    assert a.texto.paginas_ocr == [2]
    parte_a = next(e for e in a.entidades if e.etiqueta == "PARTE A")
    assert 2 in {p for x, y in parte_a.ocurrencias for p in a.texto.paginas(x, y)}


def test_sin_ocr_se_avisa_y_no_se_lee(escaneada):
    a = analizar(escaneada, ocr=False)
    assert a.entidades == []
    assert a.texto.paginas_sin_texto == [1, 2, 3]
    assert any("sin OCR" in av for av in a.avisos)
