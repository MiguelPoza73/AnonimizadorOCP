"""Tabla de consulta: qué dato real hay detrás de cada etiqueta.

Es solo informativa: no sirve para revertir el PDF, del que los datos se han
eliminado de forma irreversible. Pero contiene esos datos reales, así que se
guarda siempre en un archivo aparte y no debe enviarse junto con el PDF.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .analizador import Analisis


@dataclass
class Correspondencia:
    etiqueta: str
    categoria: str
    original: str
    veces: int
    paginas: str
    abreviatura: str = ""  # "[*3]" si en algún hueco del PDF la etiqueta no cabía


def correspondencias(analisis: Analisis) -> list[Correspondencia]:
    """Entidades anonimizadas (activas), en el orden en que aparecen en el documento."""
    res = []
    for ent in analisis.entidades:
        if not ent.activa or not ent.ocurrencias:
            continue
        paginas = sorted({p for a, b in ent.ocurrencias for p in analisis.texto.paginas(a, b)})
        res.append(Correspondencia(ent.etiqueta, ent.nombre_categoria, ent.valor, len(ent.ocurrencias),
                                   rango_paginas(paginas), ent.abreviatura or ""))
    return res


def ruta_correspondencias_por_defecto(ruta_pdf: Path) -> Path:
    return ruta_pdf.with_name(f"{ruta_pdf.stem}_correspondencias.csv")


def exportar_csv(analisis: Analisis, ruta: str | Path) -> Path:
    """CSV para Excel en español: separador ';' y UTF-8 con BOM (para que respete las tildes)."""
    ruta = Path(ruta)
    with ruta.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([f"CONFIDENCIAL - Datos ocultados en {analisis.ruta.name}"])
        w.writerow(["Etiqueta", "Categoría", "Texto original", "Veces", "Páginas", "Abreviatura en el PDF"])
        for c in correspondencias(analisis):
            w.writerow([c.etiqueta, c.categoria, c.original, c.veces, c.paginas, c.abreviatura])
    return ruta


def rango_paginas(paginas: list[int]) -> str:
    """[1,2,3,5] -> '1-3, 5'"""
    if not paginas:
        return ""
    trozos, ini, prev = [], paginas[0], paginas[0]
    for p in paginas[1:] + [None]:
        if p is not None and p == prev + 1:
            prev = p
            continue
        trozos.append(str(ini) if ini == prev else f"{ini}-{prev}")
        if p is not None:
            ini = prev = p
    return ", ".join(trozos)
