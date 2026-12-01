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
    """La plantilla real tiene '*' en lugar de datos: solo deben detectarse la plaza del
    notario y la dirección de su despacho (cláusula de protección de datos), que son reales."""
    a = analizar(PLANTILLA)
    assert sorted(e.valor for e in a.entidades) == ["BARCELONA", "Paseo de Gracia, número 32 1º de Barcelona"]
    assert a.num_paginas == 13


def _por_categoria(a, categoria):
    return {e.valor: e.etiqueta for e in a.entidades if e.categoria == categoria}


def test_nie_se_etiqueta_como_nie(tmp_path):
    a = analizar_texto(tmp_path, "COMPARECEN:\nDon JUAN PÉREZ LÓPEZ, con N.I.E. X1234567L.\n"
                                 "INTERVIENEN: en su nombre. Testigo con NIE Y1234567X.")
    docs = _por_categoria(a, "documentos")
    assert docs["X1234567L"] == "[NIE PARTE A]"
    assert docs["Y1234567X"].startswith("[NIE")


def test_fechas_de_nacimiento_se_conservan(tmp_path):
    a = analizar_texto(tmp_path, "Nacido el 3 de mayo de 1970. Fecha de nacimiento: 01/02/1980. "
                                 "Nacida en Lugo el día 5 de enero de 1975. Otorgada el 4 de junio de 2010.")
    assert list(_por_categoria(a, "fechas")) == ["4 de junio de 2010"]


def test_cuentas_agrupadas_sin_digito_de_control(tmp_path):
    a = analizar_texto(tmp_path, "Se cargará en la 0049 2919 55 4637651211 o en la 0049 2919 5620 1463 7600. "
                                 "Precio: 12345678901234567890 unidades.")
    assert set(_por_categoria(a, "bancarios")) == {"0049 2919 55 4637651211", "0049 2919 5620 1463 7600"}


def test_sociedades_por_forma_juridica_y_bancos(tmp_path):
    a = analizar_texto(tmp_path,
                       "PRÉSTAMO A FAVOR DE BANCO SANTANDER, S.A., con CIF A39000013. Vende PROMOCIONES "
                       "LEVANTE, S. L. U. y compra Construcciones García Hermanos, Sociedad Limitada. "
                       "Paga Unicaja Banco. Según la Circular del Banco de España. El Banco Santander podrá ceder.")
    soc = _por_categoria(a, "sociedades")
    assert {"BANCO SANTANDER, S.A.", "PROMOCIONES LEVANTE, S. L. U.",
            "Construcciones García Hermanos, Sociedad Limitada", "Unicaja Banco"} <= set(soc)
    assert not any("España" in v for v in soc)
    santander = next(e for e in a.entidades if e.valor == "BANCO SANTANDER, S.A.")
    assert len(santander.ocurrencias) == 2  # también "Banco Santander" sin forma jurídica


def test_varios_nombres_con_y_y_compuestos(tmp_path):
    a = analizar_texto(tmp_path, "Le pertenece por compra a don Antonio Rodríguez Palomo y Ana-María Juárez "
                                 "Gualda. Firma como testigo Don Santiago Ramón y Cajal.")
    pers = _por_categoria(a, "personas")
    assert {"Antonio Rodríguez Palomo", "Ana-María Juárez Gualda", "Santiago Ramón y Cajal"} <= set(pers)


def test_administradores_y_representantes(tmp_path):
    a = analizar_texto(tmp_path, "Representada por su apoderado, Luis Martín Gómez. Administrador único: Pedro "
                                 "Sanz Ruiz. Apoderado de BANCO SABADELL, S.A.")
    pers = _por_categoria(a, "personas")
    assert {"Luis Martín Gómez", "Pedro Sanz Ruiz"} <= set(pers)
    assert not any("SABADELL" in v for v in pers)


def test_matriculas(tmp_path):
    a = analizar_texto(tmp_path, "Vehículo con matrícula 1234 BCD y otro con matrícula M-1234-AB. Año 2020.")
    assert set(_por_categoria(a, "matriculas")) == {"1234 BCD", "M-1234-AB"}


def test_documentos_de_extranjeros_y_protocolos(tmp_path):
    a = analizar_texto(tmp_path,
                       "Titular del pasaporte vigente israelí, número 24296640, y de los permisos de "
                       "residencia números E27519122 y E27519135. Escritura bajo el número 1.343 de "
                       "protocolo. Inscrita en la Hoja TF 67954. Papel de la serie IS, número 6934067.")
    valores = {e.valor for e in a.entidades}
    assert {"24296640", "E27519122", "E27519135", "1.343", "TF 67954", "6934067"} <= valores


def test_falsos_positivos_de_personas(tmp_path):
    a = analizar_texto(tmp_path, "NIE Y2880584-D. Además, se solicita del Sr. Registrador la inscripción.")
    assert not _por_categoria(a, "personas")


def test_direcciones_colindantes_y_fechas_partidas(tmp_path):
    a = analizar_texto(tmp_path,
                       "EN ALICANTE, MI RESIDENCIA, A DIECIOCHO DE SEP-\nTIEMBRE DE DOS MIL VEINTICINCO. Casa en "
                       "la calle de las Navas. LINDA por la derecha con la de Bautista Penalva. Vecino de "
                       "03540 Alicante, avenida Maestro José Garbe-\nrí Serrano, número 12, con Permiso de "
                       "Residencia número E26102771.")
    valores = " | ".join(e.valor for e in a.entidades)
    for esperado in ("ALICANTE", "SEP", "calle de las Navas", "Bautista Penalva", "Garbe", "E26102771"):
        assert esperado in valores, esperado


