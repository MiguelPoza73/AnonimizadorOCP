"""Genera escrituras sintéticas (datos ficticios) con la maquetación del modelo real:
Courier 12 pt, texto justificado, varias páginas y números de página al pie."""
from __future__ import annotations

from pathlib import Path

import pymupdf

LETRAS = "TRWAGMYFPDXBNJZSQVHLCKE"


def dni(numero: int) -> str:
    return f"{numero:08d}{LETRAS[numero % 23]}"


def iban_es(ccc: str) -> str:
    numero = int("".join(str(int(c, 36)) for c in ccc + "ES00"))
    return f"ES{98 - numero % 97:02d}{ccc}"


def agrupar(iban: str) -> str:
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


DATOS = {
    "notario": "ALBERTO FICTICIO NOTARIAL",
    "vendedor": "JUAN EJEMPLO PRUEBAS",
    "comprador": "MARÍA INVENTADA DE LA SIMULACIÓN",
    "conyuge": "LUCÍA FALSA MODELO",
    "dni_vendedor": dni(12345678),
    "dni_comprador": dni(87654321),
    "iban": agrupar(iban_es("21000418450200051332")),
    "catastro": "9872023VH5797S0001WX",
    "domicilio_vendedor": "calle de los Ensayos número 12, piso 3º, puerta 2ª",
    "domicilio_comprador": "avenida Imaginaria 45, bajos",
    "finca": "la calle del Ejemplo número 7, planta 1ª, puerta 4ª, de Sabadell",
    "fecha": "veintiocho de noviembre de dos mil veintiséis",
    "fecha_num": "15/03/2010",
    "telefono": "612 345 678",
    "email": "juan.ejemplo@correo-ficticio.es",
    "idufir": "08123000456789",
    "csv": "ABCD1234EFGH5678",
}


def texto_escritura(d: dict = DATOS) -> list[str]:
    return [
        "NÚMERO: 1.234",
        "COMPRA-VENTA",
        f"EN BARCELONA, mi residencia, a {d['fecha']}.",
        f"Ante mí, {d['notario']}, Notario del Ilustre Colegio Notarial de Cataluña,",
        "COMPARECEN:",
        f"De una parte, Don {d['vendedor']}, mayor de edad, casado con Doña {d['conyuge']}, "
        f"jubilado, vecino de Terrassa, con domicilio en {d['domicilio_vendedor']}, y provisto de "
        f"D.N.I. número {d['dni_vendedor']}. Teléfono {d['telefono']} y correo {d['email']}.",
        f"Y de otra, Doña {d['comprador']}, mayor de edad, soltera, ingeniera, vecina de Sabadell, "
        f"con domicilio en {d['domicilio_comprador']}, y provista de D.N.I. número {d['dni_comprador']}.",
        "INTERVIENEN:",
        "En su propio nombre y derecho. Les identifico mediante el cotejo de sus respectivos documentos "
        "de identidad que me exhiben; y asegurando tener y teniendo a mi juicio, la capacidad legal "
        "necesaria para formalizar esta escritura de COMPRAVENTA,",
        "EXPONEN:",
        "PRIMERO.- DESCRIPCIÓN, INSCRIPCIÓN Y TITULARIDAD DE LA FINCA.",
        f"Que Don {d['vendedor']} es dueño, del pleno dominio y por el título que se dirá, de la "
        "siguiente FINCA URBANA, que ha sido hasta la fecha su domicilio habitual:",
        f"- Finca sita en {d['finca']}. Tiene una superficie de ochenta metros cuadrados.",
        "COEFICIENTE: 5,25 por ciento.",
        "INSCRIPCIÓN: Registro de la Propiedad número 3 de Sabadell, al tomo 2.345, libro 678, "
        f"folio 90, finca número 11.223, inscripción 2ª. IDUFIR: {d['idufir']}.",
        f"REFERENCIA CATASTRAL: {d['catastro']}.",
        f"TÍTULO.- Le pertenece por compra a Don Pedro Anterior Vendedor, en escritura otorgada el {d['fecha_num']}.",
        "SEGUNDO.- CARGAS DE LA FINCA. Libre de cargas según nota simple informativa con código "
        f"seguro de verificación {d['csv']}.",
        "TERCERO.- Advierto que lo transmitido queda afecto al pago del I.B.I. conforme al artículo 64 "
        "del Texto Refundido de la Ley de Haciendas Locales (R.D.L. 2/2004, de 5 de marzo).",
        "PRECIO.- El precio de esta venta es la cantidad de DOSCIENTOS MIL EUROS (200.000,00 €), "
        f"que se paga mediante transferencia a la cuenta con IBAN {d['iban']} de la parte vendedora.",
        "El señor EJEMPLO PRUEBAS y la señora INVENTADA DE LA SIMULACIÓN manifiestan su conformidad.",
        "Los datos serán tratados según la Ley Orgánica 3/2018 de 5 de diciembre de Protección de Datos.",
        "OTORGAMIENTO Y AUTORIZACIÓN",
        "Así lo otorgan y firman conmigo. Y yo el Notario, doy fe.",
    ]


