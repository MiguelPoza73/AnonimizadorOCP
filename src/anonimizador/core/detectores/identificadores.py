"""DNI/NIE/NIF/CIF, IBAN y CCC, referencias catastrales, matrículas, teléfonos y emails."""
from __future__ import annotations

import re

from ..documento import TextoDocumento
from ..entidades import Hallazgo
from .comun import contexto_previo

_LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"


def compactar(v: str) -> str:
    return re.sub(r"[\s.\-]", "", v).upper()


def dni_valido(v: str) -> bool:
    v = compactar(v)
    if re.fullmatch(r"\d{8}[A-Z]", v):
        return _LETRAS_DNI[int(v[:8]) % 23] == v[8]
    if re.fullmatch(r"[XYZ]\d{7}[A-Z]", v):
        num = "XYZ".index(v[0]) * 10_000_000 + int(v[1:8])
        return _LETRAS_DNI[num % 23] == v[8]
    return False


def tipo_documento(v: str) -> str:
    """"NIE" si empieza por X/Y/Z; si no, "DNI"."""
    return "NIE" if compactar(v)[:1] in ("X", "Y", "Z") else "DNI"


def cif_valido(v: str) -> bool:
    v = compactar(v)
    if not re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", v):
        return False
    digitos = v[1:8]
    pares = sum(int(d) for d in digitos[1::2])
    impares = sum(sum(divmod(int(d) * 2, 10)) for d in digitos[0::2])
    control = (10 - (pares + impares) % 10) % 10
    return v[8] in (str(control), "JABCDEFGHI"[control])


def iban_valido(v: str) -> bool:
    v = compactar(v)
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", v):
        return False
    if v.startswith("ES") and len(v) != 24:
        return False
    reord = v[4:] + v[:4]
    numero = "".join(str(int(c, 36)) for c in reord)
    return int(numero) % 97 == 1


def ccc_valido(v: str) -> bool:
    v = re.sub(r"\D", "", v)
    if len(v) != 20:
        return False
    pesos = [1, 2, 4, 8, 5, 10, 9, 7, 3, 6]

    def dc(cifras: str) -> int:
        r = 11 - sum(int(c) * p for c, p in zip(cifras.zfill(10), pesos)) % 11
        return {11: 0, 10: 1}.get(r, r)

    return dc("00" + v[:8]) == int(v[8]) and dc(v[10:]) == int(v[9])


_CTX_DOC = re.compile(r"(d\.?\s?n\.?\s?i|n\.?\s?i\.?\s?f|n\.?\s?i\.?\s?e|c\.?\s?i\.?\s?f|pasaporte|"
                      r"documento nacional|identidad|tarjeta de residencia|identificacion fiscal)"
                      r"[^\n]{0,30}$")
_RE_DNI = re.compile(r"(?<![\w.])(?P<v>[XYZ]?\d{1,2}\.?\d{3}\.?\d{3}\s?-?\s?[A-Z])(?![\w])")
_RE_CIF = re.compile(r"(?<![\w.])(?P<v>[ABCDEFGHJNPQRSUVW]-?\d{2}\.?\d{3}\.?\d{2}-?[0-9A-J])(?![\w])")
_RE_PASAPORTE = re.compile(r"(?<![\w.])(?P<v>[A-Z]{2,3}\d{6,7}[A-Z]?)(?![\w])")
_RE_RESIDENCIA = re.compile(
    r"(?i:permisos?\s+de\s+residencia|tarjeta\s+de\s+residen\w*|tarjeta\s+de\s+identidad\s+de\s+extranjero|"
    r"T\.?\s?I\.?\s?E\.?)[^.;\d]{0,50}?(?:(?i:n[úu]\s*-?\s*mero|n\.?\s?º)\s*:?\s*)?(?P<v>[A-Z]{0,2}\d{6,10}[A-Z]?)(?![\w])"
    r"(?:\s+y\s+(?P<v2>[A-Z]{0,2}\d{6,10}[A-Z]?)(?![\w]))?")  # "números E275… y E275…"
_RE_PASAPORTE_NUM = re.compile(
    r"(?i:pasaporte)[^.;\d]{0,50}?(?:(?i:n[úu]mero|n\.?\s?º)\s*:?\s*)?(?P<v>[A-Z]{0,3}\d{6,12}[A-Z]?)(?![\w])")


