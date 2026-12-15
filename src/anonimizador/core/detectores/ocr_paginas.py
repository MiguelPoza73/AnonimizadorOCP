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
from .registro import _FORMA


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
_VALOR_VACIO = re.compile(r"^\W*(?:ninguno|ninguna|no consta|sin datos|la persona no tiene|n/?a)?\W*$|"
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
    if tipo == "persona":
        if len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", valor)) < 1:
            return None
        if _FORMA.search(valor):
            return Hallazgo("sociedades", a, b, "[SOCIEDAD {n}]", plegar(valor).lower(), valor=valor)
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
            if tipo is None:
                continue
            va = a + m.end()
            while va < b and texto.texto[va] in " \t.":
                va += 1
            vb = b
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
            h = _hallazgo_valor(texto, tipo, va, vb)
            if h:
                res.append(h)
    return res


# -------------------------------------------------------- 3) bloques de titularidad
_ENCABEZADO_TITULAR = ["titularidad", "titularidad principal", "datos titular", "datos del titular",
                       "titulares", "titular registral"]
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
_RE_PALABRAS_MAYUS = re.compile(rf"{_MAYUS_OCR}(?:[ \t]+{_MAYUS_OCR})+")


def _es_palabra_de_tabla(palabra: str) -> bool:
    n = _normalizar(palabra)
    return any(_parecido(n, p) >= 0.8 for p in _NO_NOMBRE_TITULAR) or n in LUGARES


def detectar_bloques_titularidad(texto: TextoDocumento) -> list[Hallazgo]:
    """Tras "Titularidad" (Catastro, nota registral) viene una tabla con nombre, NIF y domicilio
    que el OCR lee desordenada. De cada línea se toma solo el nombre (palabras en mayúsculas
    que no son rótulos de la tabla) como [PERSONA n]; los NIF y domicilios los tapan sus propias
    reglas y el resto (basura del OCR, rótulos) se deja como está."""
    res: list[Hallazgo] = []
    vistos: list[tuple[str, str, str]] = []  # (normalizado, clave, valor): agrupa lecturas parecidas
    for _pag, (pa, pb) in rangos_paginas_ocr(texto).items():
        lineas = _lineas(texto, pa, pb)
        for k, (a, b) in enumerate(lineas):
            cab = _normalizar(texto.texto[a:b].split(":")[0])
            if not cab or len(texto.texto[a:b].split()) > 4:
                continue
            if not any(_parecido(cab, _normalizar(e)) >= 0.8 for e in _ENCABEZADO_TITULAR):
                continue
            for sa, sb in lineas[k + 1:k + 6]:
                sig = texto.texto[sa:sb]
                n = _normalizar(sig.split(":")[0])
                if any(_parecido(n[:len(_normalizar(f)) + 2], _normalizar(f)) >= 0.8 for f in _FIN_BLOQUE):
                    break
                if re.search(r"[:;]", sig[:40]):
                    break  # una línea "Rótulo: valor": la tratan las reglas de rótulos
                if any(_parecido(n, _normalizar(e)) >= 0.8 for e in _ENCABEZADO_TITULAR):
                    continue  # otro encabezado ("TITULARIDAD" seguido de "Datos titular")
                h = _nombre_en_linea(texto, sa, sb, vistos)
                if h is not None:
                    res.append(h)
                elif re.search(r"(?<!\d)\d{5}(?!\d)", sig):
                    # Domicilio del titular (con código postal), aunque el OCR lo lea mal.
                    x, y = sa + len(sig) - len(sig.lstrip()), sb - (len(sig) - len(sig.rstrip()))
                    res.append(Hallazgo("domicilios", x, y, "[DOMICILIO {n}]", f"titular:{x}",
                                        valor=" ".join(sig.split()), propagar=False))
    return res


def _nombre_en_linea(texto: TextoDocumento, a: int, b: int, vistos: list) -> Hallazgo | None:
    """Primer grupo de 2 o más palabras en mayúsculas de la línea que no son rótulos."""
    for m in _RE_PALABRAS_MAYUS.finditer(texto.texto, a, b):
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
    if not texto.paginas_ocr:
        return []
    return (detectar_copias_identidad(texto) + detectar_rotulos_ocr(texto) + detectar_bloques_titularidad(texto)
            + detectar_cuentas_ocr(texto))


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