def _partir(parrafo: str, max_car: int) -> list[list[str]]:
    lineas, actual = [], []
    for palabra in parrafo.split():
        if actual and len(" ".join(actual + [palabra])) > max_car:
            lineas.append(actual)
            actual = []
        actual.append(palabra)
    if actual:
        lineas.append(actual)
    return lineas


def crear_escritura(ruta: str | Path, datos: dict = DATOS, repeticiones: int = 3, y_inicio: float = 70) -> Path:
    """Como Ghostscript en las escrituras reales: cada palabra es un objeto de texto
    independiente y la justificación se consigue repartiendo el espacio entre palabras.
    `y_inicio`: dónde empieza el texto de la primera página (deja sitio a un membrete)."""
    ruta = Path(ruta)
    doc = pymupdf.open()
    parrafos = texto_escritura(datos)
    cuerpo = parrafos[:8] + parrafos[8:] * repeticiones  # varias páginas
    tam, interlinea, margen_x, ancho = 12, 13.6, 90, 420
    ancho_car = 0.6 * tam
    page, y = None, 0.0
    for p in cuerpo:
        lineas = _partir(p, int(ancho // ancho_car))
        for n, palabras in enumerate(lineas):
            if page is None or y > 770:
                page = doc.new_page(width=596, height=842)
                page.insert_text((290, 815), str(doc.page_count), fontname="cour", fontsize=10)
                y = y_inicio if doc.page_count == 1 else 70
            ultima = n == len(lineas) - 1
            ocupado = sum(len(w) for w in palabras) * ancho_car
            huecos = len(palabras) - 1
            sep = ancho_car if (ultima or huecos == 0) else (ancho - ocupado) / huecos
            x = margen_x
            for w in palabras:
                page.insert_text((x, y), w, fontname="cour", fontsize=tam)
                x += len(w) * ancho_car + sep
            y += interlinea
        y += 6
    doc.set_metadata({"title": f"Escritura {datos['vendedor']}", "author": datos["notario"]})
    doc.save(ruta)
    return ruta


HOJA = {
    "notaria": "Tarragona", "notario": "Pedro Ficticio Ejemplo", "vendedor": "INMUEBLES INVENTADOS, S.L.",
    "comprador": "LUCIA FALSA MODELO", "nombre": "LUCIA FALSA MODELO", "documento": "NIF - 12345678Z",
    "nacionalidad": "España",
}


def crear_hoja_cotejo(ruta: str | Path, valores: dict | None = None) -> Path:
    """Formulario sintético con la estructura de una hoja de cotejo: rótulos sobre fondo
    azul y valores en casillas blancas (encima o a la derecha del rótulo)."""
    v = {**HOJA, **(valores or {})}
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
    casilla(260, 40, 470, v["notaria"], "Notaría:")
    casilla(260, 53, 470, v["notario"], "Notario D/Dª:")
    casilla(530, 53, 570, "9707325", "CUV:")
    casilla(90, 120, 100, "3", "Vendedor")
    casilla(110, 120, 200, v["vendedor"], borde=True)
    casilla(90, 140, 100, "7", "Comprador")
    casilla(110, 140, 200, v["comprador"], borde=True)
    casilla(60, 200, 300, v["nombre"], "Nombre", arriba=True)
    casilla(60, 220, 120, "28001", "CP", arriba=True)
    casilla(130, 220, 300, "CALLE", "TIPO DE VÍA", arriba=True)
    casilla(310, 220, 450, "SERRANO", "NOMBRE DE VÍA", arriba=True)
    casilla(60, 240, 120, "97", "Nº", arriba=True)
    casilla(310, 200, 450, v["documento"], "Tipo y número de documento", arriba=True)
    casilla(310, 240, 450, "10/12/1976", "Fecha nacim.", arriba=True)
    casilla(460, 240, 560, v["nacionalidad"], "Nacionalidad", arriba=True)
    # Un número en una casilla cerca del pie no es un número de página.
    casilla(60, 745, 120, "26", "Nº", arriba=True)
    page.insert_text((280, 810), "Página 1 de 1", fontname="helv", fontsize=7)
    doc.save(ruta)
    return ruta


def escanear(origen: str | Path, ruta: str | Path, dpi: int = 200, paginas: set[int] | None = None) -> Path:
    """Convierte páginas de un PDF en imágenes (sin texto), como un escaneo.
    `paginas`: números de página (desde 0) a escanear; por defecto, todas."""
    ruta = Path(ruta)
    src = pymupdf.open(origen)
    out = pymupdf.open()
    for page in src:
        if paginas is not None and page.number not in paginas:
            out.insert_pdf(src, from_page=page.number, to_page=page.number)
            continue
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        nueva = out.new_page(width=page.rect.width, height=page.rect.height)
        nueva.insert_image(nueva.rect, pixmap=pix)
    out.save(ruta)
    return ruta


def crear_escritura_escaneada(ruta: str | Path, paginas: set[int] | None = None) -> Path:
    """Escritura ficticia con todas (o algunas) de sus páginas escaneadas."""
    ruta = Path(ruta)
    digital = crear_escritura(ruta.with_name(ruta.stem + "_digital.pdf"))
    return escanear(digital, ruta, paginas=paginas)


def crear_anexos_escaneados(ruta: str | Path) -> Path:
    """Escritura ficticia (digital) seguida de anexos escaneados como los de una escritura real:
    copia de un permiso de residencia, una ficha de consulta con rótulos (algunos mal escritos,
    como los lee el OCR), una nota registral con bloque de titularidad y un cheque en horizontal."""
    ruta = Path(ruta)
    base = crear_escritura(ruta.with_name(ruta.stem + "_base.pdf"))
    doc = pymupdf.open(base)
    fuente = dict(fontname="helv", fontsize=12)

    def pagina(lineas, x=70, y=90, salto=22):
        page = doc.new_page(width=596, height=842)
        for k, linea in enumerate(lineas):
            page.insert_text((x, y + k * salto), linea, **fuente)
        return page

    pagina(["PERMISO DE RESIDENCIA  E12345678", "APELLIDOS / SURNAME: EJEMPLO PRUEBAS",
            "NOMBRE / NAME: JUAN", "FECHA DE NACIMIENTO / DATE OF BIRTH: 01 01 1970",
            "NACIONALIDAD / NATIONALITY: ESP", "IDESPE123456789Y1234567X<<<<<<",
            "7001011M3001019ESP<<<<<<<<<<<0", "EJEMPLO<<PRUEBAS<<JUAN<<<<<<<<<"])
    pagina(["INFORMACION VISITA", "DATOS GENERALES", "Num. documento: 12345678Z",
            "Nombreyapellidos: PRUEBAS, JUAN EJEMPLO", "Nacionalidad: ESPANA",
            "Hotario: ALBERTO FICTICIO NOTARIAL", "Localizacion: CALLE INVENTADA 12",
            "08022 BARCELONA", "Fax 932111222", "Comentarios: (Ninguno)"])
    pagina(["INFORMACION REGISTRAL", "Codigo Registro: 08123", "TITULARIDAD",
            "Apellidos Nombre / Razon social NIF Derecho", "FALSO PRUEBA ROBERTO 87654321X", "CALLE FALSA 1 BARCELONA", "CARGAS PROPIAS",
            "No hay cargas registradas"])
    cheque = doc.new_page(width=596, height=842)
    for k, linea in enumerate(["Banco Inventado, S.A.     Cheque Bancario", "Paguese por este cheque a:",
                               "MARIA INVENTADA DE LA SIMULACION", "Euros: CIEN MIL EUROS",
                               "Fecha: 16/09/2025", "Cuenta 00491234560000420027",
                               "Entidad pagadora: Banco Inventado, S.A. Oficina central del banco",
                               "Numero de cheque 1234567 para el pago de la compraventa"]):
        # Texto girado 90º: la hoja se escaneó en horizontal.
        cheque.insert_text((150 + k * 30, 700), linea, rotate=90, **fuente)
    doc.save(ruta.with_name(ruta.stem + "_digital.pdf"))
    escanear(ruta.with_name(ruta.stem + "_digital.pdf"), ruta, dpi=200,
             paginas=set(range(doc.page_count - 4, doc.page_count)))
    return ruta


# Membrete del notario (recuadro en la cabecera de la primera página, como imagen).
MEMBRETE = ["ALBERTO FICTICIO NOTARIAL", "NOTARIO", "CALLE INVENTADA 12, 3", "Tlf. 93 111 22 33",
            "08099 - CIUDADELA", "www.notariaficticia.com"]
# IBAN ficticios (válidos) del justificante de transferencia.
IBAN_ORDENANTE = iban_es("21000418450200051332")
IBAN_BENEFICIARIO = iban_es("00491500051234567892")


def _imagen_membrete(lineas: list[str]) -> pymupdf.Pixmap:
    with pymupdf.open() as tmp:
        hoja = tmp.new_page(width=230, height=110)
        hoja.draw_rect(pymupdf.Rect(3, 3, 227, 107), color=(0, 0, 0), width=1.5)
        for k, t in enumerate(lineas):
            ancho = pymupdf.get_text_length(t, fontname="hebo", fontsize=10)
            hoja.insert_text(((230 - ancho) / 2, 20 + 16 * k), t, fontname="hebo", fontsize=10)
        return hoja.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)


def crear_justificantes_escaneados(ruta: str | Path) -> Path:
    """Escritura ficticia con el membrete del notario (imagen) en la primera página, seguida de una
    certificación catastral y un justificante de transferencia escaneados. Reproducen lo que el OCR
    leía como personas: rótulos («IBAN DEL ORDENANTE», «NIF/NIE Derecho Domicilio fiscal»), el pie de
    la notaría con restos de la línea, la sociedad con «S L» separado o mal leído («$ L») y un IBAN
    en minúsculas con basura detrás."""
    ruta = Path(ruta)
    base = crear_escritura(ruta.with_name(ruta.stem + "_base.pdf"), repeticiones=1, y_inicio=170)
    doc = pymupdf.open(base)
    doc[0].insert_image(pymupdf.Rect(330, 25, 560, 135), pixmap=_imagen_membrete(MEMBRETE))
    # Sello a la izquierda (no es el membrete: no se lee ni se tapa).
    doc[0].insert_image(pymupdf.Rect(40, 25, 190, 80), pixmap=_imagen_membrete(["SELLO DE PRUEBA"]))
    fuente = dict(fontname="helv", fontsize=12)

    def pagina(lineas, x=60, y=90, salto=22):
        page = doc.new_page(width=596, height=842)
        for k, linea in enumerate(lineas):
            page.insert_text((x, y + k * salto), linea, **fuente)

    pagina(["CERTIFICACION CATASTRAL DESCRIPTIVA Y GRAFICA",
            "Solicitante: NOTARIA 12 DE CIUDADELA. os del Catastro. Solo podra utilizarse",
            "Finalidad: CERT", "Titularidad",
            "Apellidos Nombre / Razon social : NIF/NIE Derecho Domicilio fiscal ; K 5",
            "TRANSPORTES GALAICOS S L 100,00% de propiedad",
            "La informacion que contiene el presente certificado solo podra utilizarse",
            "NOTARIA 12 DE CIUDADELA ro. Solo podra utilizarse para el ejercicio de las competencias",
            # El OCR parte el sello en dos rótulos.
            "Solicitante: NOTARIA", "Finalidad: 12DECIUDADELA escritura publica",
            # Fila de titulares sin el encabezado (el OCR no lo ha leído) y su domicilio en la línea siguiente.
            "SANCHEZ DE OTERO ROSA X1234567L AV IMAGINADA 22",
            "07999 CIUDADELA [PROVINCIA]"])
    ordenante = agrupar(IBAN_ORDENANTE)
    pagina(["ORDEN DE EMISION DE TRASPASOS",
            "ORDENANTE: IBAN DEL ORDENANTE",
            f"NOMBRE: TRANSPORTES GALAICOS $ L, {IBAN_ORDENANTE}",
            "TITULARES",
            "Z TRANSPORTES GALAICOS S L '",
            "BENEFICIARIO: IBAN DEL BENEFICIARIO",
            f"NOMBRE: BANCO IMAGINARIO S.A. {IBAN_BENEFICIARIO}",
            "IMPORTE: 1.000,00 EUROS",
            "Banco beneficiario: BANCO IMAGINARIO , OFICINA CENTRO",
            "Referencia del ordenante: NOTPROVIDED",
            "Total gastos ordenante: 13,00 EUR",
            "Ordenante: Transportes Galaicos S L Titulares: Transportes Galaicos S L",
            f"Iban del ordenante: Es{ordenante[2:]} p"])
    doc.save(ruta.with_name(ruta.stem + "_digital.pdf"))
    escanear(ruta.with_name(ruta.stem + "_digital.pdf"), ruta, dpi=200,
             paginas=set(range(doc.page_count - 2, doc.page_count)))
    return ruta


def crear_expediente(carpeta: str | Path) -> list[Path]:
    """Expediente ficticio: la escritura y su hoja de cotejo, con las mismas personas escritas de
    otra forma (en otro orden, sin tildes, con otras mayúsculas), como en los documentos reales."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    escritura = crear_escritura(carpeta / "escritura.pdf")
    hoja = crear_hoja_cotejo(carpeta / "hoja_cotejo.pdf", {
        "notaria": "Barcelona",
        "notario": "Alberto Ficticio Notarial",          # mayúsculas distintas
        "vendedor": "PRUEBAS EJEMPLO, JUAN",             # apellidos delante
        "comprador": "MARIA INVENTADA DE LA SIMULACION",  # sin tildes
        "nombre": "MARIA INVENTADA DE LA SIMULACION",
        "documento": "NIF - 87654321X",                  # el DNI de la compradora
    })
    return [escritura, hoja]

if __name__ == "__main__":
    import sys
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    destino = Path(args[0] if args else "escritura_ficticia.pdf")
    # --escaneada: la misma escritura, pero con las páginas como imágenes (para probar el OCR).
    print(crear_escritura_escaneada(destino) if "--escaneada" in sys.argv else crear_escritura(destino))


def crear_informe(ruta: str | Path, parrafos: list[str | list[str]], encabezado: str = "",
                  tabla: list[list[str]] | None = None) -> Path:
    """Informe de Word (.docx) escrito con etiquetas. Un párrafo dado como lista se escribe en
    varios fragmentos (runs), como hace Word al editar: ["Comparece [PERS", "ONA 1]"]. Los fragmentos
    que empiezan por ** van en negrita."""
    import docx  # python-docx: solo para las pruebas

    d = docx.Document()
    if encabezado:
        d.sections[0].header.paragraphs[0].text = encabezado
    for p in parrafos:
        par = d.add_paragraph()
        for trozo in ([p] if isinstance(p, str) else p):
            run = par.add_run(trozo.removeprefix("**"))
            run.bold = trozo.startswith("**")
    if tabla:
        t = d.add_table(rows=len(tabla), cols=len(tabla[0]))
        for i, fila in enumerate(tabla):
            for j, celda in enumerate(fila):
                t.cell(i, j).text = celda
    ruta = Path(ruta)
    d.save(ruta)
    return ruta


# Informe del OCP («Comunicación de operativa») con datos ficticios y la maquetación real:
# tablas sin bordes, nombres largos que siguen en la línea de abajo y celdas centradas.
INFORME_OCP = {
    "notario1": "Alberto Ficticio Notarial",
    "notario2": "Rosa Supuesta-Inventada Prueba",
    "acreedora": "LUCÍA EJEMPLO PRUEBAS",
    "deudor": "MARCOS FICTICIO INVENTADO",
    "representante": "HUGO SIMULADO CASO",
    "sociedad": "ACME FICTICIA HOLDINGS LTD",
    "socio": "Tomás Prueba Falsete",
    "banco": "ZETA BANK (EUROPE) SE",
    "dni1": dni(11111111), "dni2": dni(22222222), "dni3": dni(33333333),
    "dni_n1": dni(44444444), "dni_n2": dni(55555555),
    "pasaporte": "098765432X",
    "expediente": "993099990001", "relacionado": "993099990002", "sepblac": "D01099990001",
    "referencia": "4321/2019", "asunto": "1234-2021", "protocolo": "1234",
    "web": "https://www.acme-ficticia.example/",
}


def crear_informe_ocp(ruta: str | Path, d: dict = INFORME_OCP) -> Path:
    doc = pymupdf.open()
    fuente = {"fontname": "helv", "fontsize": 8}

    def linea(page, x, y, texto, centrado_en=None):
        if centrado_en is not None:  # celda centrada: x es el centro de la columna
            x = centrado_en - pymupdf.get_text_length(texto, **fuente) / 2
        page.insert_text((x, y), texto, **fuente)

    p = doc.new_page()
    y = 40
    for t in ["ÓRGANO CENTRALIZADO DE PREVENCIÓN DEL BLANQUEO (OCP)", "Consejo General del Notariado",
              "COMUNICACIÓN DE OPERATIVA", f"Expedientes:{d['expediente']}",
              "En virtud de lo establecido en el artículo 27.2 de la Ley 10/2010 de 28 de abril y en el "
              "artículo 44.2.b)", "del Reglamento aprobado por RD 304/2014 de 5 de mayo, se remite en nombre "
              "y por cuenta de los siguientes", "notarios:",
              f"1. {d['dni_n1']} {d['notario1']}", f"2. {d['dni_n2']} {d['notario2']}", "Resumen:",
              "Préstamo personal de Lucía Ejemplo Pruebas, residente en Luxemburgo, a Marcos Ficticio",
              "Inventado, con la garantía de la sociedad ACME FICTICIA HOLDINGS LTD, constituida en Barbados.",
              "Intervinientes y descripción en las operaciones comunicadas",
              f"1.- PRÉSTAMO O CRÉDITO PERSONAL (Protocolo {d['protocolo']} - 2023 del Notario Rosa Supuesta-",
              "Inventada Prueba)"]:
        linea(p, 40, y, t)
        y += 12
    cols = (40, 200, 290, 360)
    for x, t in zip(cols, ["Intervinientes", "Tipo", "Nº doc", "Persona(s) relacionada(s)"]):
        linea(p, x, y, t)
    y += 12
    for x, t in zip(cols, [d["acreedora"], "Acreedor", d["dni1"], ""]):
        linea(p, x, y, t)
    y += 12
    for x, t in zip(cols, ["MARCOS FICTICIO", "Deudor/acreditado", d["dni2"],
                           "- Representante, Titular Real: HUGO"]):
        linea(p, x, y, t)
    y += 12
    linea(p, cols[0], y, "INVENTADO")
    linea(p, cols[3], y, f"SIMULADO CASO ( {d['dni3']} )")
    y += 12
    for x, t in zip(cols, [d["sociedad"], "Socios", "", ""]):
        linea(p, x, y, t)
    y += 12
    for t in ["1) Con fecha 3 de marzo de 2023",
              "Lucía Ejemplo es una empresaria, nacida el 22-02-1980, que opera junto a su socio Tomás Prueba",
              "Falsete. Ejemplo ha usado Acme Ficticia Holdings Ltd para transferir fondos desde el banco",
              f"{d['banco']}, filial en Frankfurt (Alemania). Hay peticiones de la Policía Nacional y una",
              f"comunicación previa con número de asunto {d['asunto']}. Su web ({d['web']}) cita la",
              "Orden HFP/115/2023. Representante y titular real, en la Comunidad de Madrid."]:
        linea(p, 40, y, t)
        y += 12

    p = doc.new_page()
    y = 40
    linea(p, 40, y, "Relación de documentos que se adjuntan:")
    y += 12
    linea(p, 40, y, "Tipo documento")
    linea(p, 0, y, "Nombre CTL", centrado_en=240)
    linea(p, 300, y, "Descripción del documento")
    y += 14
    filas = [("Copia de protocolo", "F19otros1.pdf", [
                f"Copia del documento Libro de protocolo general nº {d['protocolo']} de D/.Dña", "",
                "Rosa Supuesta-Inventada Prueba de Madrid de 3 de marzo de 2023"]),
             ("Informe de actividad-IUI", "F19otros2.xlsx", [
                "Informe de actividad para LUCÍA EJEMPLO", "", f"PRUEBAS ( {d['dni1']} )"])]
    for tipo, ctl, desc in filas:
        linea(p, 300, y, desc[0])
        linea(p, 40, y + 10, tipo)
        linea(p, 0, y + 10, ctl, centrado_en=240)
        linea(p, 300, y + 20, desc[2])
        y += 34
    # Notario comunicante: el nombre del archivo, centrado y partido en dos líneas.
    linea(p, 0, y, "Notario_Alberto", centrado_en=240)
    linea(p, 40, y + 10, "Notario Comunicante")
    linea(p, 300, y + 10, f"Notario_{d['notario1']}")
    linea(p, 0, y + 20, "Ficticio Notarial.txt", centrado_en=240)
    y += 34
    for t in ["Expedientes relacionados con este que han sido comunicados al SEPBLAC"]:
        linea(p, 40, y, t)
        y += 12
    for x, t in zip((40, 120, 200), ["Expediente", "Fecha", "Motivo"]):
        linea(p, x, y, t)
    y += 12
    for x, t in zip((40, 120, 200), [d["relacionado"], "01/02/2022",
                                     f"Relacionado a través de {d['deudor']}, con Pasaporte"]):
        linea(p, x, y, t)
    linea(p, 200, y + 10, d["pasaporte"])
    y += 24
    linea(p, 40, y, "Personas incluidas en esta comunicación por las que el SEPBLAC ha solicitado información")
    y += 12
    for x, t in zip((40, 120, 300), [d["sepblac"], d["acreedora"], d["referencia"]]):
        linea(p, x, y, t)
    y += 24
    linea(p, 40, y, "Firma Autorizada")
    linea(p, 40, y + 12, "Área de Gestión y Planificación - SEPBLAC - Banco de España. c/ Alcalá, 48. 28014 Madrid")
    ruta = Path(ruta)
    doc.save(ruta)
    return ruta
