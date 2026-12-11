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


def crear_escritura(ruta: str | Path, datos: dict = DATOS, repeticiones: int = 3) -> Path:
    """Como Ghostscript en las escrituras reales: cada palabra es un objeto de texto
    independiente y la justificación se consigue repartiendo el espacio entre palabras."""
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
                y = 70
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
            "OTRO TITULAR FICTICIO 87654321X", "CALLE FALSA 1 BARCELONA", "CARGAS PROPIAS",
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
    """Informe de Word (.docx) como el que escribiría la IA. Un párrafo dado como lista se escribe en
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
