"""Lectura por OCR de las páginas escaneadas.

PyMuPDF lleva el motor Tesseract integrado: solo necesita el modelo del idioma
(`assets/tessdata/spa.traineddata`, de https://github.com/tesseract-ocr/tessdata,
licencia Apache 2.0), que va dentro del ejecutable. Todo ocurre en el equipo.

El OCR solo se aplica a las páginas sin texto digital: las demás se leen
exactamente igual que sin OCR.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

IDIOMA = "spa"
DPI = 300  # resolución a la que se "fotografía" la página para leerla


def ruta_tessdata() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    candidato = base / "anonimizador" / "assets" / "tessdata"
    if candidato.exists():
        return candidato
    return Path(__file__).resolve().parents[1] / "assets" / "tessdata"


def ocr_disponible() -> bool:
    return (ruta_tessdata() / f"{IDIOMA}.traineddata").exists()


def textpage_ocr(page: pymupdf.Page) -> pymupdf.TextPage:
    """Texto de la página entera leído por OCR, con la posición de cada carácter."""
    return page.get_textpage_ocr(language=IDIOMA, dpi=DPI, full=True, tessdata=str(ruta_tessdata()))
