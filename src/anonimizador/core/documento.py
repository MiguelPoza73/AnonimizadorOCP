"""Carga de un PDF y reconstrucción de su texto con la posición de cada carácter.

Las escrituras suelen venir justificadas palabra a palabra (cada palabra es un
objeto de texto independiente), por lo que no nos fiamos de las "líneas" que
devuelve el PDF: recogemos todos los glifos, los agrupamos por línea base y
reconstruimos los espacios a partir de la separación real entre caracteres.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import pymupdf


@dataclass(slots=True)
class Glifo:
    pagina: int
    x0: float
    x1: float
    base: float  # línea base (coordenada y)
    tam: float  # tamaño de fuente
    negrita: bool
    y0: float = 0.0  # caja vertical del carácter
    y1: float = 0.0
    ocr: bool = False  # leído por OCR de una imagen (no es texto digital)
    giro: int = 0  # página leída girada (90/270): x0…base están en el sistema girado
    caja: tuple[float, float, float, float] | None = None  # caja en la página sin girar


@dataclass(slots=True)
class Tramo:
    """Trozo de una ocurrencia contenido en una única línea de una página."""

    pagina: int
    x0: float
    x1: float
    base: float
    tam: float
    negrita: bool
    y0: float = 0.0
    y1: float = 0.0
    ocr: bool = False
    giro: int = 0
    caja: tuple[float, float, float, float] | None = None

    @property
    def rect(self) -> pymupdf.Rect:
        if self.caja is not None:  # texto girado: caja en la página original
            x0, y0, x1, y1 = self.caja
            return pymupdf.Rect(x0 - 1.5, y0 - 1.5, x1 + 1.5, y1 + 1.5)
        if self.ocr:
            # En una imagen se borran píxeles: caja del OCR con un pequeño margen
            # para no dejar restos de los trazos de las letras.
            return pymupdf.Rect(self.x0 - 1.5, self.y0 - 1.5, self.x1 + 1.5, self.y1 + 1.5)
        # Caja vertical ajustada a la línea para no tocar las líneas vecinas.
        return pymupdf.Rect(self.x0 + 0.1, self.base - 0.72 * self.tam,
                            self.x1 - 0.1, self.base + 0.2 * self.tam)

    @property
    def ancho(self) -> float:
        return self.x1 - self.x0


def plegar_caracter(c: str) -> str:
    """Minúscula sin tildes, garantizando que devuelve exactamente 1 carácter."""
    base = unicodedata.normalize("NFD", c)[0].lower()
    return base[0] if base else c


def plegar(texto: str) -> str:
    return "".join(plegar_caracter(c) for c in texto)


_NUM_PAGINA = re.compile(r"^\s*(?:-\s*)?\d{1,3}(?:\s*-)?\s*$")


@dataclass
class TextoDocumento:
    texto: str
    glifos: list[Glifo | None]
    num_paginas: int
    paginas_sin_texto: list[int] = field(default_factory=list)  # ni texto digital ni OCR legible
    paginas_ocr: list[int] = field(default_factory=list)  # leídas por OCR (numeradas desde 1)
    giros: dict[int, int] = field(default_factory=dict)  # página (desde 0) leída girada → giro
    # Líneas [ini, fin) del membrete de la primera página: el recuadro del notario arriba a la derecha,
    # en texto digital o en una imagen (leída por OCR).
    membrete: list[tuple[int, int]] = field(default_factory=list)
    plegado: str = ""

    def __post_init__(self) -> None:
        if not self.plegado:
            self.plegado = plegar(self.texto)
        assert len(self.plegado) == len(self.texto) == len(self.glifos)

    # ------------------------------------------------------------------ carga
    @classmethod
    def desde_pdf(cls, doc: pymupdf.Document, ocr: bool = False, forzar_ocr: set[int] | None = None,
                  progreso=None, giros: dict[int, int] | None = None, membrete: bool | None = None
                  ) -> "TextoDocumento":
        """`ocr`: leer por OCR las páginas sin texto digital. `forzar_ocr`: números de página
        (desde 0) que se leen siempre por OCR (verificación de un PDF ya anonimizado).
        `membrete`: leer por OCR las imágenes de la cabecera de la primera página (por defecto,
        si se usa OCR)."""
        from .ocr import ocr_disponible

        partes: list[str] = []
        glifos: list[Glifo | None] = []
        sin_texto: list[int] = []
        con_ocr: list[int] = []
        leidas_giradas: dict[int, int] = {}
        forzar_ocr = forzar_ocr or set()
        leer_membrete = (ocr if membrete is None else membrete) and ocr_disponible()
        ocr = (ocr or bool(forzar_ocr)) and ocr_disponible()
        rangos_membrete: list[tuple[int, int]] = []

        def sep(s: str) -> None:
            partes.append(s)
            glifos.extend([None] * len(s))

        for num, page in enumerate(doc):
            lineas = lineas_de_pagina(page)
            if ocr and (num in forzar_ocr or sum(len(l) for l in lineas) < 20):
                lineas = lineas_ocr(page, (giros or {}).get(num))
                con_ocr.append(num + 1)
                giro = next((g.giro for l in lineas for _, g in l if g is not None and g.giro), 0)
                if giro:
                    leidas_giradas[num] = giro
            n_membrete = 0
            if num == 0 and leer_membrete and num + 1 not in con_ocr:
                cabecera = lineas_membrete(page)
                n_membrete = len(cabecera)
                lineas = cabecera + lineas
            if sum(len(l) for l in lineas) < 20:
                sin_texto.append(num + 1)
            if progreso:
                progreso(int(100 * (num + 1) / doc.page_count))
            alto = page.rect.height
            for n, linea in enumerate(lineas):
                texto_linea = "".join(c for c, _ in linea)
                # Números de página sueltos en cabecera/pie: no aportan nada y
                # cortarían frases que continúan en la página siguiente. Solo la
                # primera o la última línea: en un formulario puede haber un número
                # (el de una calle) cerca del pie.
                base = linea[0][1].base if linea[0][1] else 0
                extrema = n == 0 or n == len(lineas) - 1
                if extrema and _NUM_PAGINA.match(texto_linea) and (base > alto * 0.88 or base < alto * 0.1):
                    continue
                inicio = len(glifos)
                for c, g in linea:
                    partes.append(c)
                    glifos.append(g)
                if n < n_membrete or (num == 0 and num + 1 not in con_ocr and _linea_en_membrete(page, linea)):
                    rangos_membrete.append((inicio, len(glifos)))
                sep("\n")
            sep("\n")
        return cls("".join(partes), glifos, doc.page_count, sin_texto, con_ocr, leidas_giradas,
                   membrete=rangos_membrete)

    # --------------------------------------------------------------- búsqueda
    def buscar(self, termino: str) -> list[tuple[int, int]]:
        """Todas las apariciones de `termino` ignorando mayúsculas, tildes y saltos de línea."""
        tokens = plegar(termino).split()
        if not tokens:
            return []
        patron = r"(?<!\w)" + r"\s+".join(re.escape(t) for t in tokens) + r"(?!\w)"
        return [(m.start(), m.end()) for m in re.finditer(patron, self.plegado)]

    def tramos(self, ini: int, fin: int) -> list[Tramo]:
        """Rectángulos (uno por línea) que ocupan los caracteres [ini, fin)."""
        res: list[Tramo] = []
        for g in self.glifos[ini:fin]:
            if g is None:
                continue
            ult = res[-1] if res else None
            if ult and ult.pagina == g.pagina and abs(ult.base - g.base) < 0.3 * g.tam:
                ult.x0 = min(ult.x0, g.x0)
                ult.x1 = max(ult.x1, g.x1)
                ult.tam = max(ult.tam, g.tam)
                ult.y0 = min(ult.y0, g.y0)
                ult.y1 = max(ult.y1, g.y1)
                if g.caja is not None and ult.caja is not None:
                    ult.caja = (min(ult.caja[0], g.caja[0]), min(ult.caja[1], g.caja[1]),
                                max(ult.caja[2], g.caja[2]), max(ult.caja[3], g.caja[3]))
            else:
                res.append(Tramo(g.pagina, g.x0, g.x1, g.base, g.tam, g.negrita, g.y0, g.y1, g.ocr,
                                 g.giro, g.caja))
        return res

    def paginas(self, ini: int, fin: int) -> set[int]:
        return {g.pagina + 1 for g in self.glifos[ini:fin] if g is not None}


def _texto_lineas(lineas) -> str:
    return "\n".join("".join(c for c, _ in l) for l in lineas)


def lineas_ocr(page: pymupdf.Page, giro: int | None = None) -> list[list[tuple[str, Glifo | None]]]:
    """Lee la página por OCR. Si apenas salen palabras reales, prueba a leerla girada
    (hojas escaneadas en horizontal, como cheques) y se queda con la mejor lectura.
    `giro`: orientación ya conocida (al verificar el PDF resultante): no se vuelve a buscar."""
    from .ocr import MIN_PALABRAS, MIN_PALABRAS_GIRADA, palabras_reconocibles, textpage_ocr

    if giro:
        return _lineas_ocr_girada(page, giro)
    mejor = lineas_de_pagina(page, textpage_ocr(page))
    puntos = palabras_reconocibles(_texto_lineas(mejor))
    if puntos >= MIN_PALABRAS:
        return mejor
    for prueba in (90, 270):
        lineas = _lineas_ocr_girada(page, prueba)
        p = palabras_reconocibles(_texto_lineas(lineas))
        if p >= MIN_PALABRAS_GIRADA and p > 2 * puntos:
            return lineas  # ya se lee bien: no hace falta probar el otro sentido
    return mejor


# Zona del membrete del notario: arriba a la derecha de la primera página.
def en_zona_membrete(page_rect: pymupdf.Rect, x0: float, y1: float) -> bool:
    return x0 >= page_rect.width * 0.55 and y1 <= page_rect.height * 0.3


def _linea_en_membrete(page: pymupdf.Page, linea) -> bool:
    """Línea de texto digital del recuadro del notario (arriba a la derecha de la primera página)."""
    gs = [g for _, g in linea if g is not None]
    return bool(gs) and en_zona_membrete(page.rect, min(g.x0 for g in gs), max(g.base for g in gs))


def lineas_membrete(page: pymupdf.Page) -> list[list[tuple[str, Glifo | None]]]:
    """Membrete del notario en la primera página: recuadro o sello con su nombre, dirección,
    teléfono y web, que suele ser una imagen aunque el resto de la página sea texto digital.
    Se leen por OCR las imágenes de la parte superior derecha de la página y cada carácter se
    devuelve a su sitio en la página."""
    from .ocr import DPI, palabras_reconocibles, textpage_ocr

    res: list[list[tuple[str, Glifo | None]]] = []
    zonas: list[pymupdf.Rect] = []
    for info in page.get_image_info():
        r = pymupdf.Rect(info["bbox"]) & page.rect
        if r.is_empty or not en_zona_membrete(page.rect, r.x0, r.y1) or r.width < 40 or r.height < 15:
            continue  # los sellos (a la izquierda o en el centro) no son el membrete
        if any(r in z for z in zonas):
            continue
        zonas.append(r)
        pix = page.get_pixmap(clip=r, dpi=DPI, colorspace=pymupdf.csGRAY)
        with pymupdf.open() as tmp:
            hoja = tmp.new_page(width=r.width, height=r.height)
            hoja.insert_image(hoja.rect, pixmap=pix)
            lineas = lineas_de_pagina(hoja, textpage_ocr(hoja))
        lineas = [l for l in lineas if sum(c.isalnum() for c, _ in l) >= 3]
        leido = _texto_lineas(lineas)
        if sum(c.isalnum() for c in leido) < 6:
            continue  # imagen sin texto (logotipo, firma)
        if palabras_reconocibles(leido) < 1:
            continue  # logotipo o sello que el OCR no sabe leer
        for linea in lineas:
            for _, g in linea:
                if g is not None:
                    g.pagina = page.number
                    g.x0, g.x1, g.y0, g.y1, g.base = g.x0 + r.x0, g.x1 + r.x0, g.y0 + r.y0, g.y1 + r.y0, g.base + r.y0
            res.append(linea)
    return res


def _lineas_ocr_girada(page: pymupdf.Page, giro: int) -> list[list[tuple[str, Glifo | None]]]:
    """OCR de la página girada `giro` grados. Se "fotografía" la página girada, se lee la imagen
    entera y cada carácter se devuelve a su sitio en la página original (donde hay que borrar);
    para reconstruir las líneas se usan las coordenadas de la imagen girada, donde son horizontales."""
    from .ocr import DPI, textpage_ocr

    m = pymupdf.Matrix(DPI / 72, DPI / 72).prerotate(giro)
    pix = page.get_pixmap(matrix=m, colorspace=pymupdf.csGRAY)
    origen = (page.rect * m).top_left  # el píxel (0, 0) de la imagen girada
    # La imagen girada se coloca en una página temporal del mismo tamaño en puntos y se lee
    # como cualquier página escaneada.
    # página temporal (puntos) → píxeles → sistema girado → página original
    a_original = pymupdf.Matrix(DPI / 72, DPI / 72) * pymupdf.Matrix(1, 0, 0, 1, origen.x, origen.y) * ~m
    with pymupdf.open() as tmp:
        hoja = tmp.new_page(width=pix.width * 72 / DPI, height=pix.height * 72 / DPI)
        hoja.insert_image(hoja.rect, pixmap=pix)
        lineas = lineas_de_pagina(hoja, textpage_ocr(hoja))
    for linea in lineas:
        for _, g in linea:
            if g is None:
                continue
            r = pymupdf.Rect(g.x0, g.y0, g.x1, g.y1) * a_original
            g.pagina, g.ocr, g.giro, g.caja = page.number, True, giro, (r.x0, r.y0, r.x1, r.y1)
    return lineas


def lineas_de_pagina(page: pymupdf.Page, textpage: pymupdf.TextPage | None = None
                     ) -> list[list[tuple[str, Glifo | None]]]:
    """Líneas de la página. Con `textpage` (resultado del OCR) se leen de ahí."""
    crudo: list[tuple[str, Glifo]] = []
    es_ocr = textpage is not None
    datos = page.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_LIGATURES | pymupdf.TEXT_MEDIABOX_CLIP,
                          textpage=textpage)
    for bloque in datos["blocks"]:
        if bloque.get("type") != 0:
            continue
        for linea in bloque["lines"]:
            if abs(linea["dir"][1]) > 0.1:  # texto rotado: fuera de alcance
                continue
            for span in linea["spans"]:
                tam = span["size"] or 10.0
                negrita = bool(span["flags"] & 16) or "bold" in span["font"].lower()
                for ch in span["chars"]:
                    c = ch["c"]
                    if not c or c.isspace() or c == "­":
                        continue
                    x0, y0, x1, y1 = ch["bbox"]
                    crudo.append((c, Glifo(page.number, x0, x1, ch["origin"][1], tam, negrita, y0, y1, es_ocr)))

    # Agrupar por línea base.
    crudo.sort(key=lambda t: (round(t[1].base, 1), t[1].x0))
    grupos: list[list[tuple[str, Glifo]]] = []
    for item in crudo:
        if grupos and abs(grupos[-1][0][1].base - item[1].base) < 0.3 * item[1].tam:
            grupos[-1].append(item)
        else:
            grupos.append([item])

    lineas: list[list[tuple[str, Glifo | None]]] = []
    for grupo in grupos:
        grupo.sort(key=lambda t: t[1].x0)
        linea: list[tuple[str, Glifo | None]] = []
        prev: Glifo | None = None
        prev_c = ""
        for c, g in grupo:
            if prev is not None:
                # Negrita simulada por sobreimpresión: mismo carácter casi en el mismo sitio.
                # (con margen relativo al ancho del glifo: "ll" en letra pequeña no lo es).
                if c == prev_c and abs(g.x0 - prev.x0) < min(0.3 * g.tam, 0.5 * (prev.x1 - prev.x0)):
                    prev.x1 = max(prev.x1, g.x1)
                    continue
                if g.x0 - prev.x1 > 0.18 * g.tam:
                    linea.append((" ", None))
            linea.append((c, g))
            prev, prev_c = g, c
        lineas.append(linea)
    return lineas