def _hoja_cotejo(ruta):
    """Formulario sintético con la estructura de una hoja de cotejo: rótulos sobre fondo
    azul y valores en casillas blancas (encima o a la derecha del rótulo)."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    azul, blanco = (0.74, 0.77, 0.92), (1, 1, 1)
    page.draw_rect(pymupdf.Rect(30, 30, 575, 820), color=None, fill=azul)

    def casilla(x0, y0, x1, valor, rotulo=None, arriba=False, borde=False):
        r = pymupdf.Rect(x0, y0, x1, y0 + 9)
        if borde:
            page.draw_rect(r, color=(0.23, 0.42, 1.0), fill=None)
        else:
            page.draw_rect(r, color=None, fill=blanco)
        page.insert_text((x0 + 2, y0 + 7), valor, fontname="helv", fontsize=5)
        if rotulo and arriba:
            page.insert_text((x0 + 2, y0 - 2), rotulo, fontname="helv", fontsize=5)
        elif rotulo:
            page.insert_text((x0 - 45, y0 + 7), rotulo, fontname="helv", fontsize=5)

    page.insert_text((36, 48), "Nº", fontname="helv", fontsize=5)
    page.insert_text((87, 48), "Folios", fontname="helv", fontsize=5)
    casilla(34, 50, 62, "4422")
    casilla(85, 50, 115, "48")
    casilla(260, 40, 470, "Tarragona", "Notaría:")
    casilla(260, 53, 470, "Pedro Ficticio Ejemplo", "Notario D/Dª:")
    casilla(530, 53, 570, "9707325", "CUV:")
    casilla(90, 120, 100, "3", "Vendedor")
    casilla(110, 120, 200, "INMUEBLES INVENTADOS, S.L.", borde=True)
    casilla(90, 140, 100, "7", "Comprador")
    casilla(110, 140, 200, "LUCIA FALSA MODELO", borde=True)
    casilla(60, 200, 300, "LUCIA FALSA MODELO", "Nombre", arriba=True)
    casilla(60, 220, 120, "28001", "CP", arriba=True)
    casilla(130, 220, 300, "CALLE", "TIPO DE VÍA", arriba=True)
    casilla(310, 220, 450, "SERRANO", "NOMBRE DE VÍA", arriba=True)
    casilla(60, 240, 120, "97", "Nº", arriba=True)
    casilla(310, 200, 450, "NIF - 12345678Z", "Tipo y número de documento", arriba=True)
    casilla(310, 240, 450, "10/12/1976", "Fecha nacim.", arriba=True)
    casilla(460, 240, 560, "España", "Nacionalidad", arriba=True)
    # Un número en una casilla cerca del pie no es un número de página.
    casilla(60, 745, 120, "26", "Nº", arriba=True)
    page.insert_text((280, 810), "Página 1 de 1", fontname="helv", fontsize=7)
    doc.save(ruta)
    return ruta


def test_hoja_de_cotejo(tmp_path):
    a = analizar(_hoja_cotejo(tmp_path / "hoja.pdf"))
    valores = {e.valor: (e.categoria, e.etiqueta) for e in a.entidades}
    for dato in ("4422", "Tarragona", "Pedro Ficticio Ejemplo", "9707325", "INMUEBLES INVENTADOS, S.L.",
                 "LUCIA FALSA MODELO", "28001", "SERRANO", "97", "12345678Z", "26"):
        assert dato in valores, dato
    assert valores["INMUEBLES INVENTADOS, S.L."][0] == "sociedades"
    assert valores["LUCIA FALSA MODELO"][0] == "personas"
    # Se conservan: rótulos, tipo de vía, folios, nacionalidad, número de orden y fecha de nacimiento.
    for conservado in ("CALLE", "48", "España", "3", "7", "10/12/1976", "Vendedor"):
        assert conservado not in valores, conservado
    # Las dos menciones del comprador comparten etiqueta.
    lucia = next(e for e in a.entidades if e.valor == "LUCIA FALSA MODELO")
    assert len(lucia.ocurrencias) == 2


def test_correspondencias(tmp_path):
    from anonimizador.core.correspondencias import correspondencias, exportar_csv
    a = analizar(_hoja_cotejo(tmp_path / "hoja.pdf"))
    a.entidades[0].activa = False  # lo desmarcado no aparece: no se ha anonimizado
    filas = {c.etiqueta: c for c in correspondencias(a)}
    assert a.entidades[0].etiqueta not in filas
    persona = next(c for c in filas.values() if c.original == "LUCIA FALSA MODELO")
    assert persona.etiqueta.startswith("[PERSONA") and persona.veces == 2 and persona.paginas == "1"
    contenido = exportar_csv(a, tmp_path / "c.csv").read_bytes()
    assert contenido.startswith(b"\xef\xbb\xbf")  # BOM: Excel respeta las tildes
    texto = contenido.decode("utf-8-sig")
    assert "CONFIDENCIAL" in texto and f"{persona.etiqueta};Personas;LUCIA FALSA MODELO;2;1" in texto
