"""Reglas específicas de las páginas leídas por OCR.

Las páginas escaneadas suelen ser anexos con forma de ficha (nota registral,
certificación catastral, consultas, certificados) o copias de documentos de
identidad, y el OCR comete errores: un rótulo puede leerse "Hotárió" en vez de
"Notario" y un nombre puede aparecer al revés ("FROLOV Vitaly"). Estas reglas
solo se aplican a las páginas leídas por OCR; el texto digital no cambia.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from ..documento import TextoDocumento, plegar
from ..entidades import Entidad, Hallazgo
from .identificadores import compactar, tipo_documento
from .listas import LUGARES
from .personas import _CORTES_DOMICILIO
from .registro import _FORMA, _RE_BANCO


# ----------------------------------------------------------------------- utilidades
def rangos_paginas_ocr(texto: TextoDocumento) -> dict[int, tuple[int, int]]:
    """Página (desde 1) → (inicio, fin) de su texto, solo para las páginas leídas por OCR."""
    ocr = set(texto.paginas_ocr)
    rangos: dict[int, list[int]] = {}
    for i, g in enumerate(texto.glifos):
        if g is not None and g.ocr and g.pagina + 1 in ocr:
            r = rangos.setdefault(g.pagina + 1, [i, i + 1])
            r[1] = i + 1
    return {p: (a, b) for p, (a, b) in rangos.items()}


def _lineas(texto: TextoDocumento, a: int, b: int) -> list[tuple[int, int]]:
    res, ini = [], a
    for m in re.finditer(r"\n", texto.texto[a:b]):
        fin = a + m.start()
        if fin > ini:
            res.append((ini, fin))
        ini = a + m.end()
    if b > ini:
        res.append((ini, b))
    return res


def _normalizar(t: str) -> str:
    return re.sub(r"[^a-z]", "", plegar(t))


def _parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def distancia(a: str, b: str) -> int:
    """Distancia de edición (Levenshtein)."""
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------- 1) copias de documentos de identidad
_MARCADORES_ID = [
    "permiso de residencia", "residence permit", "titre de sejour", "passport", "pasaporte", "passeport",
    "documento nacional de identidad", "tarjeta de identidad", "certificado de registro de ciudadano",
    "registro central de extranjeros", "date of birth", "fecha de nacimiento", "nationality",
    "place of birth", "lugar de nacimiento", "card expiry", "sexo/sex", "surname", "given names",
    "fecha de expedicion", "date of issue", "fecha de emision",
]
_MRZ = re.compile(r"[A-Za-z0-9]{2,}<{2,}|<{3,}")  # zona de lectura automática ("FROLOV<<VITALY<<<")


def es_copia_identidad(texto_pagina: str) -> bool:
    if len(_MRZ.findall(texto_pagina)) >= 2:
        return True
    p = re.sub(r"\s+", " ", plegar(texto_pagina))
    return sum(1 for m in _MARCADORES_ID if m in p) >= 3


def detectar_copias_identidad(texto: TextoDocumento) -> list[Hallazgo]:
    """Cada página escaneada que es copia de un documento de identidad se tapa entera:
    además del texto lleva foto, firma y la zona de lectura automática."""
    res = []
    for pag, (a, b) in rangos_paginas_ocr(texto).items():
        if es_copia_identidad(texto.texto[a:b]):
            res.append(Hallazgo("documentos", a, b, "[COPIA DE DOCUMENTO DE IDENTIDAD]",
                                f"copia-identidad:{pag}", valor=f"Copia de documento de identidad (página {pag})",
                                pagina_completa=pag - 1, propagar=False))
    return res


# ------------------------------------------------------------- 2) fichas «Rótulo: valor»
# rótulo normalizado → tipo. Se comparan sin espacios ni signos y con tolerancia a errores de OCR.
_ROTULOS: dict[str, str] = {}
for _tipo, _lista in {
    "documento": ["documento", "num documento", "numero de documento", "n documento", "dni", "nie", "nif",
                  "nif nie", "nie nif", "nif propietario", "nif titular", "pasaporte", "cif"],
    "persona": ["nombre y apellidos", "apellidos y nombre", "nombre", "apellidos", "apellidos nombre",
                "nombre razon social", "apellidos nombre razon social", "razon social", "titular",
                "propietario", "propietaria", "solicitante", "interesado", "otorgante", "comprador",
                "vendedor", "fdo", "firmado", "registrador", "presentada por", "presentado por",
                "expedida por", "formulada por", "solicitud formulada por", "beneficiario", "ordenante",
                "paguese por este cheque a", "por nuestra cta paguese por este cheque a", "a la orden de",
                "titular de la cuenta", "librador", "tomador"],
    "notario": ["notario", "notaria autorizante", "notario autorizante"],
    "direccion": ["localizacion", "direccion", "direccion del edificio", "domicilio", "emplazamiento",
                  "objeto tributario", "situacion", "direccion postal"],
    "telefono": ["telefono", "tel", "telf", "fax", "movil"],
    "email": ["correo electronico", "email", "e mail", "correo"],
    "fecha": ["fecha documento", "fecha de documento", "fecha de emision", "fecha emision",
              "fecha autorizacion", "fecha de autorizacion", "fecha de otorgamiento"],
    "registro": ["codigo de registro", "codigo registro", "codi de registre", "cru", "idufir", "csv",
                 "codigo seguro de verificacion", "finca", "protocolo", "numero de protocolo"],
    "catastro": ["referencia catastral", "ref catastral"],
    # Rótulos que acaban como uno de nombre ("… ordenante") pero cuyo valor no es un dato personal.
    "nada": ["referencia del ordenante", "referencia del beneficiario", "referencia", "total gastos ordenante",
             "total gastos beneficiario", "gastos ordenante", "gastos beneficiario", "importe", "concepto",
             "total adeudado", "total abonado", "estado", "finalidad"],
    "iban": ["iban", "iban del ordenante", "iban del beneficiario", "iban ordenante", "iban beneficiario",
             "numero de cuenta", "cuenta de cargo", "cuenta de abono", "ccc", "cuenta"],
}.items():
    for _r in _lista:
        _ROTULOS[_normalizar(_r)] = _tipo

_ETIQUETA = {
    "persona": ("personas", "[PERSONA {n}]"), "notario": ("notario", "[NOTARIO {n}]"),
    "direccion": ("domicilios", "[DIRECCIÓN {n}]"), "telefono": ("contacto", "[TELÉFONO]"),
    "email": ("contacto", "[EMAIL]"), "fecha": ("fechas", "[FECHA]"), "registro": ("registro", "[REGISTRO {n}]"),
    "catastro": ("catastro", "[REF. CATASTRAL {n}]"),
}
# Valores que no son datos ("(Ninguno)", "La persona no tiene los datos…").
_VALOR_VACIO = re.compile(r"^\W*(?:ninguno|ninguna|no consta|sin datos|la persona no tiene|n/?a|not ?provided|"
                          r"no disponible)?\W*$|"
                          r"^\W*la persona no tiene", re.I)


def _tipo_rotulo(izquierda: str) -> str | None:
    # Rótulos bilingües ("PROPIETARI / PROPIETARIO"): cuenta la última versión.
    izquierda = izquierda.split("/")[-1]
    n = _normalizar(izquierda)
    if len(izquierda.split()) > 8:
        return None
    if len(n) < 2:
        return None
    if n in _ROTULOS:
        return _ROTULOS[n]
    # El rótulo al final de una línea más larga: "Información Registral expedida por:".
    for r, t in sorted(_ROTULOS.items(), key=lambda x: -len(x[0])):
        if len(r) >= 8 and n.endswith(r):
            return t
    if len(n) >= 5:
        mejor = max(_ROTULOS, key=lambda r: _parecido(n, r))
        if _parecido(n, mejor) >= 0.78:
            return _ROTULOS[mejor]
    # "Telllora", "Telf." → teléfono
    if re.match(r"te[l1i]|fax", n):
        return "telefono"
    return None


_NOMBRE_OCR = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñ'’\-]{3,}(?:[ ,]+[A-Za-zÁÉÍÓÚÑáéíóúñ'’\-]{2,}){1,4}")


def _hallazgo_valor(texto: TextoDocumento, tipo: str, a: int, b: int) -> Hallazgo | None:
    h = _crear_hallazgo(texto, tipo, a, b)
    if h is not None:
        # Lo leído por OCR puede estar mal: solo se busca en el resto del documento si es
        # un nombre bien formado; lo demás se tapa únicamente donde aparece.
        h.propagar = h.categoria in ("personas", "notario") and bool(_NOMBRE_OCR.fullmatch(h.valor or ""))
    return h


def _crear_hallazgo(texto: TextoDocumento, tipo: str, a: int, b: int) -> Hallazgo | None:
    valor = " ".join(texto.texto[a:b].split())
    if not valor or _VALOR_VACIO.match(valor) or not re.search(r"[A-Za-z0-9]", valor):
        return None
    if tipo == "documento":
        num = compactar(valor)
        tipo_doc = "NIF" if re.match(r"[A-W]\d", num) else tipo_documento(num) if re.search(r"\d{5}", num) \
            else "DOCUMENTO"
        return Hallazgo("documentos", a, b, f"[{tipo_doc} {{n}}]", num, valor=valor)
    if tipo == "telefono":
        if sum(c.isdigit() for c in valor) < 6:
            return None
        return Hallazgo("contacto", a, b, "[TELÉFONO]", re.sub(r"\D", "", valor), valor=valor)
    if tipo == "iban":
        m = _IBAN_OCR.search(texto.texto, a, b) or _CIFRAS_CUENTA.search(texto.texto, a, b)
        return _hallazgo_cuenta(texto, m.start(), m.end()) if m else None
    if tipo == "persona":
        if len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", valor)) < 1:
            return None
    categoria, etiqueta = _ETIQUETA[tipo]
    return Hallazgo(categoria, a, b, etiqueta, plegar(valor).lower(), valor=valor)


_CP = re.compile(r"(?<!\d)(?:0[1-9]|[1-4]\d|5[0-2])\d{3}(?!\d)")
_VIA_OCR = re.compile(r"\b(?:calle|c/|cl|avda|av|avenida|plaza|pza|paseo|camino|carretera|ctra|urb|"
                      r"urbanizacion|ronda|rambla|carrer|passeig)\b", re.I)
_TEL_SIN_DOS_PUNTOS = re.compile(r"^\s*(?:fax|tel[eé]?f?o?n?o?|telf|m[oó]vil)\.?\s+(?P<v>\S.*)$", re.I)


def _linea_sin_rotulo(texto: TextoDocumento, a: int, b: int) -> Hallazgo | None:
    """Líneas sin «Rótulo:» que son datos: "Fax 922714565", "Av. de los Vientos, 10, 38670 Adeje"."""
    linea = texto.texto[a:b]
    m = _TEL_SIN_DOS_PUNTOS.match(linea)
    if m and sum(c.isdigit() for c in m.group("v")) >= 6:
        h = _crear_hallazgo(texto, "telefono", a + m.start("v"), b)
        if h:
            h.propagar = False
        return h
    # Dirección: código postal + otro número + coma (o un tipo de vía), en una línea corta.
    if 8 <= len(linea) <= 100 and _CP.search(linea) and sum(c.isalpha() for c in linea) >= 4:
        numeros = re.findall(r"\d+", linea)
        if _VIA_OCR.search(plegar(linea)) or ("," in linea and len(numeros) >= 2):
            corte = re.compile(_CORTES_DOMICILIO).search(texto.texto, a, b)  # ", con CIF …", ", en su calidad de"
            if corte:
                b = corte.start()
                linea = texto.texto[a:b]
            ini = a + len(linea) - len(linea.lstrip())
            return Hallazgo("domicilios", ini, b, "[DIRECCIÓN {n}]", plegar(" ".join(linea.split())),
                            valor=" ".join(linea.split()), propagar=False)
    return None


def detectar_rotulos_ocr(texto: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for _pag, (pa, pb) in rangos_paginas_ocr(texto).items():
        lineas = _lineas(texto, pa, pb)
        for k, (a, b) in enumerate(lineas):
            linea = texto.texto[a:b]
            m = re.search(r"[:;!]", linea[:60])
            if not m:
                h = _linea_sin_rotulo(texto, a, b)
                if h:
                    res.append(h)
                continue
            tipo = _tipo_rotulo(linea[:m.start()])
            if tipo is None or tipo == "nada":
                continue
            va = a + m.end()
            while va < b and texto.texto[va] in " \t.":
                va += 1
            vb = b
            if tipo == "direccion" and re.match(r"(?i)fiscal\b", texto.texto[va:vb]):
                continue  # cabecera de la tabla del Catastro ("… NIF Domicilio fiscal")
            if va >= vb:
                # "expedida por:" con el nombre en la línea siguiente (si no es otro rótulo).
                if k + 1 >= len(lineas) or tipo not in ("persona", "notario", "direccion"):
                    continue
                va, vb = lineas[k + 1]
                if re.search(r"[:;]", texto.texto[va:vb][:40]):
                    continue
            elif tipo == "direccion" and k + 1 < len(lineas):
                sa, sb = lineas[k + 1]
                sig = texto.texto[sa:sb]
                # La dirección sigue en la línea de abajo si esta no es otro rótulo.
                if not re.search(r"[:;]", sig[:40]) and re.search(r"\d", sig) and len(sig) < 90:
                    vb = sb
            res += _hallazgos_valor(texto, tipo, va, vb)
    return res


# --------------------------------------------- valores de nombre: limpieza y reclasificación
# IBAN leído por OCR: con espacios, en minúsculas ("Es00…") o con letras por cifras ("ESO0…", "ESG0…").
_IBAN_OCR = re.compile(r"(?<![A-Za-z0-9])[Ee][Ss][0-9OoGgBb]{2}(?:[ \t]?[0-9Oo]){14,26}(?![0-9])")
_CIFRAS_CUENTA = re.compile(r"(?<![\dA-Za-z])\d(?:[ \t]?\d){9,}(?!\d)")
# Sello o pie de la notaría: "NOTARIA 12 DE CIUDAD", "Notaría nº 12 de Ciudad" (con o sin espacios).
_RE_NOTARIA = re.compile(r"(?<!\w)(?:NOTAR[IÍ]A[ \t]+(?:N(?:[º°o]|UM(?:ERO)?)?\.?[ \t]*)?\d{1,3}|"
                         r"NOTAR\d{1,3}[IÍ]A)[ \t]*DE[ \t]*[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", re.I)
# "Solicitante: NOTARIA" / "Finalidad: 12DECIUDAD …": el OCR parte el sello en dos líneas.
_RE_NOTARIA_PARTIDA = re.compile(r"(?<!\w)(?P<a>NOTAR[IÍ]A)[ \t]*\n[^\n:;]{0,25}[:;][ \t]*"
                                 r"(?P<b>\d{1,3}[ \t]*DE[ \t]*[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ]{2,})", re.I)
# Forma jurídica al final, como la lee el OCR: "S L", "$ L", "5 L", "8 L", "S.L", "SL.", "S,A."…
_FORMA_OCR = re.compile(r"(?:^|[\s,])(?:[S$58][ \t]*[.,]?[ \t]*[LA]\.?|S\.?L\.?U\.?|S\.?A\.?U\.?|SLU|SAU)\W*$")
# Palabras de rótulos de tablas y justificantes que el OCR deja junto al valor.
_PALABRAS_ROTULO = ["iban", "ordenante", "beneficiario", "nif", "nie", "derecho", "domicilio", "fiscal",
                    "nombre", "apellidos", "razon", "social", "titular", "titulares", "cuenta", "importe",
                    "concepto", "referencia", "sucursal", "fecha", "categoria", "pago", "emitida", "porcentaje",
                    "datos", "generales", "adicionales", "informativos", "notaria", "adeudamos", "abonamos",
                    "codigo", "presentacion", "asiento", "oficina", "entidad", "banco", "bancaria"]
_ENLACES_ROTULO = {"de", "del", "la", "el", "y", "en", "a"}
# Lo que sigue al nombre y ya no es nombre: ", con N.I.E. …", ", titular con carácter…", "(Apoderado)".
_FIN_NOMBRE = re.compile(r"(?i)\s*[\(\[]|,?\s+(?:con|titular|mayor|vecin[oa]|provist[oa]|nacid[oa]|casad[oa]|"
                         r"solter[oa]|viud[oa]|divorciad[oa]|de\s+nacionalidad)\b")
_IMPORTE = re.compile(r"(?i)^\W*[\d.,\s]+\W*(?:eur(?:os)?|€)?\W*$")


def _es_rotulo(valor: str) -> bool:
    """"IBAN DEL ORDENANTE", "NIF/NIE Derecho Domicilio fiscal ; K 5": solo rótulos (y basura)."""
    palabras = [w for w in re.findall(r"[a-z]+", plegar(valor).lower()) if len(w) >= 2]
    if not palabras:
        return True
    return all(w in _ENLACES_ROTULO or (len(w) >= 3 and any(_parecido(w, p) >= 0.8 for p in _PALABRAS_ROTULO))
               for w in palabras)


def _recortar_restos(t: str, a: int, b: int) -> tuple[int, int]:
    """Quita la basura del OCR alrededor del dato: "Z EMPRESA FICTICIA S L '" → "EMPRESA FICTICIA S L"."""
    tokens = [m for m in re.finditer(r"\S+", t[a:b])]
    while tokens and (not re.search(r"[A-Za-z0-9ÁÉÍÓÚÑáéíóúñ]", tokens[0].group())
                      or len(tokens[0].group().strip(".,;:")) <= 1):
        tokens.pop(0)
    while tokens:
        ult = tokens[-1].group().strip(".,;:")
        if not re.search(r"[A-Za-z0-9ÁÉÍÓÚÑáéíóúñ]", ult):
            tokens.pop()
            continue
        if len(ult) == 1:
            # "… S L": la L final es parte de la forma jurídica.
            if ult in "LA" and len(tokens) >= 2 and tokens[-2].group().strip(".,") in ("S", "$", "5", "8"):
                break
            tokens.pop()
            continue
        break
    if not tokens:
        return a, a
    return a + tokens[0].start(), a + tokens[-1].end()


def _hallazgo_cuenta(texto: TextoDocumento, a: int, b: int) -> Hallazgo:
    bruto = re.sub(r"\s", "", texto.texto[a:b]).upper()
    if bruto[:2] == "ES":
        cifras = bruto[:2] + bruto[2:].replace("O", "0").replace("G", "6").replace("B", "8")
        return Hallazgo("bancarios", a, b, "[IBAN {n}]", f"ocr:{cifras}", valor=" ".join(texto.texto[a:b].split()),
                        propagar=False)
    return Hallazgo("bancarios", a, b, "[CUENTA {n}]", f"cifras:{bruto}", valor=bruto, propagar=False)


def _hallazgo_notaria(texto: TextoDocumento, a: int, b: int) -> Hallazgo:
    valor = " ".join(texto.texto[a:b].split())
    return Hallazgo("notario", a, b, "[NOTARÍA {n}]", "notaria:" + _normalizar(valor), valor=valor, propagar=False)


def _sociedad_ocr(texto: TextoDocumento, a: int, b: int) -> Hallazgo | None:
    """Nombre con forma jurídica (también como la lee el OCR: "EMPRESA FICTICIA $ L") → sociedad,
    con la misma clave que le da el detector de sociedades (el nombre sin la forma)."""
    valor = texto.texto[a:b]
    m = _FORMA.search(valor)
    if m:
        b = a + m.end()
        nucleo = valor[:m.start()]
    else:
        m = _FORMA_OCR.search(valor) or re.search(r"(?<=S)S[ \t]+[LA]\.?\W*$", valor)
        if not m:
            return None
        nucleo = valor[:m.start()]
    while b > a and texto.texto[b - 1] in " ,;:":
        b -= 1
    nucleo = " ".join(nucleo.split()).strip(" ,.")
    if len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", nucleo)) < 1 or sum(c.isalpha() for c in nucleo) < 4:
        return None
    return Hallazgo("sociedades", a, b, "[SOCIEDAD {n}]", plegar(nucleo).lower(),
                    valor=" ".join(texto.texto[a:b].split()), propagar=False)


def _banco_ocr(texto: TextoDocumento, a: int, b: int) -> Hallazgo | None:
    """"BANCO EJEMPLO , OFICINA CENTRO" (banco y oficina): es una sociedad, con la clave del banco."""
    m = _RE_BANCO.match(texto.texto, a, b)
    if m is None:
        return None
    nucleo = " ".join(_FORMA.sub(" ", m.group("v")).split()).strip(" ,.")
    tokens = nucleo.split()
    while tokens and plegar(tokens[-1]).lower() in ("de", "del", "la", "y"):
        tokens.pop()
    if len(tokens) < 2:
        return None
    return Hallazgo("sociedades", a, b, "[SOCIEDAD {n}]", plegar(" ".join(tokens)).lower(),
                    valor=" ".join(texto.texto[a:b].split()), propagar=False)


def _hallazgos_valor(texto: TextoDocumento, tipo: str, a: int, b: int) -> list[Hallazgo]:
    """Valor de un rótulo. Los de nombre se limpian antes de darlos por persona: el OCR mezcla
    en la misma línea otros rótulos ("IBAN DEL ORDENANTE"), el IBAN, la notaría y restos."""
    if tipo not in ("persona", "notario"):
        h = _hallazgo_valor(texto, tipo, a, b)
        return [h] if h else []
    t = texto.texto
    res: list[Hallazgo] = []
    m = _RE_NOTARIA.search(t, a, b)
    if m:
        return [_hallazgo_notaria(texto, m.start(), m.end())]
    if re.match(r"(?i)NOT\S{0,5}\d", t[a:b].lstrip()):
        # El sello de la notaría tan mal leído que no se reconoce ("NOT1A2 DRE ICIUDAD DEPROVINCIA").
        x, y = _recortar_restos(t, a, b)
        return [_hallazgo_notaria(texto, x, y)] if y > x else []
    # Otro rótulo en la misma línea ("… S L Titulares: …"): el valor acaba ahí.
    m = re.search(r"\s([A-Za-zÁÉÍÓÚÑáéíóúñ]{3,})[ \t]*[:;]", t[a:b])
    if m and m.start() > 2:
        otro = _tipo_rotulo(m.group(1))
        if otro is not None:  # el valor del segundo rótulo también es un dato
            va = a + m.end()
            while va < b and t[va] in " \t.":
                va += 1
            if va < b:
                res += _hallazgos_valor(texto, otro, va, b)
        b = a + m.start()
    m = _IBAN_OCR.search(t, a, b)
    if m:
        res.append(_hallazgo_cuenta(texto, m.start(), m.end()))
        b = m.start()
    m = re.search(r"(?i)(?<![\w])(?:iban|nif|nie|dni|cif)(?![\w])", t[a:b])
    if m:
        b = a + m.start()
    m = _FIN_NOMBRE.search(t, a, b)
    if m and m.start() > a + 2:
        b = m.start()
    a, b = _recortar_restos(t, a, b)
    if b <= a or _es_rotulo(t[a:b]) or _IMPORTE.match(t[a:b]):
        return res  # rótulos, importes ("13,00 EUR") y valores vacíos no son nombres
    soc = _sociedad_ocr(texto, a, b) or _banco_ocr(texto, a, b)
    if soc is not None:
        return res + [soc]
    h = _hallazgo_valor(texto, tipo, a, b)
    return res + ([h] if h else [])


def detectar_notarias_ocr(texto: TextoDocumento) -> list[Hallazgo]:
    """Sello o pie de la notaría en las páginas leídas por OCR (también sin rótulo delante)."""
    res = []
    for pa, pb in list(rangos_paginas_ocr(texto).values()) + texto.membrete:
        for m in _RE_NOTARIA.finditer(texto.texto, pa, pb):
            res.append(_hallazgo_notaria(texto, m.start(), m.end()))
        for m in _RE_NOTARIA_PARTIDA.finditer(texto.texto, pa, pb):
            clave = "notaria:" + _normalizar(m.group("a") + m.group("b"))
            for g in ("a", "b"):
                res.append(Hallazgo("notario", m.start(g), m.end(g), "[NOTARÍA {n}]", clave,
                                    valor=" ".join((m.group("a") + " " + m.group("b")).split()), propagar=False))
    return res


# -------------------------------------------------------- 3) bloques de titularidad
_FIN_BLOQUE = ["construccion", "parcela", "cargas", "datos descriptivos", "datos catastrales",
               "relacion de parcelas", "superficie", "cargas procedencia", "cargas propias",
               "informacion de recepcion", "asientos pendientes"]


# Palabras de la tabla de titularidad que no son nombres (se comparan con tolerancia a errores del OCR).
_NO_NOMBRE_TITULAR = ["nota", "simple", "informativa", "finca", "registro", "registral", "titular",
                      "titularidad", "titulares", "herederos", "derecho", "domicilio", "apellidos", "nombre",
                      "razon", "social", "tomo", "libro", "folio", "alta", "propiedad", "pleno", "dominio",
                      "cargas", "notaria", "principal", "datos", "porcentaje", "participacion", "usufructo",
                      "nuda", "privativo", "ganancial", "inscripcion", "calle", "avenida", "plaza", "parcela"]
_MAYUS_OCR = r"(?<![\w\-])[A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ\-]{2,}(?![\w])"
_RE_PALABRAS_MAYUS = re.compile(rf"{_MAYUS_OCR}(?:[ \t]+(?:(?:DE|DEL|LA|Y)[ \t]+)?{_MAYUS_OCR})+")


def _es_palabra_de_tabla(palabra: str) -> bool:
    n = _normalizar(palabra)
    return any(_parecido(n, p) >= 0.8 for p in _NO_NOMBRE_TITULAR) or n in LUGARES


# Encabezado del bloque, en cualquier parte de la línea: el OCR lo mezcla con la columna de al lado
# ("CL INVENTADA 7 , CIUDAD [PROVINCIA] É SS |] Titularidad principal $"); también la cabecera de la tabla.
_RE_ENCABEZADO = re.compile(r"(?i)titul\w{0,3}r\w{0,2}dad|\btitulares\b|datos\s+(?:del\s+)?titular|"
                            r"titular\s+registral|apellidos\s+nombre")
# Documento de la fila, aunque el OCR lo lea mal ("XO888292X", "Ya236823F", "857591075").
_DOC_FILA = re.compile(r"(?<![\w])[A-Za-z0-9]{8,12}(?![\w])")
# Continuación del domicilio en la línea siguiente: "… 07000 CIUDAD [PROVINCIA]" (con el CP mal leído).
_CP_CIUDAD = re.compile(r"(?<!\d)\d{4,5}\S?[ \t]*[A-ZÁÉÍÓÚÑ(\[]{2,}")
_VIA_FILA_PEGADA = re.compile(r"(?<![A-Za-z])(?:CL|AV|AVDA|PZ|PS|CR|CTRA|CM|UR|DS|CALLE|C/)\.?[ \t]*[A-ZÁÉÍÓÚÑ]{2,}")


def _documento_fila(texto: TextoDocumento, a: int, b: int) -> Hallazgo | None:
    for m in _DOC_FILA.finditer(texto.texto, a, b):
        v = m.group()
        if sum(c.isdigit() for c in v) < 6 or v.isalpha() or (len(v) > 10 and sum(c.isdigit() for c in v) < 7):
            continue
        clave = v.upper().replace("O", "0")
        tipo = "NIE" if clave[0] in "XYZ" else "NIF" if clave[0].isalpha() else "DOCUMENTO"
        return Hallazgo("documentos", m.start(), m.end(), f"[{tipo} {{n}}]", compactar(clave), valor=v,
                        propagar=False)
    return None


def detectar_bloques_titularidad(texto: TextoDocumento) -> list[Hallazgo]:
    """Tras "Titularidad" (Catastro, nota registral) viene una tabla con nombre, NIF y domicilio
    que el OCR lee desordenada. De cada fila: el nombre (palabras en mayúsculas que no son rótulos
    de la tabla) como [PERSONA n] o [SOCIEDAD n], el documento aunque esté mal leído y, desde la vía
    ("CL …", "AV …") o lo que sigue al documento, el domicilio. Los rótulos y la basura se dejan."""
    res: list[Hallazgo] = []
    vistos: list[tuple[str, str, str]] = []  # (normalizado, clave, valor): agrupa lecturas parecidas
    for _pag, (pa, pb) in rangos_paginas_ocr(texto).items():
        lineas = _lineas(texto, pa, pb)
        procesadas: set[int] = set()
        k = 0
        while k < len(lineas):
            a, b = lineas[k]
            k += 1
            if not _RE_ENCABEZADO.search(texto.texto, a, b):
                continue
            filas = 0
            while k < len(lineas) and filas < 6:
                sa, sb = lineas[k]
                sig = texto.texto[sa:sb]
                n = _normalizar(sig.split(":")[0])
                if any(_parecido(n[:len(_normalizar(f)) + 2], _normalizar(f)) >= 0.8 for f in _FIN_BLOQUE):
                    break
                k += 1
                if _RE_ENCABEZADO.search(sig):
                    # Otro encabezado o la cabecera de la tabla; el OCR a veces mete en ella datos de la
                    # fila ("Razón social NY0000000X … CM INVENTADO 3 CIUDAD"): el documento y la vía sí.
                    doc = _documento_fila(texto, sa, sb)
                    if doc is not None:
                        res.append(doc)
                        via = _VIA_FILA_PEGADA.search(texto.texto, doc.fin, sb)
                        if via:
                            x, y = _recortar_restos(texto.texto, via.start(), sb)
                            if y > x:
                                res.append(Hallazgo("domicilios", x, y, "[DOMICILIO {n}]", f"titular:{x}",
                                                    valor=" ".join(texto.texto[x:y].split()), propagar=False))
                    continue
                if re.search(r"[:;]", sig[:40]):
                    if _es_rotulo(sig):
                        continue  # solo rótulos ("Apellidos Nombre / Razón social : NIF/NIE …")
                    k -= 1
                    break  # una línea "Rótulo: valor": la tratan las reglas de rótulos
                filas += 1
                procesadas.add(sa)
                res += _fila_titularidad(texto, sa, sb, vistos)
                if k < len(lineas) and _nombre_en_linea(texto, sa, sb, []) is not None:
                    na, nb = lineas[k]
                    if _CP_CIUDAD.search(texto.texto, na, nb) and _nombre_en_linea(texto, na, nb, []) is None \
                            and not _RE_ENCABEZADO.search(texto.texto, na, nb):
                        x, y = _recortar_restos(texto.texto, na, nb)
                        if y > x:
                            procesadas.add(na)
                            k += 1
                            res.append(Hallazgo("domicilios", x, y, "[DOMICILIO {n}]", f"titular:{x}",
                                                valor=" ".join(texto.texto[x:y].split()), propagar=False))
        # Filas sueltas: el OCR no siempre lee el encabezado. Una línea con un nombre en mayúsculas seguido
        # de un documento ("GOMEZ DE PRUEBA ROSA 00000000T AV …") es una fila de titulares.
        for k, (sa, sb) in enumerate(lineas):
            if sa in procesadas:
                continue
            h = _nombre_en_linea(texto, sa, sb, [])
            if h is None or not _DOC_FILA.match(texto.texto, h.fin + len(texto.texto[h.fin:sb]) -
                                                len(texto.texto[h.fin:sb].lstrip(" \t,;:—-")), sb):
                continue
            if _documento_fila(texto, h.fin, min(sb, h.fin + 16)) is None:
                continue
            procesadas.add(sa)
            res += _fila_titularidad(texto, sa, sb, vistos)
            if k + 1 < len(lineas):
                na, nb = lineas[k + 1]
                if na not in procesadas and _CP_CIUDAD.search(texto.texto, na, nb) and \
                        _nombre_en_linea(texto, na, nb, []) is None:
                    x, y = _recortar_restos(texto.texto, na, nb)
                    if y > x:
                        procesadas.add(na)
                        res.append(Hallazgo("domicilios", x, y, "[DOMICILIO {n}]", f"titular:{x}",
                                            valor=" ".join(texto.texto[x:y].split()), propagar=False))
    return res


def _fila_titularidad(texto: TextoDocumento, sa: int, sb: int, vistos: list) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    sig = texto.texto[sa:sb]
    h = _nombre_en_linea(texto, sa, sb, vistos)
    desde = sa
    if h is not None:
        res.append(h)
        desde = h.fin
    doc = _documento_fila(texto, desde, sb)
    if doc is not None:
        res.append(doc)
        desde = doc.fin
    via = _VIA_FILA_PEGADA.search(texto.texto, desde, sb)
    if via:
        x, y = _recortar_restos(texto.texto, via.start(), sb)
    elif (h is not None or doc is not None) and sum(c.isdigit() for c in texto.texto[desde:sb]) >= 3:
        x, y = _recortar_restos(texto.texto, desde, sb)  # lo que sigue al nombre: domicilio mal leído
    elif h is None and doc is None and re.search(r"(?<!\d)\d{5}(?!\d)", sig):
        # Domicilio del titular (con código postal) en su propia línea, aunque el OCR lo lea mal.
        x, y = sa + len(sig) - len(sig.lstrip()), sb - (len(sig) - len(sig.rstrip()))
    else:
        return res
    if y > x:
        res.append(Hallazgo("domicilios", x, y, "[DOMICILIO {n}]", f"titular:{x}",
                            valor=" ".join(texto.texto[x:y].split()), propagar=False))
    return res


def _nombre_en_linea(texto: TextoDocumento, a: int, b: int, vistos: list) -> Hallazgo | None:
    """Primer grupo de 2 o más palabras en mayúsculas de la línea que no son rótulos."""
    for m in _RE_PALABRAS_MAYUS.finditer(texto.texto, a, b):
        previo = texto.texto[a:m.start()]
        # "[ILLES BALEARS]" (provincia del Catastro), "AV PEDRO VAQUER 26" (nombre de una calle).
        if previo.rstrip()[-1:] in ("[", "(") or texto.texto[m.end():m.end() + 1] == "]" or re.search(r"(?i)\b(?:av|avda|cl|c/|calle|pz|plaza|ps|paseo|cr|ctra|"
                                                      r"camino|cm|ur|urb|carrer|passeig)\.?\s*$", previo):
            continue
        if re.match(r"(?i)(?:AJUNTAMENT|AYUNTAMIENTO|DIPUTACI|GOBIERNO|GOVERN|COMUNIDAD|ESTADO|CONSELL|CABILDO|"
                    r"JUNTA|GENERALITAT|ADMINISTRACI|MINISTERIO|TESORER)", m.group()):
            continue  # organismo público, no una persona
        palabras = list(re.finditer(r"\S+", m.group()))
        if any(_es_palabra_de_tabla(p.group()) for p in palabras):
            # Quedarse con el tramo inicial de palabras válidas ("BARRANCO FERNANDEZ FRANCISCA HEREDEROS").
            validas = []
            for p in palabras:
                if _es_palabra_de_tabla(p.group()):
                    break
                validas.append(p)
            if len(validas) < 2:
                continue
            palabras = validas
        ini, fin = m.start() + palabras[0].start(), m.start() + palabras[-1].end()
        # "EMPRESA FICTICIA S L", "BANCO X SA A00000000": con forma jurídica detrás es una sociedad.
        resto = texto.texto[fin:b]
        f = re.match(r"[ \t,]*(?:[S$58][ \t]*[.,]?[ \t]*[LA]\.?|S\.?L\.?U\.?|S\.?A\.?U\.?|SLU|SAU)(?![\w])",
                     resto)
        # "EMPRESA FICTICIAS L": el OCR pega la S de la forma jurídica a la última palabra.
        pegada = re.match(r"[ \t]+[LA]\.?(?![\w])", resto) if palabras[-1].group().endswith("S") else None
        if f or pegada:
            soc = _sociedad_ocr(texto, ini, fin + (f or pegada).end())
            if soc is not None:
                return soc
        valor = " ".join(texto.texto[ini:fin].split())
        norm = _normalizar(valor)
        if len(norm) < 8:
            continue
        previo = next((v for v in vistos if _parecido(norm, v[0]) >= 0.8), None)
        if previo is None:
            previo = (norm, plegar(valor), valor)
            vistos.append(previo)
        return Hallazgo("personas", ini, fin, "[PERSONA {n}]", previo[1], valor=previo[2], propagar=False)
    return None


_CIFRAS_LARGAS = re.compile(r"(?<![\dA-Za-z])\d{10,}(?!\d)")


def detectar_cuentas_ocr(texto: TextoDocumento) -> list[Hallazgo]:
    """Secuencias de 10 cifras o más (número de cuenta de un cheque, banda magnética): el OCR
    suele estropear algún dígito y entonces no pasan la validación de IBAN o CCC."""
    res = []
    for pa, pb in rangos_paginas_ocr(texto).values():
        for m in _CIFRAS_LARGAS.finditer(texto.texto, pa, pb):
            res.append(Hallazgo("bancarios", m.start(), m.end(), "[CUENTA {n}]", f"cifras:{m.group()}",
                                valor=m.group(), propagar=False))
    return res


def detectar_ocr(texto: TextoDocumento) -> list[Hallazgo]:
    res = detectar_membrete(texto)
    if not texto.paginas_ocr:
        return res
    return (res + detectar_copias_identidad(texto) + detectar_rotulos_ocr(texto)
            + detectar_bloques_titularidad(texto) + detectar_cuentas_ocr(texto) + detectar_notarias_ocr(texto)
            + detectar_ibans_ocr(texto))


def detectar_ibans_ocr(texto: TextoDocumento) -> list[Hallazgo]:
    """IBAN mal leídos ("Es00 … p", "ESO0…"): no pasan la validación y el detector de IBAN no los ve."""
    res = []
    for pa, pb in rangos_paginas_ocr(texto).values():
        for m in _IBAN_OCR.finditer(texto.texto, pa, pb):
            res.append(_hallazgo_cuenta(texto, m.start(), m.end()))
    return res


# ------------------------------------------------------ membrete de la primera página
_RE_WEB_OCR = re.compile(r"(?i)\b(?:[wv]{1,2}[a-z]?[wv]\.|https?)|\.(?:c[o0]m|e[s5]|net|org|cat|eu)\b")
_SOLO_CARGO = re.compile(r"^\W*(?:notari[oa]?s?|abogad[oa]s?|despacho|ilustre|colegio|copia|simple|autorizada|"
                         r"electr[oó]nica|del?|y|i|\W)*\W*$", re.I)


def detectar_membrete(texto: TextoDocumento) -> list[Hallazgo]:
    """Recuadro del notario arriba a la derecha de la primera página (texto digital o imagen leída
    por OCR): nombre, dirección, teléfono, correo y web. Cada línea se tapa con la etiqueta de lo que es."""
    res: list[Hallazgo] = []
    for a, b in texto.membrete:
        # Fuera los restos sin letras ni cifras de los extremos ("- ", "“"); el resto es dato ("12, 3").
        tokens = [m for m in re.finditer(r"\S+", texto.texto[a:b]) if re.search(r"\w", m.group())]
        if not tokens:
            continue
        a, b = a + tokens[0].start(), a + tokens[-1].end()
        linea = texto.texto[a:b]
        if b <= a or _SOLO_CARGO.match(plegar(linea)) or sum(c.isalnum() for c in linea) < 3:
            continue
        valor = " ".join(linea.split())
        clave = plegar(valor).lower()
        cifras = sum(c.isdigit() for c in linea)
        if "@" in linea:
            res.append(Hallazgo("contacto", a, b, "[EMAIL {n}]", clave, valor=valor, propagar=False))
        elif _RE_WEB_OCR.search(linea):
            res.append(Hallazgo("contacto", a, b, "[WEB {n}]", clave, valor=valor, propagar=False))
        elif _RE_NOTARIA.search(linea):
            m = _RE_NOTARIA.search(linea)
            res.append(_hallazgo_notaria(texto, a + m.start(), a + m.end()))
        elif cifras >= 9 or (cifras >= 6 and re.search(r"(?i)\b(?:t[li1]f|tel|telf|fax|m[oó]vil)", linea)):
            res.append(Hallazgo("contacto", a, b, "[TELÉFONO {n}]", re.sub(r"\D", "", linea), valor=valor,
                                propagar=False))
        elif cifras:
            res.append(Hallazgo("domicilios", a, b, "[DIRECCIÓN {n}]", f"membrete:{clave}", valor=valor,
                                propagar=False))
        else:
            # Nombre del notario (sin «NOTARIO» si va en la misma línea).
            nombre = re.sub(r"(?i)[,\s]*\bnotari[oa]\b.*$", "", valor).strip(" ,")
            if len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", nombre)) < 2:
                continue
            # Clave propia: unir_lecturas_ocr lo une al notario del texto digital (y se queda con su
            # nombre bien escrito, no con la lectura del OCR).
            res.append(Hallazgo("notario", a, b, "[NOTARIO {n}]", "membrete:" + plegar(nombre).lower(),
                                valor=nombre, propagar=False))
    return res


def _ocurrencias_ocr(texto: TextoDocumento, ent: Entidad) -> bool:
    """Todas las apariciones son lecturas dudosas: páginas OCR o el membrete de la primera página."""
    for a, b in ent.ocurrencias:
        if any(x <= a and b <= y for x, y in texto.membrete):
            continue
        g = next((g for g in texto.glifos[a:b] if g is not None), None)
        if g is None or not g.ocr:
            return False
    return True


def _nucleo(ent: Entidad) -> str:
    v = ent.valor
    if ent.categoria in ("sociedades", "personas"):
        v = _FORMA.sub(" ", v)
        v = _FORMA_OCR.sub("", v)
    elif ent.categoria == "bancarios":
        v = re.sub(r"\s", "", v).upper()
        return re.sub(r"[^0-9]", "", v[2:].replace("O", "0").replace("G", "6").replace("B", "8"))
    return _normalizar(v)


def _misma_notaria(a: Entidad, b: Entidad) -> bool:
    """"NOTARIA 58 DE CIUDAD", "NOTARIA 68 DECIUDAD", "NOT4A5 DRE ICIUDAD": el OCR estropea el sello de
    la notaría de muchas formas. En las páginas escaneadas (certificaciones que pide el notario
    autorizante) es siempre la misma, así que sus lecturas se unen."""
    return True


def _contiene(n: str, m: str) -> bool:
    """"CALLE F BANCO EJEMPLO" acaba en "BANCO EJEMPLO"; "BANCO EJEMPLO CIUDAD" empieza por "BANCOEJEMPLO"
    (con algún error de lectura)."""
    if len(m) < 8 or len(n) <= len(m):
        return False
    return _parecido(n[-len(m):], m) >= 0.88 or _parecido(n[:len(m)], m) >= 0.88


def unir_lecturas_ocr(texto: TextoDocumento, entidades: list[Entidad]) -> list[Entidad]:
    """El OCR lee el mismo dato de varias formas ("BANCO EJEMPLO" y "BARCO EJEMPLO", "NOTARIA 12 DE
    CIUDAD" y "NOTARIA 72 DECIUDAD", un IBAN con una cifra mal): las lecturas que solo aparecen en
    páginas OCR se unen a la entidad más parecida de su tipo, para que todas lleven la misma etiqueta.
    Un nombre leído por OCR igual que una sociedad conocida (sin la forma jurídica) pasa a ser esa sociedad.
    Las personas no se unen entre sí por parecido (dos hermanos pueden llamarse casi igual)."""
    umbral = {"sociedades": 0.88, "notario": 0.85, "bancarios": 0.88}
    orden = sorted(entidades, key=lambda e: (_ocurrencias_ocr(texto, e), -len(e.ocurrencias)))
    vivas: list[Entidad] = []
    for ent in orden:
        destino = None
        if _ocurrencias_ocr(texto, ent):
            n = _nucleo(ent)
            if len(n) >= 6:
                for otra in vivas:
                    if ent.categoria == "personas" and otra.categoria == "sociedades":
                        if _parecido(n, _nucleo(otra)) >= 0.9:
                            destino = otra
                            break
                    elif otra.categoria == ent.categoria in umbral:
                        notarias = (ent.clave or "").startswith("notaria:") and (otra.clave or "").startswith("notaria:")
                        m = _nucleo(otra)
                        if (notarias and _misma_notaria(ent, otra)) or _parecido(n, m) >= umbral[ent.categoria] \
                                or (ent.categoria == "sociedades" and _contiene(n, m)):
                            destino = otra
                            break
        if destino is None:
            vivas.append(ent)
        else:
            destino.ocurrencias += ent.ocurrencias
    return [e for e in entidades if any(e is v for v in vivas)]


# --------------------------------------------- 4) nombres conocidos escritos de otra forma
_NO_TOKEN = {"de", "del", "la", "las", "los", "y", "i", "e", "don", "dona", "santa", "santo", "san", "cruz",
             "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre", "notario", "notaria", "parte"}


def propagar_nombres_ocr(texto: TextoDocumento, entidades: list[Entidad]) -> None:
    """En las páginas OCR, cada nombre y apellido de una persona ya detectada se busca suelto,
    en cualquier orden ("FROLOV Vitaly", "KARDO, HEDATI") y admitiendo un carácter mal leído
    en los de 6 letras o más. Las palabras encontradas seguidas forman una sola aparición."""
    rangos = rangos_paginas_ocr(texto)
    if not rangos:
        return
    tokens: dict[str, Entidad] = {}
    for ent in entidades:
        # Solo nombres fiables: no lo leído en bloques de titularidad ni otras lecturas dudosas.
        if ent.categoria not in ("personas", "notario") or ent.pagina_completa is not None or not ent.propagar:
            continue
        for t in re.split(r"[\s\-,]+", plegar(ent.valor)):
            t = re.sub(r"[^a-z]", "", t)
            if len(t) >= 4 and t not in _NO_TOKEN:
                tokens.setdefault(t, ent)
    if not tokens:
        return
    por_longitud: dict[int, list[str]] = {}
    for t in tokens:
        por_longitud.setdefault(len(t), []).append(t)

    def coincide(palabra: str) -> Entidad | None:
        if palabra in tokens:
            return tokens[palabra]
        if len(palabra) < 6:
            return None
        for n in range(len(palabra) - 2, len(palabra) + 3):
            for t in por_longitud.get(n, []):
                # 1 error a partir de 6 letras, 2 a partir de 8 ("ASUDALRY" = "ALSUDAIRY").
                tolerancia = 2 if min(len(t), len(palabra)) >= 8 else 1 if len(t) >= 6 else 0
                if tolerancia and distancia(palabra, t) <= tolerancia:
                    return tokens[t]
        return None

    for pa, pb in rangos.values():
        actual: tuple[int, int, Entidad] | None = None
        for m in re.finditer(r"[a-z]+", texto.plegado[pa:pb]):
            ent = coincide(m.group())
            a, b = pa + m.start(), pa + m.end()
            if ent is None:
                if actual:
                    actual[2].ocurrencias.append(actual[:2])
                    actual = None
                continue
            # Se une a la anterior si solo las separan espacios, comas o "<" (zona MRZ).
            if actual and re.fullmatch(r"[\s,<]*", texto.texto[actual[1]:a]):
                actual = (actual[0], b, actual[2])
            else:
                if actual:
                    actual[2].ocurrencias.append(actual[:2])
                actual = (a, b, ent)
        if actual:
            actual[2].ocurrencias.append(actual[:2])
        _extender_a_mayusculas(texto, pa, pb, entidades)


_PALABRA_MAYUS = re.compile(r"[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}")


def _extender_a_mayusculas(texto: TextoDocumento, pa: int, pb: int, entidades: list[Entidad]) -> None:
    """Un nombre reconocido en parte ("LANA KUALED ROMAaNO: ASUDALRY", con KUALED = KHALED) se
    extiende a las palabras contiguas de la misma línea escritas en mayúsculas."""
    t = texto.texto
    for ent in entidades:
        if ent.categoria not in ("personas", "notario") or not ent.propagar:
            continue
        nuevas = []
        for a, b in ent.ocurrencias:
            if not (pa <= a < pb):
                continue
            # hacia la derecha
            while True:
                m = re.match(r"[ \t,:<]{1,3}(\S+)", t[b:pb])
                if not m or not _es_mayusculas(m.group(1)):
                    break
                b += m.end()
            # hacia la izquierda
            while True:
                m = re.search(r"(\S+)[ \t,:<]{1,3}$", t[max(pa, a - 40):a])
                if not m or not _es_mayusculas(m.group(1)):
                    break
                a = max(pa, a - 40) + m.start()
            nuevas.append((a, b))
        if nuevas:
            ent.ocurrencias += nuevas


def _es_mayusculas(palabra: str) -> bool:
    letras = [c for c in palabra if c.isalpha()]
    if len(letras) < 3 or not _PALABRA_MAYUS.match(palabra.strip(",:;.")):
        return False
    return sum(c.isupper() for c in letras) / len(letras) >= 0.7 and plegar(palabra).lower() not in _NO_EXTENDER


_NO_EXTENDER = {"don", "dona", "notario", "notaria", "nie", "dni", "nif", "con", "para", "por", "euros",
                "banco", "santander", "cheque", "bancario", "fecha", "documento", "pasaporte", "registro"}
