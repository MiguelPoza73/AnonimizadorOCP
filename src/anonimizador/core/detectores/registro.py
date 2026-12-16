"""Datos registrales, protocolo, códigos de verificación y sociedades."""
from __future__ import annotations

import re

from ..documento import TextoDocumento, plegar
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
# "bajo el número 1.343 de protocolo"
_RE_PROTOCOLO_DESPUES = re.compile(rf"\b{_NUM}\s+(?P<v>\d[\d.]*)\s+de\s+(?:su\s+)?protocolo", re.I)
# Hoja del Registro Mercantil: "Hoja TF 67954", "hoja número M-123456"
_RE_HOJA = re.compile(rf"\b[Hh]oja\s+(?:{_NUM}\s*)?(?P<v>[A-Z]{{1,3}}[\s\-]?\d{{3,}})")
# "En Arona - Los Cristianos, mi residencia": plaza del notario.
_RE_RESIDENCIA_NOTARIO = re.compile(r"\b[Ee][Nn]\s+(?P<v>[A-ZÁÉÍÓÚÑ][^,\n]{1,40}?)\s*,\s*(?i:mi|su)\s+(?i:residencia)")

# Formas jurídicas: "S.A.", "S. L.", "SLU", "S.A.U.", "Sociedad Limitada", "E.F.C."…
_FORMA = re.compile(
    r"(?<![\w.])(?:"
    r"S\.\s?(?:L|A|C|R\.\s?L)\.?(?:\s?[UPL]\.?)?(?!\w)|"           # S.L. S.A. S.L.U. S.A.U. S.C.P. S.L.L. S.R.L.
    r"S\s?\.?\s?(?:L|A)\s?\.\s?(?:U\s?\.?)?(?!\w)|"                 # S L. / SL. / S A. U.
    r"(?:SLU|SAU|SLL|SL|SA|SCP|SRL)(?![\w.])|"                      # sin puntos (solo en mayúsculas)
    r"S\.?\s?COOP\.?(?:\s?(?:AND|V|R|L)\.?)?(?!\w)|"
    r"E\.\s?F\.\s?C\.?(?!\w)|"
    # Formas extranjeras: LIMITED, LTD, LLC, INC, PLC, GMBH, CORP
    r"(?:LIMITED|Limited|LTD|Ltd|LLC|INC|Inc|PLC|GMBH|GmbH|CORP|Corp|CORPORATION|Corporation)\.?(?![\w])|"
    r"(?i:sociedad\s+(?:de\s+responsabilidad\s+limitada|limitada|an[óo]nima|cooperativa(?:\s+de\s+cr[ée]dito)?)"
    r"(?:\s+(?:unipersonal|laboral|profesional))?|"
    r"establecimiento\s+financiero\s+de\s+cr[ée]dito)(?!\w))")

# Bancos y cajas que suelen citarse sin forma jurídica.
_RE_BANCO = re.compile(
    r"(?<![\w])(?P<v>(?:(?:BANCO|Banco|CAJA|Caja|CAIXA|Caixa|KUTXA|Kutxa)(?:\s+(?:DE|de|DEL|del|DE\s+LA|de\s+la|"
    r"RURAL|Rural|Y|y|E|e))*(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ'’\-]*){1,5}|"
    r"CAIXABANK|CaixaBank|Caixabank|BANKINTER|Bankinter|KUTXABANK|Kutxabank|ABANCA|Abanca|UNICAJA|Unicaja|"
    r"IBERCAJA|Ibercaja|CAJAMAR|Cajamar|BANKIA|Bankia|OPENBANK|Openbank|CAJASUR|Cajasur|LIBERBANK|Liberbank|"
    r"B\.?B\.?V\.?A\.?|BBVA|ING\s+BANK|ING\s+Bank|DEUTSCHE\s+BANK|Deutsche\s+Bank|EVO)"
    r"(?:\s+(?:BANCO|Banco|BANK|Bank))?)(?![\w])")
# Instituciones citadas en el texto legal, no partes del negocio.
_BANCOS_PUBLICOS = re.compile(r"^(?:banco\s+de\s+espana|banco\s+central|banco\s+europeo|banco\s+mundial|"
                              r"caja\s+general\s+de\s+depositos|caja\s+de\s+depositos)", re.I)

