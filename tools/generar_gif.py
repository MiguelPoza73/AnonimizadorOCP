"""Genera las animaciones del README con un texto notarial inventado:

- docs/assets/como_funciona.gif: cada dato se resalta y se sustituye por su etiqueta.
- docs/assets/como_lo_detecta.gif: los pasos con que se detecta cada dato.

    python tools/generar_gif.py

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
    ("Ante mí, ", None), ("Alberto Ruiz Soler", "[NOTARIO 1]"), (", Notario de Valencia, comparece Doña ", None),
    ("Lucía Martín Ortega", "[PERSONA 1]"), (", con DNI ", None), ("12345678Z", "[DNI PERSONA 1]"),
    (" y domicilio en ", None), ("calle Mayor, número 5, de Sagunto", "[DOMICILIO PERSONA 1]"),
    (". El ", None), ("3 de marzo de 2025", "[FECHA 1]"), (" vende la finca con referencia catastral ", None),
    ("9872023VH5797S0001WX", "[REF. CATASTRAL 1]"), (" a Don ", None), ("Eduardo García Pons", "[PERSONA 2]"),
    (", que paga 150.000 euros por transferencia a la cuenta ", None),
    ("ES91 2100 0418 4502 0005 1332", "[IBAN 1]"), (".", None),
]

ANCHO, MARGEN, TAM_TEXTO, TAM_TITULO, INTERLINEA = 900, 44, 21, 32, 34
FONDO, TARJETA, BORDE, TEXTO_C, TITULO_C = "#F6F7F9", "#FFFFFF", "#DDE1E6", "#1F2328", "#1F2328"
RESALTE, ETIQUETA_F, ETIQUETA_T = "#FDE7A8", "#E6E9EE", "#3B4250"
CURSOR = "#2F6DB5"

# Tiempos en milisegundos.
T_INICIO, T_PALABRA, T_RESALTE, T_ETIQUETA, T_FINAL = 2000, 140, 1100, 1300, 5000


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
        # La puntuación nunca empieza línea: va pegada a la palabra anterior.
        if actual and x + w > ancho_max and palabra[:1] not in ".,;:":
            lineas.append(actual)
            actual, x = [], 0.0
        actual.append((x, palabra, estilo, i))
        x += w + (F_TEXTO.getlength(" ") if palabra.endswith(" ") else 0) + (2 if estilo == "etiqueta" else 0)
    lineas.append(actual)
    return lineas


def _fotograma(estado: list[str], alto: int, cursor: tuple[int, int] | None = None) -> Image.Image:
    """`cursor`: (trozo, nº de palabra dentro del trozo) tras la que se dibuja la barra del cursor;
    (trozo, -1) la pone delante del trozo."""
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
            dcha = 3 if estilo == "etiqueta" else 1  # sin tapar la coma que sigue al dato
            d.rounded_rectangle((MARGEN + 10 + x0 - 3, y - 3, MARGEN + 10 + xf + dcha, y + TAM_TEXTO + 8),
                                radius=5, fill=color)
            k = j + 1
        visto: dict[int, int] = {}
        for x0, palabra, estilo, i in linea:
            dx = 7 if estilo == "etiqueta" else 0
            d.text((MARGEN + 10 + x0 + dx, y), palabra, font=F_TEXTO,
                   fill=ETIQUETA_T if estilo == "etiqueta" else TEXTO_C)
            n = visto[i] = visto.get(i, -1) + 1  # nº de palabra dentro de su trozo
            if cursor is None or cursor[0] != i or cursor[1] not in (n, -1) or (cursor[1] == -1 and n):
                continue
            ancho = F_TEXTO.getlength(palabra.rstrip()) + (14 if estilo == "etiqueta" else 0)
            xc = MARGEN + 10 + x0 + (ancho + 3 if cursor[1] == n else -3)
            d.rectangle((xc, y - 2, xc + 2, y + TAM_TEXTO + 6), fill=CURSOR)
        y += INTERLINEA
    return img


def generar(salida: Path = SALIDA) -> Path:
    estado = ["original"] * len(TEXTO)
    secuencia: list[tuple[list[str], tuple[int, int] | None, int]] = [(estado[:], (0, -1), T_INICIO)]
    for i, (texto, etiqueta) in enumerate(TEXTO):
        if etiqueta:
            # El cursor llega al dato: se resalta entero, se sustituye y el cursor salta detrás.
            estado[i] = "resaltado"
            secuencia.append((estado[:], (i, -1), T_RESALTE))
            estado[i] = "etiqueta"
            secuencia.append((estado[:], (i, 0), T_ETIQUETA))
            continue
        for k, palabra in enumerate(texto.split(" ")):
            if palabra:
                secuencia.append((estado[:], (i, k), T_PALABRA))
    secuencia.append((estado[:], None, T_FINAL))
    alto = max(124 + len(_maquetar(e)) * INTERLINEA for e, _, _ in secuencia) + 40
    fotogramas = [_fotograma(e, alto, c) for e, c, _ in secuencia]
    salida.parent.mkdir(parents=True, exist_ok=True)
    fotogramas[0].save(salida, save_all=True, append_images=fotogramas[1:],
                       duration=[t for _, _, t in secuencia], loop=0, optimize=True)
    return salida



# =====================================================================================
# Segunda animación: docs/assets/como_lo_detecta.gif («¿Cómo lo detecta?»)
# =====================================================================================

SALIDA_DETECCION = RAIZ / "docs" / "assets" / "como_lo_detecta.gif"

# Pasos: (título, descripción, color). Tonos azules coherentes con la aplicación.
PASOS = [
    ("Patrones", "reconoce formatos:\nDNI, IBAN, fechas…", "#6FA8DC"),
    ("Fórmulas notariales", "«comparece Don»,\n«vecino de»…", "#2F6DB5"),
    ("Validación", "letra del DNI,\ncontrol del IBAN", "#1B8FA6"),
    ("Contexto", "las palabras de alrededor\nconfirman el dato", "#5A5FC8"),
    ("Sustitución", "cada dato se cambia\npor su etiqueta", "#1F2A44"),
]
GRIS_PASO, GRIS_TEXTO, LINEA = "#C9CED6", "#8A929E", "#D5D9DF"

# Entrada: (texto, tipo). Tipos: dato detectado por patrón, por fórmula o palabra de contexto.
ENTRADA = [
    ("Comparece ", ""), ("Don", "ctx"), (" ", ""), ("Eduardo García Pons", "formula"), (", con ", ""),
    ("DNI", "ctx"), (" ", ""), ("12345678Z", "patron"), (", ", ""), ("vecino de", "ctx"), (" ", ""),
    ("Sagunto", "formula"), (".", ""),
]
ETIQUETAS = {"Eduardo García Pons": "[PERSONA 1]", "12345678Z": "[DNI PERSONA 1]", "Sagunto": "[MUNICIPIO 1]"}
FLECHAS = [("Don", "Eduardo García Pons"), ("DNI", "12345678Z"), ("vecino de", "Sagunto")]

W2, H2, X_TEXTO, Y_ENTRADA, Y_SALIDA = 960, 500, 160, 330, 410
F_T2, F_PASO, F_DESC = _fuente(38, True), _fuente(17, True), _fuente(13)
F_ROT, F_ETQ, F_NOTA = _fuente(14), _fuente(14, True), _fuente(12)
# Tamaño de la entrada: el mayor que cabe en una línea.
F_ENT = next(f for f in (_fuente(t) for t in range(23, 14, -1))
             if X_TEXTO + f.getlength("".join(t for t, _ in ENTRADA)) <= W2 - 50)


def _color_entrada(tipo: str, texto: str, paso: int) -> str:
    """Color de un trozo de la entrada cuando están activos los pasos 1..paso."""
    if tipo == "patron":
        return PASOS[2][2] if paso >= 3 else PASOS[0][2] if paso >= 1 else TEXTO_C
    if tipo == "formula":
        return PASOS[1][2] if paso >= 2 else TEXTO_C
    if tipo == "ctx":
        return PASOS[3][2] if paso >= 4 else TEXTO_C
    return TEXTO_C


def _flecha(d: ImageDraw.ImageDraw, x0: float, x1: float, y: float, color: str) -> None:
    """Flecha curva bajo la línea de texto, de la palabra de contexto (x0) al dato (x1)."""
    prof = 22
    pts = []
    for k in range(31):
        t = k / 30
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + x1) / 2 + t ** 2 * x1
        yy = (1 - t) ** 2 * y + 2 * (1 - t) * t * (y + prof * 2) + t ** 2 * y
        pts.append((x, yy))
    d.line(pts, fill=color, width=2)
    xa, ya = pts[-1]
    xb, yb = pts[-4]
    import math
    ang = math.atan2(ya - yb, xa - xb)
    for da in (2.6, -2.6):
        d.line([(xa, ya), (xa + 9 * math.cos(ang + da), ya + 9 * math.sin(ang + da))], fill=color, width=2)


def _fotograma_deteccion(paso: int, letras: int | None, salida: int) -> Image.Image:
    """`paso`: último paso activo (0 = ninguno). `letras`: caracteres de la entrada ya escritos
    (None = todos). `salida`: cuántos trozos de la salida se ven (0 = ninguno)."""
    img = Image.new("RGB", (W2, H2), TARJETA)
    d = ImageDraw.Draw(img)
    d.text((60, 34), "¿Cómo lo detecta?", font=F_T2, fill=TITULO_C)

    # Cabecera de pasos.
    ancho_col = (W2 - 80) / len(PASOS)
    for i, (titulo, desc, color) in enumerate(PASOS):
        cx = 40 + ancho_col * (i + 0.5)
        activo = paso >= i + 1
        d.ellipse((cx - 15, 112, cx + 15, 142), fill=color if activo else GRIS_PASO)
        d.text((cx, 156), titulo, font=F_PASO, fill=TEXTO_C if activo else GRIS_TEXTO, anchor="ma")
        for k, linea in enumerate(desc.split("\n")):
            d.text((cx, 182 + k * 17), linea, font=F_DESC, fill=GRIS_TEXTO, anchor="ma")
    d.line((40, 262, W2 - 40, 262), fill=LINEA, width=1)
    d.line((40, H2 - 46, W2 - 40, H2 - 46), fill=LINEA, width=1)
    d.text((W2 - 40, H2 - 34), "Todo el proceso es local: ningún dato sale del equipo.", font=F_NOTA,
           fill=GRIS_TEXTO, anchor="ra")

    # Entrada.
    d.text((X_TEXTO - 16, Y_ENTRADA + 6), "ENTRADA:", font=F_ROT, fill=GRIS_TEXTO, anchor="ra")
    restantes = sum(len(t) for t, _ in ENTRADA) if letras is None else letras
    x = X_TEXTO
    posiciones: dict[str, tuple[float, float]] = {}
    for texto, tipo in ENTRADA:
        visible = texto[:max(0, restantes)]
        restantes -= len(texto)
        if visible:
            d.text((x, Y_ENTRADA), visible, font=F_ENT, fill=_color_entrada(tipo, texto, paso))
        ancho = F_ENT.getlength(texto)
        posiciones[texto] = (x, x + ancho)
        x += ancho
    if paso >= 3:  # validación superada: marca encima del DNI
        a, b = posiciones["12345678Z"]
        cx, cy = (a + b) / 2 - 7, Y_ENTRADA - 20
        d.line([(cx, cy + 7), (cx + 5, cy + 12), (cx + 15, cy)], fill=PASOS[2][2], width=3)
    if paso >= 4:  # el contexto confirma cada dato
        for ctx, dato in FLECHAS:
            a, b = posiciones[ctx], posiciones[dato]
            _flecha(d, (a[0] + a[1]) / 2, (b[0] + b[1]) / 2, Y_ENTRADA + 34, PASOS[3][2])

    # Salida.
    if salida:
        d.text((X_TEXTO - 16, Y_SALIDA + 6), "SALIDA:", font=F_ROT, fill=GRIS_TEXTO, anchor="ra")
        x = X_TEXTO
        for n, (texto, _) in enumerate(ENTRADA):
            if n >= salida:
                break
            etq = ETIQUETAS.get(texto)
            if etq:
                w = F_ETQ.getlength(etq) + 18
                d.rounded_rectangle((x + 2, Y_SALIDA + 1, x + w, Y_SALIDA + 29), radius=6, fill=PASOS[4][2])
                d.text((x + 2 + (w - 2) / 2, Y_SALIDA + 15), etq, font=F_ETQ, fill="#FFFFFF", anchor="mm")
                x += w + 4
            else:
                d.text((x, Y_SALIDA), texto, font=F_ENT, fill=TEXTO_C)
                x += F_ENT.getlength(texto)
    return img


def generar_deteccion(salida: Path = SALIDA_DETECCION) -> Path:
    total = sum(len(t) for t, _ in ENTRADA)
    secuencia: list[tuple[int, int | None, int, int]] = [(0, 0, 0, 1500)]
    for n in range(3, total + 3, 3):  # la entrada se escribe
        secuencia.append((0, min(n, total), 0, 55))
    secuencia.append((0, None, 0, 1000))
    for paso, espera in ((1, 1900), (2, 1900), (3, 1900), (4, 2400)):
        secuencia.append((paso, None, 0, espera))
    for n in range(1, len(ENTRADA) + 1):  # la salida aparece trozo a trozo
        secuencia.append((5, None, n, 380 if ENTRADA[n - 1][0] in ETIQUETAS else 120))
    secuencia.append((5, None, len(ENTRADA), 5500))
    fotogramas = [_fotograma_deteccion(p, l, s) for p, l, s, _ in secuencia]
    salida.parent.mkdir(parents=True, exist_ok=True)
    fotogramas[0].save(salida, save_all=True, append_images=fotogramas[1:],
                       duration=[t for *_, t in secuencia], loop=0, optimize=True)
    return salida


if __name__ == "__main__":
    print(generar())
    print(generar_deteccion())
