import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.detectores.identificadores import ccc_valido, cif_valido, dni_valido, iban_valido
from anonimizador.core.documento import TextoDocumento, plegar

from conftest import PLANTILLA
from generar_fixtures import crear_hoja_cotejo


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
    # Todas son [PERSONA n], numeradas por orden de aparición (el cónyuge también).
    assert etiquetas == {"PEDRO GÓMEZ RUIZ": "[PERSONA 1]", "ANA LÓPEZ DÍAZ": "[PERSONA 2]",
                         "CARMEN SOLER VIDAL": "[PERSONA 3]", "LUIS MARTÍ PONS": "[PERSONA 4]"}
    # Las menciones abreviadas se anonimizan con la misma etiqueta.
    pedro = next(e for e in a.entidades if e.etiqueta == "[PERSONA 1]")
    assert len(pedro.ocurrencias) == 2


def test_notario(tmp_path):
    a = analizar_texto(tmp_path, "Ante mí, DON JOSÉ MARÍA PÉREZ DE LA FUENTE, Notario del Ilustre Colegio.")
    assert [(e.valor, e.etiqueta) for e in a.entidades if e.categoria == "notario"] == \
           [("JOSÉ MARÍA PÉREZ DE LA FUENTE", "[NOTARIO 1]")]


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
    assert docs["X1234567L"] == "[NIE PERSONA 1]"  # vinculado al compareciente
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


def test_hoja_de_cotejo(tmp_path):
    a = analizar(crear_hoja_cotejo(tmp_path / "hoja.pdf"))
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
    a = analizar(crear_hoja_cotejo(tmp_path / "hoja.pdf"))
    a.entidades[0].activa = False  # lo desmarcado no aparece: no se ha anonimizado
    filas = {c.etiqueta: c for c in correspondencias(a)}
    assert a.entidades[0].etiqueta not in filas
    persona = next(c for c in filas.values() if c.original == "LUCIA FALSA MODELO")
    assert persona.etiqueta.startswith("[PERSONA") and persona.veces == 2 and persona.paginas == "1"
    contenido = exportar_csv(a, tmp_path / "c.csv").read_bytes()
    assert contenido.startswith(b"\xef\xbb\xbf")  # BOM: Excel respeta las tildes
    texto = contenido.decode("utf-8-sig")
    assert "CONFIDENCIAL" in texto and f"{persona.etiqueta};Personas;LUCIA FALSA MODELO;2;1" in texto


def test_escritura_con_recuadros_blancos_no_es_hoja_de_cotejo(escritura_ficticia, tmp_path):
    """Regresión de la 0.2.0: una escritura con recuadros blancos detrás de las líneas
    (como la cláusula de protección de datos de algunas notarías) se tomaba por hoja de
    cotejo y dejaban de aplicarse los detectores de escritura."""
    doc = pymupdf.open(escritura_ficticia)
    for page in doc:
        # Un recuadro blanco por línea, contiguos, a partir de la 4ª línea de cada página.
        bases = sorted({round(ch["origin"][1], 1) for b in page.get_text("rawdict")["blocks"]
                        for l in b.get("lines", []) for sp in l["spans"] for ch in sp["chars"]})
        for base in bases[3:-1]:
            page.draw_rect(pymupdf.Rect(85, base - 10, 515, base + 3.6), color=None, fill=(1, 1, 1),
                           overlay=False)
    ruta = tmp_path / "con_recuadros.pdf"
    doc.save(ruta)
    original = analizar(escritura_ficticia)
    con_recuadros = analizar(ruta)
    assert [(e.valor, e.etiqueta) for e in con_recuadros.entidades] == \
           [(e.valor, e.etiqueta) for e in original.entidades]


# Sociedades con el nombre entre comillas (forma jurídica dentro o fuera, comillas dobles o repetidas).
COMILLAS = [
    ('"Comercial del Norte de la Ribera SL"', "Comercial del Norte de la Ribera"),
    ("«Hornos de la Vega, S.L.»", "Hornos de la Vega"),
    ("“TALLERES DEL SUR DE LA MANCHA” S.L.", "TALLERES DEL SUR DE LA MANCHA"),
    ("““ACEITES DE LA SIERRA SL”", "ACEITES DE LA SIERRA"),
    ('""GRANJAS DEL VALLE SL"', "GRANJAS DEL VALLE"),
    ("“PAPELERA DE LA COSTA SL”", "PAPELERA DE LA COSTA"),
]


