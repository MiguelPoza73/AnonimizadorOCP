"""Datos registrales, protocolo, códigos de verificación y sociedades."""
from __future__ import annotations

import re

from ..documento import TextoDocumento
from ..entidades import Hallazgo
from .comun import recortar

_NUM = r"(?:n[uú]mero|n[uú]m\.|n\.?\s?º|n\.?\s?o\.)"

_CAP = r"[A-ZÁÉÍÓÚÑÀÈÒ][\w'’\-]*"
_RE_REGISTRO = re.compile(
    rf"\b(?i:registro\s+de\s+la\s+propiedad)\s+(?P<v>(?:(?i:{_NUM})\s*[\w.]+\s+)?(?:(?i:de)\s+|d')(?:(?:la|el|les|els)\s+)?{_CAP}"
    rf"(?:\s+(?:(?:de|del|la|el|i|y)\s+|l')?{_CAP})*|(?i:{_NUM})\s*[\w.]+)")

_RE_DATO_REGISTRAL = [
    ("[TOMO]", re.compile(r"\btomo\s*:?\s*(?P<v>\d[\d.]*)", re.I)),
    ("[LIBRO]", re.compile(r"\blibro\s*:?\s*(?P<v>\d[\d.]*)", re.I)),
    ("[FOLIO]", re.compile(r"\bfolios?\s*:?\s*(?P<v>\d[\d.]*(?:\s*(?:y|al|a)\s*\d[\d.]*)?)", re.I)),
    ("[FINCA Nº]", re.compile(rf"\bfinca\s+(?:registral\s+)?(?:{_NUM}\s*:?\s*)?(?P<v>\d[\d./\-]*)", re.I)),
    ("[INSCRIPCIÓN]", re.compile(r"\binscripci[óo]n\s*:?\s*(?P<v>\d+\s*[ªa]?|[a-záéíóú]+(?=\s*[,.]))(?!\s*de\b)", re.I)),
    ("[SECCIÓN]", re.compile(r"\bsecci[óo]n\s*:?\s*(?P<v>\d+\s*[ªa]?)", re.I)),
]
_ORDINALES_TEXTO = {"primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "septima", "séptima",
                    "octava", "novena", "decima", "décima"}

_RE_IDUFIR = re.compile(
    r"\b(?:IDUFIR|I\.D\.U\.F\.I\.R\.|C\.?\s?R\.?\s?U\.?|c[óo]digo\s+registral\s+[úu]nico)\s*:?\s*"
    rf"(?:{_NUM}\s*)?(?P<v>\d[\d\s]{{10,22}}\d)", re.I)
_RE_CSV = re.compile(
    r"\b(?:C\.?\s?S\.?\s?V\.?|C\.?\s?U\.?\s?V\.?|c[óo]digo\s+seguro\s+de\s+verificaci[óo]n|"
    r"c[óo]digo\s+(?:[úu]nico\s+)?de\s+verificaci[óo]n|c[óo]digo\s+electr[óo]nico)\s*:?\s*"
    r"(?:(?:es|n[uú]mero)\s+)?(?P<v>[A-Z0-9][A-Z0-9\-]{7,})", re.I)
_RE_REG_UNICO = re.compile(
    r"\b(?:n[uú]mero\s+de\s+)?registro\s+[úu]nico[^:\n]{0,40}?:?\s*(?P<v>[A-Z]{2}[A-Z0-9/\-]{10,})", re.I)
_RE_PROTOCOLO = re.compile(
    rf"\b(?:{_NUM}\s+de\s+protocolo|protocolo\s*(?:{_NUM})?)\s*:?\s*(?P<v>\d[\d.]*)", re.I)

_FORMA = (r"(?:S\.?\s?L\.?\s?U\.?|S\.?\s?L\.?|S\.?\s?A\.?\s?U\.?|S\.?\s?A\.?|S\.?\s?C\.?\s?P\.?|"
          r"S\.?\s?COOP\.?|SOCIEDAD\s+LIMITADA(?:\s+UNIPERSONAL)?|SOCIEDAD\s+AN[OÓ]NIMA)")
_RE_SOCIEDAD = re.compile(
    r"\b(?i:mercantil|sociedad|entidad|compañ[íi]a|empresa)\s+(?i:denominada\s+)?[\"«“']?"
    rf"(?P<v>[A-ZÁÉÍÓÚÑ0-9][A-ZÁÉÍÓÚÑ0-9&.,'’\- ]{{1,70}}?,?\s*{_FORMA})(?![\w])")


def detectar_registro(doc: TextoDocumento) -> list[Hallazgo]:
    t = doc.texto
    res: list[Hallazgo] = []

    for m in _RE_REGISTRO.finditer(t):
        a, b = recortar(t, m.start("v"), m.end("v"))
        res.append(Hallazgo("registro", a, b, "[REGISTRO {n}]", " ".join(t[a:b].lower().split())))

    for etiqueta, patron in _RE_DATO_REGISTRAL:
        for m in patron.finditer(t):
            v = m.group("v").strip()
            if v.isalpha() and v.lower() not in _ORDINALES_TEXTO:
                continue
            a, b = recortar(t, m.start("v"), m.end("v"), " \n,.")
            # Mismo número en distinto contexto no es el mismo dato: clave con posición.
            res.append(Hallazgo("registro", a, b, etiqueta, f"{etiqueta}:{t[a:b]}"))

    for patron, etiqueta in ((_RE_IDUFIR, "[IDUFIR]"), (_RE_CSV, "[CSV {n}]"),
                             (_RE_REG_UNICO, "[Nº REGISTRO ÚNICO]"), (_RE_PROTOCOLO, "[Nº PROTOCOLO]")):
        for m in patron.finditer(t):
            v = m.group("v")
            if patron is _RE_CSV and not re.search(r"\d", v):
                continue
            a, b = recortar(t, m.start("v"), m.end("v"))
            res.append(Hallazgo("registro", a, b, etiqueta, re.sub(r"\s", "", t[a:b]).upper()))

    # "NÚMERO: 1.234" / "NÚMERO MIL DOSCIENTOS" en la cabecera de la escritura.
    m = re.search(r"\b(?:N[ÚU]MERO|NUM\.|Nº)[ \t]*:?[ \t]*(?P<v>[^\n]{1,60})", t[:600])
    if m:
        a, b = recortar(t, m.start("v"), m.end("v"))
        if b > a and any(c.isalnum() for c in t[a:b]):
            res.append(Hallazgo("registro", a, b, "[Nº PROTOCOLO]", " ".join(t[a:b].lower().split())))
    return res


def detectar_sociedades(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for m in _RE_SOCIEDAD.finditer(doc.texto):
        a, b = recortar(doc.texto, m.start("v"), m.end("v"), " \n,;:")
        if b > a:
            res.append(Hallazgo("sociedades", a, b, "[SOCIEDAD {n}]", " ".join(doc.texto[a:b].lower().split())))
    return res
