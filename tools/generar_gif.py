"""Genera docs/assets/como_funciona.gif: animación del README que muestra cómo los datos de
un texto notarial (inventado) se sustituyen por etiquetas.

    python tools/generar_gif.py [salida.gif]

Necesita Pillow y una fuente sans (Inter si está instalada; si no, DejaVu Sans).
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "assets" / "como_funciona.gif"

# Texto ficticio: (texto, etiqueta). Sin etiqueta = se conserva.
TEXTO = [
    ("Ante mí, ", None), ("Alberto Ruiz Soler", "[NOTARIO]"), (", Notario de Valencia, comparece Doña ", None),
    ("Lucía Martín Ortega", "[PERSONA 1]"), (", con DNI ", None), ("12345678Z", "[DNI 1]"),
    (" y domicilio en ", None), ("calle Mayor, número 5, de Sagunto", "[DOMICILIO 1]"),
    (". El ", None), ("3 de marzo de 2025", "[FECHA]"), (" vende la finca con referencia catastral ", None),
    ("9872023VH5797S0001WX", "[REF. CATASTRAL]"), (" a Don ", None), ("Eduardo García Pons", "[PERSONA 2]"),
    (", que paga 150.000 euros por transferencia a la cuenta ", None),
    ("ES91 2100 0418 4502 0005 1332", "[IBAN 1]"), (".", None),
]

ANCHO, MARGEN, TAM_TEXTO, TAM_TITULO, INTERLINEA = 900, 44, 21, 32, 34
FONDO, TARJETA, BORDE, TEXTO_C, TITULO_C = "#F6F7F9", "#FFFFFF", "#DDE1E6", "#1F2328", "#1F2328"
RESALTE, ETIQUETA_F, ETIQUETA_T = "#FDE7A8", "#E6E9EE", "#3B4250"


def _fuente(tam: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
    candidatas = (["/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"] if negrita else
                  ["/usr/share/fonts/opentype/inter/Inter-Regular.otf"])
    candidatas += ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf", "arial.ttf"]
    for c in candidatas:
        try:
            return ImageFont.truetype(c, tam)
        except OSError:
            continue
    return ImageFont.load_default()


F_TEXTO, F_TITULO = _fuente(TAM_TEXTO), _fuente(TAM_TITULO, negrita=True)


def _palabras(estado: list[str]) -> list[tuple[str, str, int]]:
    """estado[i]: 'original', 'resaltado' o 'etiqueta' para cada trozo de TEXTO.
    Devuelve (palabra con su espacio, estilo, índice del trozo)."""
    res = []
    for i, ((texto, etiqueta), est) in enumerate(zip(TEXTO, estado)):
        if etiqueta and est == "etiqueta":
            res.append((etiqueta, "etiqueta", i))
            continue
        estilo = "resaltado" if etiqueta and est == "resaltado" else "normal"
        trozos = texto.split(" ")
        for k, t in enumerate(trozos):
            sep = " " if k < len(trozos) - 1 else ""
            if t or sep:
                res.append((t + sep, estilo, i))
    return res


def _maquetar(estado: list[str]) -> list[list[tuple[float, str, str, int]]]:
    """Líneas de (x, palabra, estilo, trozo) ajustadas al ancho de la tarjeta."""
    ancho_max = ANCHO - 2 * MARGEN - 40
    lineas, actual, x = [], [], 0.0
    for palabra, estilo, i in _palabras(estado):
        w = F_TEXTO.getlength(palabra.rstrip()) + (14 if estilo == "etiqueta" else 0)
        if actual and x + w > ancho_max:
            lineas.append(actual)
            actual, x = [], 0.0
        actual.append((x, palabra, estilo, i))
        x += w + (F_TEXTO.getlength(" ") if palabra.endswith(" ") else 0) + (2 if estilo == "etiqueta" else 0)
    lineas.append(actual)
    return lineas


def _fotograma(estado: list[str], alto: int) -> Image.Image:
    img = Image.new("RGB", (ANCHO, alto), FONDO)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((MARGEN - 20, 20, ANCHO - MARGEN + 20, alto - 20), radius=10, fill=TARJETA, outline=BORDE)
    d.text((MARGEN + 10, 46), "¿Cómo funciona?", font=F_TITULO, fill=TITULO_C)
    d.line((MARGEN + 10, 104, ANCHO - MARGEN - 10, 104), fill=BORDE, width=1)
    y = 124
    for linea in _maquetar(estado):
        # Fondos primero (una caja por tramo contiguo del mismo dato), luego el texto.
        k = 0
        while k < len(linea):
            x0, palabra, estilo, i = linea[k]
            if estilo == "normal":
                k += 1
                continue
            j = k
            while j + 1 < len(linea) and linea[j + 1][3] == i and linea[j + 1][2] == estilo:
                j += 1
            xf = linea[j][0] + F_TEXTO.getlength(linea[j][1].rstrip()) + (14 if estilo == "etiqueta" else 0)
            color = RESALTE if estilo == "resaltado" else ETIQUETA_F
            d.rounded_rectangle((MARGEN + 10 + x0 - 3, y - 3, MARGEN + 10 + xf + 3, y + TAM_TEXTO + 8),
                                radius=5, fill=color)
            k = j + 1
        for x0, palabra, estilo, _ in linea:
            dx = 7 if estilo == "etiqueta" else 0
            d.text((MARGEN + 10 + x0 + dx, y), palabra, font=F_TEXTO,
                   fill=ETIQUETA_T if estilo == "etiqueta" else TEXTO_C)
        y += INTERLINEA
    return img


def generar(salida: Path = SALIDA) -> Path:
    datos = [i for i, (_, e) in enumerate(TEXTO) if e]
    estado = ["original"] * len(TEXTO)
    secuencia: list[tuple[list[str], int]] = [(estado[:], 1800)]
    for i in datos:
        estado[i] = "resaltado"
        secuencia.append((estado[:], 450))
        estado[i] = "etiqueta"
        secuencia.append((estado[:], 550))
    secuencia.append((estado[:], 3500))
    alto = max(124 + len(_maquetar(e)) * INTERLINEA for e, _ in secuencia) + 40
    fotogramas = [_fotograma(e, alto) for e, _ in secuencia]
    salida.parent.mkdir(parents=True, exist_ok=True)
    fotogramas[0].save(salida, save_all=True, append_images=fotogramas[1:],
                       duration=[t for _, t in secuencia], loop=0, optimize=True)
    return salida


if __name__ == "__main__":
    print(generar(Path(sys.argv[1]) if len(sys.argv) > 1 else SALIDA))