# Palabras con mayúscula que preceden a la denominación pero no forman parte de ella.
_NO_DENOMINACION = {
    "mercantil", "sociedad", "entidad", "compania", "empresa", "denominada", "la", "el", "los", "las",
    "a", "al", "en", "con", "por", "para", "entre", "favor", "que", "otorga", "otorgada", "otorgado",
    "representacion", "nombre", "compareciente", "parte", "acreedora", "deudora", "prestamista",
    "prestataria", "vendedora", "compradora", "hipotecante", "fiadora", "avalista", "arrendadora",
    "arrendataria", "don", "dona", "d", "dª", "sr", "sra", "notario", "intervienen", "interviene",
    "comparecen", "comparece", "exponen", "expone", "otorgan", "estipulaciones", "titulo", "escritura",
    "prestamo", "credito", "hipoteca", "hipotecario", "compraventa", "poder", "poderes", "garantia",
    "y", "e", "o", "u", "de", "del", "su", "sus", "dicha", "dicho", "citada", "citado", "referida",
    "domicilio", "cif", "nif", "inscrita", "constituida", "administrador", "apoderado", "esta", "este",
    "acreedor", "deudor", "vendedor", "comprador", "poderdante", "sujetos", "sujeto",
    # rótulos de justificantes bancarios y certificaciones leídos por OCR
    "titular", "titulares", "cuenta", "contrato", "iban", "ordenante", "beneficiario", "certificacion",
    "catastral", "usuario", "cliente", "oficina", "sucursal", "agencia", "cualquieroficina", "contravalor",
    "tipo", "fecha",
}
_CONECTORES_SOC = {"de", "del", "la", "las", "los", "y", "e", "&", "i", "d'", "l'"}
_TOKEN_SOC = re.compile(r"[A-ZÁÉÍÓÚÑÜÇ0-9&][\wÁÉÍÓÚÑÜÇáéíóúñüç&'’.\-]*$|&$")


def _denominacion_antes(t: str, fin: int) -> int:
    """Inicio de la denominación que acaba en `fin` (justo antes de la forma jurídica)."""
    tokens = list(re.finditer(r"[^\s,;:()\"«»“”]+", t[max(0, fin - 120):fin]))
    base = max(0, fin - 120)
    ini = fin
    pendientes: list[re.Match] = []  # conectores aún sin palabra significativa delante
    for tok in reversed(tokens):
        a, b = base + tok.start(), base + tok.end()
        hueco = t[b:ini if not pendientes else base + pendientes[-1].start()]
        if re.search(r"[;:()\"«»“”]|\n\s*\n", hueco):
            break
        # Una coma solo se cruza dentro de una denominación entrecomillada
        # (“ABANCA, CORPORACIÓN BANCARIA, S.A.”).
        if "," in hueco and not _entre_comillas(t, a):
            break
        palabra = tok.group()
        pl = plegar(palabra.strip(".")).lower()
        if pl in _CONECTORES_SOC:
            pendientes.append(tok)
            continue
        if pl in _NO_DENOMINACION or not _TOKEN_SOC.match(palabra) or _FORMA.fullmatch(palabra):
            break
        if sum(c.isdigit() for c in palabra) >= 5:
            break  # un NIF, una cuenta o un IBAN no forman parte del nombre
        if re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", palabra) and palabra.endswith("XXX"):
            break  # código BIC ("BSABESBBXXX")
        # Fin de la frase anterior ("…A39000013. Vende PROMOCIONES…"), salvo iniciales ("J.P.").
        if palabra.endswith(".") and ini < fin and not re.fullmatch(r"(?:\w\.)+|\w{1,4}\.", palabra):
            break
        # Denominación en mayúsculas: una palabra en minúsculas/capitalizada no es parte de ella.
        if ini < fin and t[ini:fin].isupper() and not palabra.isupper():
            break
        ini = a
        pendientes = []
    return ini


def _entre_comillas(t: str, pos: int) -> bool:
    previo = t[max(0, pos - 80):pos]
    abre = max(previo.rfind(c) for c in "“«\"")
    return abre >= 0 and not any(c in previo[abre + 1:] for c in "”»\"")


