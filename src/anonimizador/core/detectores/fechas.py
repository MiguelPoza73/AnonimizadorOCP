"""Fechas en número y en letra. Se ignoran las fechas de normas citadas
("Ley 18/2007, de 28 de diciembre"), que no son datos del otorgamiento."""
from __future__ import annotations

import re

from ..documento import TextoDocumento
from ..entidades import Hallazgo

_NOMBRES_MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "setiembre", "octubre", "noviembre", "diciembre"]
# Admite el mes partido a final de línea: "SEP-\nTIEMBRE", "ju-\nlio".
_MESES = "(?:" + "|".join(r"(?:-\s*)?".join(m) for m in _NOMBRES_MES) + ")"
_UNIDADES = ["uno", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve"]
_DIAS = (["primero", "diez", "once", "doce", "trece", "catorce", "quince", "dieciseis", "diecisiete",
          "dieciocho", "diecinueve", "veinte", "veintiuno", "veintiun", "veintidos", "veintitres",
          "veinticuatro", "veinticinco", "veintiseis", "veintisiete", "veintiocho", "veintinueve",
          "treinta y uno", "treinta y un", "treinta"] + _UNIDADES)
_DIA = r"(?:\d{1,2}|" + "|".join(sorted((d.replace(" ", r"\s+") for d in _DIAS), key=len, reverse=True)) + ")"
_CIFRA = (r"(?:uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|"
          r"dieci\w+|veinti\w+|veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|"
          r"cien|ciento|doscientos|trescientos|cuatrocientos|quinientos|seiscientos|setecientos|"
          r"ochocientos|novecientos)")
_ANIO = rf"(?:\d{{4}}|(?:mil\s+novecientos|dos\s+mil)(?:\s+(?:y\s+)?{_CIFRA}){{0,3}})"

_RE_FECHA_LARGA = re.compile(
    rf"\b(?P<v>{_DIA}\s+de\s+{_MESES}(?:\s*(?:,\s*)?(?:de|del(?:\s+ano)?)\s+{_ANIO})?)(?!\w)")
_RE_MES_ANIO = re.compile(rf"\b(?P<v>{_MESES}\s+(?:de|del)\s+{_ANIO})(?!\w)")
_RE_FECHA_NUM = re.compile(r"(?<![\w/.\-])(?P<v>(?P<d>\d{1,2})(?P<s>[/.\-])(?P<m>\d{1,2})(?P=s)(?P<a>\d{4}|\d{2}))(?![\w/])")

_NORMAS = re.compile(r"\b(ley|leyes|decreto|r\.?\s?d|rdl|orden|b\.?\s?o\.?\s?e|d\.?\s?o\.?\s?g\.?\s?c|"
                     r"reglamento|directiva|resolucion|circular|instruccion|consejo|parlamento|"
                     r"sentencia|real decreto|codigo civil|texto refundido|boletin|sts|stc|stsj|sap|ats|auto|"
                     r"tribunal|dgrn|dgsjfp)\b")


def _es_norma(doc: TextoDocumento, pos: int) -> bool:
    ini = max(0, pos - 90)
    # Solo cuenta lo que está en la misma frase ("R.D.L. 2/2004" no corta la frase).
    for m in re.finditer(r"(?<![A-ZÁÉÍÓÚ])\.\s+(?=[A-ZÁÉÍÓÚ])|;|\n\n", doc.texto[ini:pos]):
        ini = max(0, pos - 90) + m.end()
    return bool(_NORMAS.search(doc.plegado[ini:pos]))


# "nacido el 3 de mayo de 1970", "nacida en Lugo el…", "fecha de nacimiento: 03/05/1970".
_NACIMIENTO = re.compile(r"(?:\bnacid[oa]s?\b[^.;\n]{0,40}?\b(?:el|en|a)(?:\s+dia)?|"
                         r"\bnacimiento\b(?:\s+(?:el|en|a)(?:\s+dia)?)?|\bf\.?\s?nac\.?)"
                         r"[\s:,.\-]*$")


def _es_nacimiento(doc: TextoDocumento, pos: int) -> bool:
    """Las fechas de nacimiento no se anonimizan (no identifican por sí solas)."""
    return bool(_NACIMIENTO.search(doc.plegado[max(0, pos - 70):pos]))


def detectar_fechas(doc: TextoDocumento, nacimiento: bool = False) -> list[Hallazgo]:
    """`nacimiento`: tapar también las fechas de nacimiento (en los informes sí identifican)."""
    res: list[Hallazgo] = []
    t = doc.plegado
    ocupado: list[tuple[int, int]] = []
    for patron in (_RE_FECHA_LARGA, _RE_MES_ANIO):
        for m in patron.finditer(t):
            a, b = m.start("v"), m.end("v")
            if any(a < y and x < b for x, y in ocupado):
                continue
            ocupado.append((a, b))  # también si se descarta: que no la recoja otro patrón
            if _es_norma(doc, a) or (not nacimiento and _es_nacimiento(doc, a)):
                continue
            res.append(Hallazgo("fechas", a, b, "[FECHA]", " ".join(m.group("v").split())))
    for m in _RE_FECHA_NUM.finditer(t):
        d, mes = int(m.group("d")), int(m.group("m"))
        if not (1 <= d <= 31 and 1 <= mes <= 12) or _es_norma(doc, m.start()) \
                or (not nacimiento and _es_nacimiento(doc, m.start())):
            continue
        res.append(Hallazgo("fechas", m.start("v"), m.end("v"), "[FECHA]", m.group("v")))
    return res
