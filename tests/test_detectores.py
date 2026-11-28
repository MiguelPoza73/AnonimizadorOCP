import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.detectores.identificadores import ccc_valido, cif_valido, dni_valido, iban_valido
from anonimizador.core.documento import TextoDocumento

from conftest import PLANTILLA


def texto(cadena: str) -> TextoDocumento:
    """TextoDocumento a partir de una cadena (sin PDF), para probar detectores."""
    return TextoDocumento(cadena, [None] * len(cadena), 1)


def analizar_texto(tmp_path, cadena: str):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), cadena, fontname="cour", fontsize=10)
    ruta = tmp_path / "t.pdf"
    doc.save(ruta)
    return analizar(ruta)


@pytest.mark.parametrize("valor,esperado", [
    ("12345678Z", True), ("12.345.678-Z", True), ("12345678A", False),
    ("X1234567L", True), ("X1234567A", False),
])
def test_dni(valor, esperado):
    assert dni_valido(valor) is esperado


def test_cif():
    assert cif_valido("B12345674")
    assert not cif_valido("B12345675")


def test_iban_y_ccc():
    assert iban_valido("ES91 2100 0418 4502 0005 1332")
    assert not iban_valido("ES92 2100 0418 4502 0005 1332")
    assert ccc_valido("2100 0418 45 0200051332")
    assert not ccc_valido("2100 0418 46 0200051332")


def test_fecha_de_ley_no_se_anonimiza(tmp_path):
    a = analizar_texto(tmp_path, "Conforme al Real Decreto Legislativo 1/2004, de 5 de marzo, y la "
                                 "STS de 9 de julio de 2018. Otorgada el día 3 de abril de 2021.")
    fechas = [e.valor for e in a.entidades if e.categoria == "fechas"]
    assert fechas == ["3 de abril de 2021"]


def test_fecha_en_letra(tmp_path):
    a = analizar_texto(tmp_path, "En Madrid, a VEINTIUNO DE ENERO DE DOS MIL VEINTICINCO.")
    assert [e.valor for e in a.entidades if e.categoria == "fechas"] == ["VEINTIUNO DE ENERO DE DOS MIL VEINTICINCO"]


def test_comparecientes_y_conyuge(tmp_path):
    a = analizar_texto(tmp_path,
                       "COMPARECEN:\nDe una parte, Don PEDRO GÓMEZ RUIZ, mayor de edad, casado con Doña ANA "
                       "LÓPEZ DÍAZ, vecino de Madrid. Y de otra, Doña CARMEN SOLER VIDAL y Don LUIS MARTÍ "
                       "PONS, mayores de edad.\nINTERVIENEN: en su propio nombre.\nEl señor GÓMEZ RUIZ "
                       "vende a CARMEN SOLER.")
    etiquetas = {e.valor: e.etiqueta for e in a.entidades if e.categoria == "personas"}
    assert etiquetas["PEDRO GÓMEZ RUIZ"] == "PARTE A"
    assert etiquetas["ANA LÓPEZ DÍAZ"].startswith("[PERSONA")
    assert etiquetas["CARMEN SOLER VIDAL"] == "PARTE B1"
    assert etiquetas["LUIS MARTÍ PONS"] == "PARTE B2"
    # Las menciones abreviadas se anonimizan con la misma etiqueta.
    parte_a = next(e for e in a.entidades if e.etiqueta == "PARTE A")
    assert len(parte_a.ocurrencias) == 2


def test_notario(tmp_path):
    a = analizar_texto(tmp_path, "Ante mí, DON JOSÉ MARÍA PÉREZ DE LA FUENTE, Notario del Ilustre Colegio.")
    assert [(e.valor, e.etiqueta) for e in a.entidades if e.categoria == "notario"] == \
           [("JOSÉ MARÍA PÉREZ DE LA FUENTE", "[NOTARIO]")]


def test_identificadores(tmp_path):
    a = analizar_texto(tmp_path, "Referencia catastral 9872023VH5797S0001WX. Cuenta IBAN ES91 2100 0418 "
                                 "4502 0005 1332. Tel. 612345678. Email: a.b@c.es. NIF B12345674. "
                                 "Precio 600.000,00 euros. Registro de la Propiedad número 2 de Girona, "
                                 "tomo 1.234, libro 56, folio 78, finca número 9.012.")
    cats = {e.categoria for e in a.entidades}
    assert {"catastro", "bancarios", "contacto", "documentos", "registro"} <= cats
    assert not any("600.000" in e.valor for e in a.entidades)


@pytest.mark.skipif(not PLANTILLA.exists(), reason="plantilla no disponible")
def test_plantilla_sin_falsos_positivos():
    """La plantilla real tiene '*' en lugar de datos: no debe detectarse nada."""
    a = analizar(PLANTILLA)
    assert a.entidades == []
    assert a.num_paginas == 13
