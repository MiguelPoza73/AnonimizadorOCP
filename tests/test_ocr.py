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
    assert "[persona 1]" in salida and "[notario 1]" in salida  # las etiquetas sí están


def test_escritura_mixta(tmp_path):
    """Solo la página 2 escaneada: las demás se leen como texto digital."""
    a = analizar(crear_escritura_escaneada(tmp_path / "mixta.pdf", paginas={1}))
    assert a.texto.paginas_ocr == [2]
    juan = next(e for e in a.entidades if e.valor == "JUAN EJEMPLO PRUEBAS")
    assert 2 in {p for x, y in juan.ocurrencias for p in a.texto.paginas(x, y)}


def test_sin_ocr_se_avisa_y_no_se_lee(escaneada):
    a = analizar(escaneada, ocr=False)
    assert a.entidades == []
    assert a.texto.paginas_sin_texto == [1, 2, 3]
    assert any("sin OCR" in av for av in a.avisos)


@pytest.fixture(scope="module")
def anexos(tmp_path_factory):
    from generar_fixtures import crear_anexos_escaneados
    ruta = crear_anexos_escaneados(tmp_path_factory.mktemp("anexos") / "anexos.pdf")
    a = analizar(ruta)
    salida = anonimizar(a, ruta.with_name("anexos_anon.pdf"))
    with pymupdf.open(salida.ruta_salida) as doc:
        leido = TextoDocumento.desde_pdf(doc, forzar_ocr={p - 1 for p in a.texto.paginas_ocr}, giros=a.texto.giros)
    return a, salida, leido


def _texto_pagina(t: TextoDocumento, pagina: int) -> str:
    """Texto plegado de una página (desde 1), sin espacios: se comparan datos sin espacios."""
    return plegar("".join(c for c, g in zip(t.texto, t.glifos) if g is not None and g.pagina == pagina - 1))


def _sin_espacios(t: str) -> str:
    return plegar(t).replace(" ", "")


def test_anexos_se_verifican(anexos):
    a, salida, _ = anexos
    assert a.texto.paginas_ocr == [4, 5, 6, 7]
    assert salida.correcto, salida.pendientes


def test_copia_de_documento_de_identidad_se_tapa_entera(anexos):
    a, salida, leido = anexos
    ent = next(e for e in a.entidades if e.pagina_completa is not None)
    assert ent.pagina_completa == 3 and ent.etiqueta == "[COPIA DE DOCUMENTO DE IDENTIDAD 1]"
    with pymupdf.open(salida.ruta_salida) as doc:
        assert doc[3].get_images() == []  # la foto y el escaneo han desaparecido
    assert _sin_espacios("COPIA DE DOCUMENTO DE IDENTIDAD") in _texto_pagina(leido, 4)


def test_ficha_con_rotulos_mal_leidos(anexos):
    _, _, leido = anexos
    pagina = _texto_pagina(leido, 5)
    for dato in ("12345678z", "pruebas", "ejemplo", "ficticio", "inventada", "932111222"):
        assert dato not in pagina, dato
    assert "[persona1]" in pagina and "[notario1]" in pagina  # nombre al revés = PERSONA 1; "Hotario:" = notario


def test_bloque_de_titularidad(anexos):
    a, _, leido = anexos
    pagina = _texto_pagina(leido, 6)
    for dato in ("falso", "prueba", "roberto", "87654321x"):
        assert dato not in pagina, dato
    assert "[persona" in pagina
    # Solo el nombre, como [PERSONA n]; ni etiqueta [TITULAR] ni los rótulos de la tabla.
    assert not any("TITULAR" in e.etiqueta for e in a.entidades)
    assert "apellidosnombre/razonsocial" in pagina


def test_cheque_girado(anexos):
    a, _, leido = anexos
    assert a.texto.giros == {6: 90}
    pagina = _texto_pagina(leido, 7)
    for dato in ("maria", "simulacion", "16/09/2025", "00491234560000420027"):
        assert dato not in pagina, dato
    assert "cienmileuros" in pagina  # el importe se conserva
