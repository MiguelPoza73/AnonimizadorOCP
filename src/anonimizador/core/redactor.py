"""Aplica la anonimización al PDF: borra el texto original y escribe la etiqueta."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from .analizador import Analisis, abrir_pdf
from .entidades import Entidad
from .documento import Tramo, lineas_de_pagina
from .verificador import verificar_detalle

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


def anonimizar(analisis: Analisis, ruta_salida: str | Path | None = None, progreso=None,
               abreviador: "Abreviador | None" = None) -> Resultado:
    """`abreviador`: compartido entre los documentos de un expediente."""
    ruta_salida = Path(ruta_salida) if ruta_salida else ruta_salida_por_defecto(analisis.ruta)
    if ruta_salida.resolve() == analisis.ruta.resolve():
        raise ValueError("El archivo de salida no puede sobrescribir el original.")

    texto = analisis.texto
    ocurrencias = analisis.ocurrencias_finales()

    # Etiquetas que no caben en su hueco: abreviatura única [*1], [*2]… (se vuelven a asignar
    # en cada generación y se muestran en la tabla de consulta).
    for e in analisis.entidades:
        e.abreviatura = None
    abreviador = abreviador or Abreviador()

    # Etiqueta a escribir por página: (tramo, entidad cuya etiqueta se escribe en él)
    por_pagina: dict[int, list[tuple[Tramo, Entidad | None]]] = defaultdict(list)
    completas: dict[int, str] = {}  # página (desde 0) que se tapa entera → etiqueta
    for ini, fin, ent in ocurrencias:
        if ent.pagina_completa is not None:
            completas[ent.pagina_completa] = ent.etiqueta
            continue
        tramos = texto.tramos(ini, fin)
        if not tramos:
            continue
        principal = max(tramos, key=lambda t: t.ancho) if len(tramos) > 1 else tramos[0]
        # Preferimos el primer tramo salvo que sea mucho más estrecho que el mayor.
        if tramos[0].ancho >= principal.ancho * 0.6:
            principal = tramos[0]
        for t in tramos:
            por_pagina[t.pagina].append((t, ent if t is principal else None))

    avisos = list(analisis.avisos)
    with abrir_pdf(analisis.ruta) as doc:
        _redactar(doc, por_pagina, completas, avisos, progreso, abreviador)
        _limpiar(doc)
        ruta_salida.parent.mkdir(parents=True, exist_ok=True)
        doc.save(ruta_salida, garbage=4, deflate=True, clean=True)

    pendientes, entidades, salida = verificar_detalle(ruta_salida, analisis)
    # Segunda pasada en las páginas escaneadas: el OCR no siempre lee igual la misma imagen y,
    # al releer el resultado, puede aparecer un dato marcado que en la primera lectura no se vio
    # (p. ej. una línea de cuenta en la segunda copia de un cheque). Se borra ahí también.
    for _ in range(2):
        if not entidades or not texto.paginas_ocr:
            break
        extra: dict[int, list[tuple[Tramo, Entidad | None]]] = defaultdict(list)
        for ent in entidades:
            for a, b in salida.buscar(ent.valor):
                tramos = [t for t in salida.tramos(a, b) if t.ocr]
                for k, t in enumerate(tramos):
                    extra[t.pagina].append((t, ent if k == 0 else None))
        if not extra:
            break
        temporal = ruta_salida.with_name(ruta_salida.stem + ".tmp.pdf")
        with pymupdf.open(ruta_salida) as doc:
            _redactar(doc, extra, {}, [], None, abreviador)
            doc.save(temporal, garbage=4, deflate=True, clean=True)
        temporal.replace(ruta_salida)
        pendientes, entidades, salida = verificar_detalle(ruta_salida, analisis)
    if progreso:
        progreso(100)
    return Resultado(ruta_salida, len(ocurrencias), pendientes, avisos)


class Abreviador:
    """Asigna [*1], [*2]… a las etiquetas que no caben en algún hueco. Va por etiqueta: en un
    expediente, el mismo dato tiene la misma abreviatura en todos los documentos."""

    def __init__(self) -> None:
        self.por_etiqueta: dict[str, str] = {}

    def __call__(self, ent: Entidad) -> str:
        if ent.etiqueta not in self.por_etiqueta:
            self.por_etiqueta[ent.etiqueta] = f"[*{len(self.por_etiqueta) + 1}]"
        ent.abreviatura = self.por_etiqueta[ent.etiqueta]
        return ent.abreviatura


def _redactar(doc: pymupdf.Document, por_pagina: dict[int, list[tuple[Tramo, Entidad | None]]],
              completas: dict[int, str], avisos: list[str], progreso, abreviador: Abreviador) -> None:
    for num, etiqueta in completas.items():
        _tapar_pagina(doc[num], etiqueta)
    total = max(1, len(por_pagina))
    for i, (num, elementos) in enumerate(sorted(por_pagina.items())):
        if num in completas:
            continue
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
        for tramo, ent in elementos:
            if ent is not None:
                _escribir_etiqueta(page, tramo, ent, abreviador)
        if progreso:
            progreso(int(80 * (i + 1) / total))


def _tapar_pagina(page: pymupdf.Page, etiqueta: str) -> None:
    """Copia de un documento de identidad: se elimina todo el contenido de la página
    (imágenes, texto y dibujos) y queda solo la etiqueta en el centro."""
    page.add_redact_annot(page.rect, fill=(1, 1, 1))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_REMOVE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED,
                          text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    r = page.rect
    caja = pymupdf.Rect(r.x0 + 60, r.height / 2 - 40, r.x1 - 60, r.height / 2 + 40)
    page.draw_rect(caja, color=(0.6, 0.6, 0.6), width=0.8)
    page.insert_textbox(caja + (0, 28, 0, 0), etiqueta, fontname="Courier-Bold", fontsize=14,
                        align=pymupdf.TEXT_ALIGN_CENTER, color=(0, 0, 0))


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


def _candidatas(ent: Entidad, abreviador: Abreviador):
    """La etiqueta completa y, si no cabe, la abreviatura única de la entidad ([*3] o *3)."""
    yield ent.etiqueta
    abreviatura = abreviador(ent)
    yield abreviatura
    yield abreviatura.strip("[]")


def _escribir_etiqueta(page: pymupdf.Page, tramo: Tramo, ent: Entidad, abreviador: Abreviador) -> None:
    if tramo.caja is not None and tramo.giro % 180:
        _escribir_etiqueta_girada(page, tramo, ent, abreviador)
        return
    ancho_disp = max(tramo.ancho, 1.0)
    # Huecos muy cortos (folio "90", inscripción "2ª"): abreviatura única legible.
    for candidata in _candidatas(ent, abreviador):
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


def _escribir_etiqueta_girada(page: pymupdf.Page, tramo: Tramo, ent: Entidad, abreviador: Abreviador) -> None:
    """Página escaneada en horizontal (cheques): la etiqueta sigue la dirección del texto,
    de abajo arriba (giro 90) o de arriba abajo (giro 270), centrada en el hueco."""
    r = tramo.rect
    largo = r.height  # el texto corre en vertical en la página original
    for candidata in _candidatas(ent, abreviador):
        tam = min(tramo.tam, largo / (_ANCHO_COURIER * len(candidata)))
        if tam >= min(6.5, tramo.tam):
            break
    tam = max(tam, _TAM_MIN)
    largo_txt = _ANCHO_COURIER * tam * len(candidata)
    margen = max(0.0, (largo - largo_txt) / 2)
    centro_x = (r.x0 + r.x1) / 2
    if tramo.giro == 90:  # de abajo arriba: la línea base queda a la derecha de las letras
        punto = (centro_x + tam * 0.35, r.y1 - margen)
    else:  # 270: de arriba abajo
        punto = (centro_x - tam * 0.35, r.y0 + margen)
    page.insert_text(punto, candidata, fontname="Courier", fontsize=tam, rotate=tramo.giro, color=(0, 0, 0))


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
