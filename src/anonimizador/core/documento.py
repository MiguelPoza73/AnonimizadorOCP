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

    @property
    def rect(self) -> pymupdf.Rect:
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
    plegado: str = ""

    def __post_init__(self) -> None:
        if not self.plegado:
            self.plegado = plegar(self.texto)
        assert len(self.plegado) == len(self.texto) == len(self.glifos)

    # ------------------------------------------------------------------ carga
    @classmethod
    def desde_pdf(cls, doc: pymupdf.Document, ocr: bool = False, forzar_ocr: set[int] | None = None,
                  progreso=None) -> "TextoDocumento":
        """`ocr`: leer por OCR las páginas sin texto digital. `forzar_ocr`: números de página
        (desde 0) que se leen siempre por OCR (verificación de un PDF ya anonimizado)."""
        from .ocr import ocr_disponible, textpage_ocr

        partes: list[str] = []
        glifos: list[Glifo | None] = []
        sin_texto: list[int] = []
        con_ocr: list[int] = []
        forzar_ocr = forzar_ocr or set()
        ocr = (ocr or bool(forzar_ocr)) and ocr_disponible()

        def sep(s: str) -> None:
            partes.append(s)
            glifos.extend([None] * len(s))

        for num, page in enumerate(doc):
            lineas = lineas_de_pagina(page)
            if ocr and (num in forzar_ocr or sum(len(l) for l in lineas) < 20):
                lineas = lineas_de_pagina(page, textpage_ocr(page))
                con_ocr.append(num + 1)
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
                for c, g in linea:
                    partes.append(c)
                    glifos.append(g)
                sep("\n")
            sep("\n")
        return cls("".join(partes), glifos, doc.page_count, sin_texto, con_ocr)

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
            else:
                res.append(Tramo(g.pagina, g.x0, g.x1, g.base, g.tam, g.negrita, g.y0, g.y1, g.ocr))
        return res

    def paginas(self, ini: int, fin: int) -> set[int]:
        return {g.pagina + 1 for g in self.glifos[ini:fin] if g is not None}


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
            if abs(linea["dir"][1]) > 0.1:  # texto rotado: fuera de alcance v1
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
