"""Aplica la anonimización al PDF: borra el texto original y escribe la etiqueta."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from .analizador import Analisis, abrir_pdf
from .documento import Tramo, lineas_de_pagina
from .verificador import verificar

_ANCHO_COURIER = 0.6  # ancho de cada carácter de Courier en unidades de tamaño de fuente
_TAM_MIN = 4.5


@dataclass
class Resultado:
    ruta_salida: Path
    sustituciones: int
    pendientes: list[str] = field(default_factory=list)  # valores que siguen apareciendo
    avisos: list[str] = field(default_factory=list)

    @property
    def correcto(self) -> bool:
        return not self.pendientes


def ruta_salida_por_defecto(ruta: Path) -> Path:
    return ruta.with_name(f"{ruta.stem}_anonimizado.pdf")


def anonimizar(analisis: Analisis, ruta_salida: str | Path | None = None, progreso=None) -> Resultado:
    ruta_salida = Path(ruta_salida) if ruta_salida else ruta_salida_por_defecto(analisis.ruta)
    if ruta_salida.resolve() == analisis.ruta.resolve():
        raise ValueError("El archivo de salida no puede sobrescribir el original.")

    texto = analisis.texto
    ocurrencias = analisis.ocurrencias_finales()

    # Etiqueta a escribir por página: (tramo, etiqueta)
    por_pagina: dict[int, list[tuple[Tramo, str | None]]] = defaultdict(list)
    for ini, fin, ent in ocurrencias:
        tramos = texto.tramos(ini, fin)
        if not tramos:
            continue
        principal = max(tramos, key=lambda t: t.ancho) if len(tramos) > 1 else tramos[0]
        # Preferimos el primer tramo salvo que sea mucho más estrecho que el mayor.
        if tramos[0].ancho >= principal.ancho * 0.6:
            principal = tramos[0]
        for t in tramos:
            por_pagina[t.pagina].append((t, ent.etiqueta if t is principal else None))

    avisos = list(analisis.avisos)
    with abrir_pdf(analisis.ruta) as doc:
        total = max(1, len(por_pagina))
        for i, (num, elementos) in enumerate(sorted(por_pagina.items())):
            page = doc[num]
            rects = [t.rect for t, _ in elementos]
            antes = _glifos_fuera(page, rects)
            for r in rects:
                page.add_redact_annot(r, fill=(1, 1, 1))
            # Página escaneada: el dato está en la imagen y se borran sus píxeles.
            escaneada = any(t.ocr for t, _ in elementos)
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS if escaneada
                                  else pymupdf.PDF_REDACT_IMAGE_NONE,
                                  graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                  text=pymupdf.PDF_REDACT_TEXT_REMOVE)
            if _glifos_fuera(page, rects) != antes:
                avisos.append(f"Página {num + 1}: parte del texto no anonimizado se ha desplazado "
                              "al reescribir la página. Revísala visualmente.")
            for tramo, etiqueta in elementos:
                if etiqueta:
                    _escribir_etiqueta(page, tramo, etiqueta)
            if progreso:
                progreso(int(80 * (i + 1) / total))

        _limpiar(doc)
        ruta_salida.parent.mkdir(parents=True, exist_ok=True)
        doc.save(ruta_salida, garbage=4, deflate=True, clean=True)

    pendientes = verificar(ruta_salida, analisis)
    if progreso:
        progreso(100)
    return Resultado(ruta_salida, len(ocurrencias), pendientes, avisos)


def _glifos_fuera(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> Counter:
    """Huella (carácter, x, y) de los glifos que NO están en zonas a anonimizar."""
    huella: Counter = Counter()
    for linea in lineas_de_pagina(page):
        for c, g in linea:
            if g is None:
                continue
            centro = pymupdf.Point((g.x0 + g.x1) / 2, g.base - g.tam * 0.3)
            if any(centro in r for r in rects):
                continue
            huella[(c, round(g.x0), round(g.base))] += 1
    return huella


def _escribir_etiqueta(page: pymupdf.Page, tramo: Tramo, etiqueta: str) -> None:
    ancho_disp = max(tramo.ancho, 1.0)
    # Huecos muy cortos (folio "90", inscripción "2ª"): etiqueta compacta legible.
    for candidata in (etiqueta, "[*]", "*"):
        etiqueta = candidata
        if ancho_disp / (_ANCHO_COURIER * len(etiqueta)) >= min(6.5, tramo.tam):
            break
    tam = min(tramo.tam, ancho_disp / (_ANCHO_COURIER * len(etiqueta)))
    tam = max(tam, _TAM_MIN)
    ancho_txt = _ANCHO_COURIER * tam * len(etiqueta)
    # Centrado sobre el hueco y alineado a la línea base original.
    x = tramo.x0 + max(0.0, (ancho_disp - ancho_txt) / 2)
    if ancho_txt > ancho_disp:
        x = tramo.x0 - (ancho_txt - ancho_disp) / 2
    y = tramo.base - (tramo.tam - tam) * 0.35
    page.insert_text((x, y), etiqueta, fontname="Courier-Bold" if tramo.negrita else "Courier",
                     fontsize=tam, color=(0, 0, 0))


def _limpiar(doc: pymupdf.Document) -> None:
    """Metadatos, XMP, anotaciones, formularios, adjuntos y marcadores pueden contener datos."""
    doc.set_metadata({k: "" for k in ("title", "author", "subject", "keywords", "creator",
                                      "producer", "creationDate", "modDate")})
    doc.del_xml_metadata()
    for nombre in list(doc.embfile_names()):
        doc.embfile_del(nombre)
    for page in doc:
        for widget in list(page.widgets() or []):
            page.delete_widget(widget)
        annot = page.first_annot
        while annot:
            annot = page.delete_annot(annot)
    if doc.get_toc():
        doc.set_toc([])
