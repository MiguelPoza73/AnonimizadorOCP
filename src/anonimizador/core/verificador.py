"""Comprueba sobre el PDF generado que ningún dato original sigue presente."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pymupdf

from .documento import TextoDocumento, plegar

if TYPE_CHECKING:
    from .analizador import Analisis


def verificar(ruta_salida: str | Path, analisis: "Analisis") -> list[str]:
    return verificar_detalle(ruta_salida, analisis)[0]


def verificar_detalle(ruta_salida: str | Path, analisis: "Analisis"):
    """Para cada entidad activa, el número de apariciones en el PDF de salida debe
    ser igual a las apariciones originales menos las que se han tapado (normalmente 0).
    Devuelve (descripciones, entidades pendientes, texto leído del PDF de salida)."""
    with pymupdf.open(ruta_salida) as doc:
        # Las páginas escaneadas se vuelven a leer por OCR: el dato tiene que haber
        # desaparecido de la imagen, no solo del texto.
        salida = TextoDocumento.desde_pdf(doc, forzar_ocr={p - 1 for p in analisis.texto.paginas_ocr},
                                          giros=analisis.texto.giros,
                                          membrete=bool(analisis.texto.membrete))
        meta = plegar(" ".join(v for v in (doc.metadata or {}).values() if v))

    tapados = [(a, b) for a, b, _ in analisis.ocurrencias_finales()]
    pendientes: list[str] = []
    entidades = []
    for ent in analisis.entidades:
        if not ent.activa or len(plegar(ent.valor).strip()) < 3:
            continue
        originales = analisis.texto.buscar(ent.valor)
        cubiertos = sum(1 for a, b in originales if any(x <= a and b <= y for x, y in tapados))
        esperado = len(originales) - cubiertos
        if len(salida.buscar(ent.valor)) > esperado or plegar(ent.valor) in meta:
            pendientes.append(f"{ent.nombre_categoria}: «{ent.valor}»")
            entidades.append(ent)
    return pendientes, entidades, salida