def detectar_documentos(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for m in _RE_DNI.finditer(doc.texto):
        v = m.group("v")
        if dni_valido(v) or _CTX_DOC.search(contexto_previo(doc, m.start(), 50)):
            res.append(Hallazgo("documentos", m.start("v"), m.end("v"), f"[{tipo_documento(v)} {{n}}]",
                                compactar(v)))
    for m in _RE_CIF.finditer(doc.texto):
        v = m.group("v")
        if cif_valido(v) or _CTX_DOC.search(contexto_previo(doc, m.start(), 50)):
            res.append(Hallazgo("documentos", m.start("v"), m.end("v"), "[NIF {n}]", compactar(v)))
    for m in _RE_PASAPORTE.finditer(doc.texto):
        if re.search(r"pasaporte[^\n]{0,30}$", contexto_previo(doc, m.start(), 40)):
            res.append(Hallazgo("documentos", m.start("v"), m.end("v"), "[PASAPORTE {n}]", compactar(m.group("v"))))
    for m in _RE_RESIDENCIA.finditer(doc.texto):
        for g in ("v", "v2"):
            if m.group(g):
                res.append(Hallazgo("documentos", m.start(g), m.end(g), "[PERMISO RESIDENCIA {n}]",
                                    compactar(m.group(g))))
    # Pasaportes solo numéricos: "pasaporte vigente israelí, número 24296640".
    for m in _RE_PASAPORTE_NUM.finditer(doc.texto):
        res.append(Hallazgo("documentos", m.start("v"), m.end("v"), "[PASAPORTE {n}]", compactar(m.group("v"))))
    return res


_RE_IBAN = re.compile(r"(?<![\w])(?P<v>[A-Z]{2}\d{2}(?:[\s\-]?[A-Z0-9]{4}){3,7}(?:[\s\-]?[A-Z0-9]{1,3})?)(?![\w])")
# 20 dígitos agrupados como cuenta: 4-4-2-10, de 4 en 4, o seguidos.
_RE_CCC = re.compile(
    r"(?<![\w])(?P<v>\d{4}(?P<s>[ \t\-]?)\d{4}(?P=s)(?:\d{2}(?P=s)\d{10}|\d{4}(?P=s)\d{4}(?P=s)\d{4}))(?![\w])")
_CTX_CUENTA = re.compile(r"(cuenta|iban|c\.?\s?c\.?\s?c|c/c|banc|caja|entidad|domicilia|transferencia|ingres)"
                         r"[^\n]{0,60}$")


def detectar_bancarios(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for m in _RE_IBAN.finditer(doc.texto):
        v = m.group("v")
        # Puede haber capturado un grupo de más (p. ej. un número tras el IBAN).
        while v and not iban_valido(v) and re.search(r"[\s\-]?[A-Z0-9]{1,4}$", v) and len(compactar(v)) > 15:
            v = re.sub(r"[\s\-]?[A-Z0-9]{1,4}$", "", v)
        ctx = re.search(r"iban[^\n]{0,20}$", contexto_previo(doc, m.start(), 30))
        if iban_valido(v) or (ctx and len(compactar(m.group("v"))) >= 15):
            v = v if iban_valido(v) else m.group("v")
            res.append(Hallazgo("bancarios", m.start("v"), m.start("v") + len(v), "[IBAN {n}]", compactar(v)))
    for m in _RE_CCC.finditer(doc.texto):
        v = m.group("v")
        # Agrupados con separadores tienen forma inequívoca de cuenta aunque el
        # dígito de control no cuadre (erratas, cuentas ficticias en borradores).
        agrupado = bool(m.group("s"))
        if agrupado or ccc_valido(v) or _CTX_CUENTA.search(contexto_previo(doc, m.start(), 80)):
            res.append(Hallazgo("bancarios", m.start("v"), m.end("v"), "[CUENTA {n}]", compactar(v)))
    return res


_RE_CATASTRO = re.compile(
    r"(?<![\w])(?P<v>[0-9A-Z]{7}[\s\-]?[0-9A-Z]{7}[\s\-]?\d{4}[\s\-]?[A-Z]{2})(?![\w])")


def detectar_catastro(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for m in _RE_CATASTRO.finditer(doc.texto):
        v = compactar(m.group("v"))
        digitos = sum(c.isdigit() for c in v)
        letras = sum(c.isalpha() for c in v)
        if digitos >= 10 and letras >= 3:
            res.append(Hallazgo("catastro", m.start("v"), m.end("v"), "[REF. CATASTRAL {n}]", v))
    return res


_RE_EMAIL = re.compile(r"(?<![\w.])[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_RE_TEL = re.compile(r"(?<![\w.,])(?:\+34[\s.\-]?|0034[\s.\-]?)?[6789](?:[ .\-]?\d){8}(?![\w])")


def detectar_contacto(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for m in _RE_EMAIL.finditer(doc.texto):
        res.append(Hallazgo("contacto", m.start(), m.end(), "[EMAIL {n}]", m.group().lower()))
    for m in _RE_TEL.finditer(doc.texto):
        num = re.sub(r"\D", "", m.group())
        num = num[2:] if num.startswith("34") and len(num) == 11 else num
        num = num[4:] if num.startswith("0034") else num
        detras = doc.texto[m.end():m.end() + 8].lower()
        if len(num) != 9 or re.match(r"\s*(?:,\d|€|eur|euros|ptas)", detras):
            continue
        res.append(Hallazgo("contacto", m.start(), m.end(), "[TELÉFONO {n}]", num))
    return res


# Matrícula actual (1234 BCD, sin vocales) y antigua provincial (M-1234-AB), esta solo con contexto.
_RE_MATRICULA = re.compile(r"(?<![\w\-])(?P<v>\d{4}[\s\-]?[BCDFGHJKLMNPRSTVWXYZ]{3})(?![\w])")
_RE_MATRICULA_ANT = re.compile(r"(?<![\w\-])(?P<v>[A-Z]{1,2}[\s\-]?\d{4}[\s\-]?[A-Z]{1,2})(?![\w])")
_CTX_MATRICULA = re.compile(r"(matricul|vehiculo|automovil|turismo|motocicleta|placa)[^\n]{0,40}$")


def detectar_matriculas(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for patron, exige_ctx in ((_RE_MATRICULA, False), (_RE_MATRICULA_ANT, True)):
        for m in patron.finditer(doc.texto):
            if exige_ctx and not _CTX_MATRICULA.search(contexto_previo(doc, m.start(), 60)):
                continue
            res.append(Hallazgo("matriculas", m.start("v"), m.end("v"), "[MATRÍCULA {n}]",
                                compactar(m.group("v"))))
    return res