def test_sociedades_entre_comillas(tmp_path):
    texto = ("Comparece en nombre de {}, con CIF B00000001. Vende {} a {}.\nCede a {}, a {} y a {} sus derechos. "
             "Firman también COMERCIAL DEL NORTE DE LA RIBERA, S.L., Talleres del Sur de la Mancha y "
             "PAPELERA DE LA COSTA SL.").format(*(c for c, _ in COMILLAS))
    # Las fuentes básicas del PDF no tienen comillas tipográficas: se usa una fuente que trae PyMuPDF.
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="F0", fontbuffer=pymupdf.Font("cjk").buffer)
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), texto, fontname="F0", fontsize=10)
    doc.save(tmp_path / "comillas.pdf")
    a = analizar(tmp_path / "comillas.pdf")
    t = a.texto
    tapados = [(x, y, e) for x, y, e in a.ocurrencias_finales()]
    for entre_comillas, nombre in COMILLAS:
        # Se tapa entero: comillas, conectores en minúscula ("de la") y forma jurídica.
        (ini, fin), = t.buscar(entre_comillas)
        tapa = [e for x, y, e in tapados if x <= ini and fin <= y]
        assert tapa and tapa[0].categoria == "sociedades", entre_comillas
        # Con y sin comillas, con y sin forma jurídica: la misma etiqueta.
        ent = tapa[0]
        assert plegar(ent.clave) == plegar(nombre).lower()
        assert "“" not in ent.valor and '"' not in ent.valor and "«" not in ent.valor
    for suelto in ("COMERCIAL DEL NORTE DE LA RIBERA, S.L.", "Talleres del Sur de la Mancha", "PAPELERA DE LA COSTA SL"):
        ini, fin = t.buscar(suelto)[-1]  # la aparición sin comillas (la última)
        tapa = [e for x, y, e in tapados if x <= ini and fin <= y]
        con_comillas = next(e for e in a.entidades if e.categoria == "sociedades"
                            and plegar(e.clave) == plegar(suelto.split(",")[0].removesuffix(" SL")).lower())
        assert tapa and tapa[0] is con_comillas, suelto


def test_sociedad_extranjera_entre_comillas(tmp_path):
    texto = ("El socio único ““GLOBAL PRUEBAS INTERNATIONAL LIMITED” (Hong Kong), en ejercicio de sus competencias. "
             "Dicha Sociedad “GLOBAL PRUEBAS INTERNATIONAL LIMITED” asume las participaciones. "
             "Abono transferencia de GLOBAL PRUEBAS INTERNATIONAL.")
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="F0", fontbuffer=pymupdf.Font("cjk").buffer)
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), texto, fontname="F0", fontsize=10)
    doc.save(tmp_path / "ltd.pdf")
    a = analizar(tmp_path / "ltd.pdf")
    soc, = [e for e in a.entidades if e.categoria == "sociedades"]
    assert soc.clave == "global pruebas international" and len(soc.ocurrencias) == 3


@pytest.mark.parametrize("frase, esperado", [
    ("con domicilio a estos efectos en 28024 Ciudad, calle Inventada, número 25, puerta C, provisto de DNI",
     "28024 Ciudad, calle Inventada, número 25, puerta C"),
    ("con domicilio en Avenida Ficticia, número 42, 1º 1ª y D.N.I. 12345678-Z. ------- De otra parte",
     "Avenida Ficticia, número 42, 1º 1ª"),
    ("con domicilio en calle Falsa 22, Local Uno, 08999 Ciudad, con CIF B12345678, en su calidad de socio",
     "calle Falsa 22, Local Uno, 08999 Ciudad"),
    ("con domicilio en Av. Imaginaria 42, 1º de Ciudad, responde personalmente y con carácter solidario",
     "Av. Imaginaria 42, 1º de Ciudad"),
    ("el de calle Ficticia, número 11, piso 1º, 07000 Ciudad (Provincia), con las formalidades establecidas",
     "calle Ficticia, número 11, piso 1º, 07000 Ciudad (Provincia)"),
    ("con domicilio social en calle Supuesta, número 3, piso 4º A, 07002 Ciudad. Constituida",
     "calle Supuesta, número 3, piso 4º A, 07002 Ciudad"),
])
def test_domicilio_acaba_donde_debe(tmp_path, frase, esperado):
    a = analizar_texto(tmp_path, frase)
    doms = [" ".join(a.texto.texto[x:y].split()) for x, y, e in a.ocurrencias_finales() if e.categoria == "domicilios"]
    assert esperado in doms, doms


def test_traslado_de_domicilio_no_es_una_direccion(tmp_path):
    a = analizar_texto(tmp_path, "Trasladó su domicilio social al actual en virtud de escritura autorizada por mí.")
    assert not [e for e in a.entidades if e.categoria == "domicilios"]


def test_verbo_tras_el_nombre(tmp_path):
    a = analizar_texto(tmp_path, "PRIMERA.- Don CARLOS PRUEBA EJEMPLO VENDE Y TRANSMITE la finca descrita.")
    assert "CARLOS PRUEBA EJEMPLO" in _por_categoria(a, "personas")
