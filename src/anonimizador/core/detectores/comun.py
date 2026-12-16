"""Utilidades compartidas por los detectores."""
from __future__ import annotations

import re

from ..documento import TextoDocumento

MAY = "A-ZÁÉÍÓÚÑÜÇÀÈÒÏ"
MIN = "a-záéíóúñüçàèòïl·"
_PALABRA = (rf"(?!(?:Don|DON|Doña|DOÑA|Dña|DÑA|Sr|Sra|Señor|Señora|SEÑOR|SEÑORA)\b)"
            rf"(?:[{MAY}][{MIN}'’]+-[ \t]*\n[ \t]*[{MIN}]+|"  # partida a final de línea: "Bau-\ntista"
            rf"[{MAY}][{MIN}'’]+(?:-[{MAY}]?[{MIN}'’]+)*-?|[{MAY}][{MAY}'’\-]+|"
            rf"[{MAY}]\.(?=\s+[{MAY}][{MIN}{MAY}]))")  # inicial: "Roberto J. Cutillas"
_CONECTOR = r"(?:de\s+la|de\s+las|de\s+los|del|de|y|i|DE\s+LA|DE\s+LOS|DE\s+LAS|DEL|DE|Y|I)"
NOMBRE = rf"{_PALABRA}(?:\s+(?:{_CONECTOR}\s+)?{_PALABRA}){{0,7}}"

TRATAMIENTO = (r"(?<![\w.\-])(?:Don|DON|don|Doña|DOÑA|doña|Dña\.?|DÑA\.?|dña\.?|D\.ª|Dª|D\.(?!\s*N)|Sr\.|Sra\.|"
               r"[Ss]eñor|[Ss]eñora|SEÑOR|SEÑORA)")

# Palabras con mayúscula que nunca forman parte de un nombre propio en una escritura.
PALABRAS_NO_NOMBRE = {
    "notario", "notaria", "que", "registro", "propiedad", "colegio", "ilustre", "con",
    "mayor", "vecino", "vecina", "casado", "casada", "soltero", "soltera", "viudo",
    "viuda", "divorciado", "divorciada", "provisto", "provista", "titular", "el", "la",
    "los", "las", "en", "su", "comparecen", "comparece", "intervienen", "interviene",
    "exponen", "expone", "parte", "vendedora", "compradora", "adquirente", "transmitente",
    "dni", "nif", "nie", "d", "anexo", "finca", "urbana", "rustica", "escritura", "a",
    "y", "i", "de", "del", "esta", "este", "dicho", "dicha",
    # Cargos que siguen a "Sr." sin ser un nombre ("el Sr. Registrador").
    "registrador", "registradora", "juez", "jueza", "magistrado", "magistrada", "letrado",
    "letrada", "secretario", "secretaria", "alcalde", "alcaldesa", "presidente", "presidenta",
    "director", "directora", "fiscal", "abogado", "abogada", "procurador", "procuradora",
    # Verbos de la estipulación ("Don X VENDE Y TRANSMITE") y rótulos de fichas leídas por OCR.
    "vende", "transmite", "compra", "adquiere", "cede", "dona", "otorga", "acepta", "declara", "manifiesta",
    "datos", "generales", "adicionales", "presentacion", "presentación", "asiento",
}

_ABREVIATURAS = {"avda", "av", "avd", "pza", "pl", "ctra", "c", "cl", "pº", "p", "sr", "sra",
                 "dña", "d", "núm", "num", "nº", "n", "urb", "bl", "blq", "esc", "pta",
                 "izq", "dcha", "pol", "ind", "s", "sta", "sto", "st", "pje", "ptge", "bda",
                 "edif", "ed", "apto", "aptdo", "km", "ronda", "rbla", "pg", "pso", "co"}


def limpiar_nombre(texto: str, ini: int, fin: int) -> tuple[int, int]:
    """Recorta palabras finales que no son parte del nombre (Notario, Que…)."""
    while ini < fin:
        palabras = list(re.finditer(r"\S+", texto[ini:fin]))
        if not palabras:
            return ini, ini
        ult = palabras[-1]
        limpia = ult.group().strip(".,;:").lower()
        if limpia in PALABRAS_NO_NOMBRE or len(limpia) == 0:
            if len(palabras) == 1:
                return ini, ini
            fin = ini + palabras[-2].end()
            continue
        break
    return ini, fin


# Línea de encabezado en mayúsculas ("COEFICIENTE:", "TÍTULO.-") = fin de dato.
CORTE_ENCABEZADO = r"\n(?=[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ]{3,}[:.\-])"


def fin_de_frase(texto: str, desde: int, maximo: int = 180,
                 cortes: str = r";|\n\n") -> int:
    """Devuelve dónde acaba una dirección/frase: en ';', en un punto final real
    (no de abreviatura ni de número) o tras `maximo` caracteres."""
    limite = min(len(texto), desde + maximo)
    m_corte = re.compile(f"{cortes}|{CORTE_ENCABEZADO}")
    i = desde
    while i < limite:
        c = texto[i]
        if m_corte.match(texto, i):
            return i
        if c == ".":
            anterior = re.search(r"([\wº]+)$", texto[desde:i])
            palabra = anterior.group(1).lower() if anterior else ""
            siguiente = texto[i + 1:i + 3]
            es_abrev = palabra in _ABREVIATURAS or len(palabra) == 1
            sigue_num = bool(re.match(r"\s?\d", siguiente))
            if not es_abrev and not sigue_num and (siguiente[:1].isspace() or not siguiente):
                return i
        i += 1
    return limite


def recortar(texto: str, ini: int, fin: int, chars: str = " \n\t,.;:-") -> tuple[int, int]:
    while ini < fin and texto[ini] in chars:
        ini += 1
    while fin > ini and texto[fin - 1] in chars:
        fin -= 1
    return ini, fin


def contexto_previo(doc: TextoDocumento, pos: int, ancho: int = 60) -> str:
    return doc.plegado[max(0, pos - ancho):pos]


_GENERICAS = re.compile(r"\b(?:la|el|en|de|del|calle|c/|carrer|avenida|avda|plaza|paseo|n[uú]mero|n\.?º|s/n)\b|\*",
                        re.I)


def tiene_contenido(fragmento: str) -> bool:
    """Descarta huecos de plantilla ("la calle *") sin datos reales."""
    resto = _GENERICAS.sub(" ", fragmento)
    return sum(c.isalnum() for c in resto) >= 2