def _forma_valida(t: str, m: re.Match) -> bool:
    """Las formas sin puntos ("SL", "SA") solo cuentan tras una denominación en mayúsculas."""
    f = m.group()
    if re.fullmatch(r"[A-Z]{2,3}", f):
        previo = t[max(0, m.start() - 40):m.start()]
        # En la misma línea: "CERTIFICACIÓN CATASTRAL\nSL GOBIERNO…" (OCR) no es una sociedad.
        return bool(re.search(r"[A-ZÁÉÍÓÚÑ0-9]{2,}[ \t]*,?[ \t]*$", previo))
    return True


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

    for m in _RE_RESIDENCIA_NOTARIO.finditer(t):
        a, b = recortar(t, m.start("v"), m.end("v"))
        res.append(Hallazgo("registro", a, b, "[RESIDENCIA NOTARIO]", " ".join(t[a:b].lower().split())))

    # Número del papel timbrado notarial: identifica la escritura.
    for m in re.finditer(r"\bserie\s+[A-Z]{1,3}\s*,?\s*(?:y\s+)?n[úu]meros?\s+(?P<v>\d{5,})", t, re.I):
        res.append(Hallazgo("registro", m.start("v"), m.end("v"), "[Nº PAPEL]", f"papel:{m.group('v')}"))

    for patron, etiqueta in ((_RE_IDUFIR, "[IDUFIR]"), (_RE_CSV, "[CSV {n}]"),
                             (_RE_REG_UNICO, "[Nº REGISTRO ÚNICO]"), (_RE_PROTOCOLO, "[Nº PROTOCOLO]"),
                             (_RE_PROTOCOLO_DESPUES, "[Nº PROTOCOLO]"), (_RE_HOJA, "[HOJA REGISTRAL]")):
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
    t = doc.texto
    res: list[Hallazgo] = []
    for m in _FORMA.finditer(t):
        if not _forma_valida(t, m):
            continue
        # Retroceder sobre la coma y espacios que separan nombre y forma.
        fin_nombre = m.start()
        while fin_nombre > 0 and t[fin_nombre - 1] in " ,\t\n":
            fin_nombre -= 1
        ini = _denominacion_antes(t, fin_nombre)
        nombre = t[ini:fin_nombre]
        if ini >= fin_nombre or sum(c.isalpha() for c in nombre) < 2:
            continue
        a, b = recortar(t, ini, m.end(), " \n,;:")
        res.append(_hallazgo_sociedad(t, a, b, nombre))
    for m in _RE_ENTRECOMILLADA.finditer(t):
        # "Nombre de la Sociedad SL", “NOMBRE” S.L., ““NOMBRE SL”: todo lo de dentro es la denominación
        # (también los conectores en minúscula) y se tapa con las comillas y la forma jurídica.
        nombre = " ".join(m.group("n").split()).strip(" ,")
        forma = _FORMA_FINAL.search(nombre)
        if forma is None and not m.group("f"):
            continue
        if forma is not None:
            nombre = nombre[:forma.start()].strip(" ,")
        if sum(c.isalpha() for c in nombre) < 2 or not nombre[:1].isupper():
            continue
        h = _hallazgo_sociedad(t, m.start(), m.end(), nombre)
        h.valor = " ".join((m.group("n") + (m.group("f") or "")).split())  # sin las comillas
        res.append(h)
    for m in _RE_BANCO.finditer(t):
        a, b = recortar(t, m.start("v"), m.end("v"), " \n,;:.")
        # Recortar palabras finales que no son del nombre ("el Banco Acreedor", "Banco X Que…").
        tokens = list(re.finditer(r"\S+", t[a:b]))
        # "BANCO EJEMPLO SA A00000000": el nombre acaba en la forma jurídica; un NIF no es parte de él.
        for k, tok in enumerate(tokens):
            if k and (_FORMA.fullmatch(tok.group()) or re.search(r"\d", tok.group())):
                tokens = tokens[:k + 1] if _FORMA.fullmatch(tok.group()) else tokens[:k]
                break
        # "BANCO EJEMPLO\nOficina CENTRO", "CAJA EJEMPLO Tipo": el nombre acaba antes.
        for k, tok in enumerate(tokens):
            if k and plegar(tok.group().strip(".,")).lower() in _NO_DENOMINACION - _CONECTORES_SOC - {"de", "del", "y", "e"}:
                tokens = tokens[:k]
                break
        while tokens and plegar(tokens[-1].group().strip(".,")).lower() in _NO_DENOMINACION:
            tokens.pop()
        if not tokens:
            continue
        b = a + tokens[-1].end()
        nombre = " ".join(t[a:b].split())
        if re.fullmatch(r"banco|caja|caixa|kutxa", plegar(nombre).lower()):
            continue  # "el Banco", sin denominación
        if _BANCOS_PUBLICOS.match(plegar(nombre)) or b <= a:
            continue
        res.append(_hallazgo_sociedad(t, a, b, t[a:b]))
    return res


# Denominación entre comillas, con la forma jurídica dentro o justo después de cerrarlas.
_FORMA_FINAL = re.compile(r",?\s*(?:S\.?\s?L\.?(?:\s?[UL]\.?)?|S\.?\s?A\.?(?:\s?U\.?)?|SLU|SAU|SLL|SCP|SRL|"
                          r"S\.?\s?COOP\.?|(?i:sociedad\s+(?:limitada|an[óo]nima))|"
                          r"(?i:limited|ltd|llc|inc|plc|gmbh|corp|corporation|b\.?v|n\.?v|ag|s\.?a\.?r\.?l|lda|s\.?p\.?a)\.?)$")
_RE_ENTRECOMILLADA = re.compile(
    r"[“«\"]+(?P<n>[A-ZÁÉÍÓÚÑÜÇ0-9](?:[^“”«»\"\n]|\n(?!\s*\n)){1,100}?)[”»\"]"
    r"(?P<f>[ \t]*,?[ \t]*(?:S\.\s?L\.(?:\s?U\.)?|S\.\s?A\.(?:\s?U\.)?|SLU|SAU|SL|SA|S\.?L\.?U?|S\.?A\.?U?)(?![\w]))?")


def _hallazgo_sociedad(t: str, a: int, b: int, nombre: str) -> Hallazgo:
    """La clave es el nombre sin forma jurídica: "Banco Santander, S.A." y "BANCO SANTANDER" se agrupan."""
    nucleo = " ".join(nombre.split())
    nucleo = _FORMA.sub("", nucleo).strip(" ,")
    clave = plegar(nucleo).lower()
    variantes = [nucleo] if len(nucleo.split()) >= 2 and nucleo != " ".join(t[a:b].split()) else []
    return Hallazgo("sociedades", a, b, "[SOCIEDAD {n}]", clave, variantes)
