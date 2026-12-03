"""Lectura por OCR de las páginas escaneadas.

PyMuPDF lleva el motor Tesseract integrado: solo necesita el modelo del idioma
(`assets/tessdata/spa.traineddata`, de https://github.com/tesseract-ocr/tessdata,
licencia Apache 2.0), que va dentro del ejecutable. Todo ocurre en el equipo.

El OCR solo se aplica a las páginas sin texto digital: las demás se leen
exactamente igual que sin OCR.
"""
from __future__ import annotations

import re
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


def _assets() -> Path:
    return ruta_tessdata().parent


_VOCABULARIO: set[str] | None = None


def vocabulario() -> set[str]:
    """Palabras frecuentes del español notarial, bancario y registral (assets/palabras_es.txt)."""
    global _VOCABULARIO
    if _VOCABULARIO is None:
        ruta = _assets() / "palabras_es.txt"
        _VOCABULARIO = set(ruta.read_text(encoding="utf-8").split()) if ruta.exists() else set()
    return _VOCABULARIO


def palabras_reconocibles(texto: str) -> int:
    """Cuántas palabras de 4 letras o más del texto son palabras reales: mide si el OCR ha
    leído la página en la orientación correcta (girada, solo produce letras sueltas)."""
    from .documento import plegar

    voc = vocabulario()
    return sum(1 for w in re.findall(r"[a-z]{4,}", plegar(texto)) if w in voc)


MIN_PALABRAS = 4  # por debajo, se prueba a leer la página girada
MIN_PALABRAS_GIRADA = 3  # girada, basta con 3 si al derecho no salía casi ninguna
