"""Notario, comparecientes y otras personas citadas. Todas son [PERSONA n]; los documentos y
domicilios de cada compareciente se vinculan a él ([DNI PERSONA 1], [DOMICILIO PERSONA 1])."""
from __future__ import annotations

import re
import string

from ..documento import TextoDocumento, plegar
from ..entidades import Hallazgo
from .identificadores import compactar, tipo_documento
from .comun import NOMBRE, TRATAMIENTO, fin_de_frase, limpiar_nombre, recortar, tiene_contenido

_RE_PERSONA = re.compile(rf"\b{TRATAMIENTO}\s+(?P<n>{NOMBRE})")

_RE_NOTARIO = [
    # Ante mí, DON JUAN PÉREZ, Notario del Ilustre Colegio…
    re.compile(rf"\b(?i:ante\s+m[íi])\s*,?\s*(?:{TRATAMIENTO}\s+)?(?P<n>{NOMBRE})\s*,?\s+(?i:notari[oa])\b"),
    # el Notario Don X / la Notaria Doña X / Notario de Madrid, Don X
    re.compile(rf"\b(?i:notari[oa])(?:\s+de\s+[^,\n]{{2,40}})?\s*,?\s+{TRATAMIENTO}\s+(?P<n>{NOMBRE})"),
    # Yo, JUAN PÉREZ, Notario…
    re.compile(rf"\b(?i:yo)\s*,\s*(?:{TRATAMIENTO}\s+)?(?P<n>{NOMBRE})\s*,\s*(?i:notari[oa])\b"),
    # como sustituto de su compañero Don X / por imposibilidad de Don X
    re.compile(rf"\b(?i:sustituci[óo]n|sustitut[oa]|compañer[oa]|imposibilidad\s+accidental)\s+"
               rf"(?i:de\s+)?(?i:mi\s+|su\s+)?(?i:compañer[oa]\s+)?(?i:(?:el|la)\s+)?(?i:notari[oa]\s+)?"
               rf"{TRATAMIENTO}\s+(?P<n>{NOMBRE})"),
]

_RE_LADOS = re.compile(
    r"\b(?:de\s+una\s+parte|y\s*,?\s*de\s+otra(?:\s+parte)?|de\s+otra(?:\s+parte)?|"
    r"de\s+la\s+otra|y\s*,?\s*de\s+una\s+tercera(?:\s+parte)?|de\s+tercera\s+parte)\b",
    re.I)
_RE_CONYUGE = re.compile(r"(?:casad[oa][^.;]{0,90}?\bcon|c[óo]nyuge|espos[oa])\s*,?\s*$", re.I)
_RE_FIN_COMPARECEN = re.compile(r"\b(?:INTERVIENEN|INTERVIENE|EXPONEN|EXPONE|DICEN|OTORGAN)\b")
_RE_DNI_EN_PERSONA = re.compile(
    r"(?:D\.?\s?N\.?\s?I\.?|N\.?\s?I\.?\s?F\.?|N\.?\s?I\.?\s?E\.?|pasaporte|documento\s+nacional\s+de\s+identidad)"
    r"[^0-9A-Z]{0,25}?(?:n[úu]mero|n\.?\s?º|n\.?\s?o\.?)?\s*:?\s*"
    r"(?P<v>[XYZ]?\d{1,2}\.?\d{3}\.?\d{3}\s?-?\s?[A-Z]|[A-Z]{1,3}\d{5,9}[A-Z]?)", re.I)
_RE_DOMICILIO = re.compile(r"\bdomicilio(?!\s+habitual)(?:\s+(?:en|a\s+efectos\s+de\s+notificaciones\s+en))?\s+", re.I)
_RE_VECINO = re.compile(rf"\bvecin[oa]s?\s+de\s+(?P<v>[{string.ascii_uppercase}ÁÉÍÓÚÑ][^,;\n]{{1,40}}?)(?=\s*[,;]|\s+y\s)")

_TOKEN_VIA = r"[A-ZÁÉÍÓÚÑ][\\wÁÉÍÓÚÑáéíóúñ'’\\-]*(?:-\\s*\\n\\s*[\\wáéíóúñ]+)?"  # admite el corte "Garbe-\nrí"
_RE_VIA = re.compile(
    r"\b(?:[Cc]alle|CALLE|[Aa]venida|AVENIDA|[Aa]vda\.|AVDA\.|[Pp]laza|PLAZA|[Pp]aseo|PASEO|[Cc]amino|CAMINO|"
    r"[Cc]arretera|CARRETERA|[Rr]onda|RONDA|[Rr]ambla|RAMBLA|[Tt]raves[íi]a|TRAVES[ÍI]A|[Cc]arrer|CARRER|"
    r"[Pp]asseig|PASSEIG|[Uu]rbanizaci[óo]n|URBANIZACI[ÓO]N)\s+(?:(?:de|del|DE|DEL)(?:\s+(?:la|las|los|LA|LAS|LOS))?\s+)?"
    rf"{_TOKEN_VIA}(?:\s+(?:de\s+|del\s+|la\s+|las\s+|los\s+|y\s+|DE\s+|DEL\s+|Y\s+)?{_TOKEN_VIA}){{0,4}}"
    r"(?:\s*,?\s*(?:n[úu]mero|n\.?\s?º|n[úu]m\.|s/n)\s*\d*)?")
# "vecino de 03540 Alicante, avenida…": la vecindad con código postal o calle es un domicilio.
_RE_VECINO_DOMICILIO = re.compile(
    r"\bvecin[oa]s?\s+(?:de\s+)?(?=\d{5}|[^,;\n]{1,40},\s*(?i:calle|avenida|avda|plaza|paseo|camino|carrer|urbanizaci))")
# Colindantes: "LINDA … con la de Bautista Penalva", "con finca de Tomás Bellón".
_RE_COLINDANTE = re.compile(
    r"\bcon\s+(?:la|el|las|los|finca|casa|propiedad|parcela|solar|vivienda)(?:\s+(?:finca|casa|propiedad))?\s+de\s+"
    rf"(?:{TRATAMIENTO}\s+)?(?P<n>{NOMBRE})")

_CORTES_DOMICILIO = (r";|\n\n|,\s*(?:y\s+)?(?:provist|con\s+D\.?\s?N|con\s+N\.?\s?I|titular|con\s+(?i:permiso|tarjeta|pasaporte)|"
                     r"de\s+nacionalidad|nacid|con\s+documento)|"
                     # "… 1º 1ª y D.N.I. …", ", con CIF …", ", en adelante …", ", responde …", "-------"
                     r",?\s*y\s+(?:D\.?\s?N\.?\s?I|C\.?\s?I\.?\s?F|N\.?\s?I\.?\s?[FE])\b|"
                     r",\s*con\s+(?:C\.?\s?I\.?\s?F|N\.?\s?I\.?\s?F|el|la|los|las|arreglo|sujeci[oó]n)\b|"
                     r",\s*(?:en\s+adelante|responde|en\s+su\s+calidad|actuando|interviene|quien|el\s+cual|la\s+cual)\b|"
                     r"\s*-{4,}|"
                     r"\n(?=[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ./ ]{0,30}\s?:)|"  # la línea siguiente es otro "Rótulo: valor"
                     # rótulos que el OCR pega detrás de la dirección (Catastro, notas registrales)
                     r"\s+(?i:tel[ée]?f?(?:ono)?\.?\s*:?\s*\d|tlf|fax\b|titularidad|clase\s*:|apellidos|valor\s+catastral|"
                     r"superficie|nota\s+informativa|copia\s+simple)")
# Situación de la finca: además, la dirección del Catastro acaba en la provincia entre corchetes.
_CORTES_FINCA = r";|\n\n|(?<=\])\s|" + _CORTES_DOMICILIO.split("|", 2)[2]


# Cargos que preceden al nombre de administradores y representantes, a menudo sin "Don".
_RE_CARGO = re.compile(
    r"\b(?i:administrador(?:a|es)?|consejer[oa]s?|apoderad[oa]s?|representantes?|poderdantes?|"
    r"presidente|presidenta|secretari[oa]|liquidador(?:a|es)?|gerente|representad[oa]s?\s+por)"
    r"(?:\s+(?i:[úu]nic[oa]|solidari[oa]s?|mancomunad[oa]s?|delegad[oa]s?|legal(?:es)?|general(?:es)?|"
    r"voluntari[oa]s?))?"
    r"(?:\s+(?i:de\s+la\s+(?:misma|sociedad|entidad|compañ[íi]a|mercantil)|del\s+consejo\s+de\s+administraci[óo]n))?"
    r"(?:\s*[,:]\s*|\s+)(?:(?i:por)\s+)?(?:(?i:su\s+|el\s+|la\s+))?"
    rf"(?:{TRATAMIENTO}\s+)?(?P<n>{NOMBRE})")
# Palabras que delatan que lo capturado tras un cargo es una entidad y no una persona.
_NO_PERSONA = {"banco", "caja", "caixa", "sociedad", "mercantil", "entidad", "compania", "consejo",
               "datos", "generales", "adicionales", "situaciones", "especiales", "capital", "cargos",
               "administracion", "junta", "registro", "notario", "notaria", "ayuntamiento", "estado",
               "comunidad", "fundacion", "asociacion", "grupo", "credito", "financiera", "seguros",
               "unico", "unica", "solidario", "solidaria", "mancomunado", "mancomunada", "delegado",
               "delegada", "legal", "general", "administrador", "administradora", "apoderado", "apoderada",
               # Cargos públicos: "Secretario Autonómico de Industria"
               "autonomico", "autonomica", "industria", "comercio", "consumo", "economia", "hacienda",
               "justicia", "estado", "ministerio", "direccion", "gobierno", "tecnico", "tecnica"}
_RE_FORMA_DETRAS = re.compile(r"\s*,?\s*(?:S\.?\s?[LA]\b|S\.\s?[LA]\.|SOCIEDAD|Sociedad)")
_RE_Y = re.compile(r"\s+(?:y|e|i|Y|E|I)\s+")
_CONECTORES = {"de", "del", "la", "las", "los", "y", "i", "e"}


def _principales(fragmento: str) -> int:
    return sum(1 for t in fragmento.split() if t.lower() not in _CONECTORES)


def partir_nombres(texto: str, ini: int, fin: int) -> list[tuple[int, int]]:
    """'Antonio Rodríguez Palomo y Ana-María Juárez Gualda' son dos personas; 'Ramón y Cajal', una."""
    for m in _RE_Y.finditer(texto, ini, fin):
        izq, der = texto[ini:m.start()], texto[m.end():fin]
        if _principales(izq) >= 2 and _principales(der) >= 2:
            return [(ini, m.start())] + partir_nombres(texto, m.end(), fin)
    return [(ini, fin)]


def _nombre_valido(texto: str) -> bool:
    letras = [c for c in texto if c.isalpha()]
    return len(letras) >= 3


def _variantes(nombre: str) -> list[str]:
    """Formas abreviadas con las que se suele volver a citar a una persona."""
    tokens = nombre.split()
    principales = [t for t in tokens if t.lower() not in {"de", "del", "la", "las", "los", "y", "i"}]
    vars_: list[str] = []
    if len(principales) >= 3:
        # Apellidos: desde el segundo token principal hasta el final.
        idx = tokens.index(principales[1])
        vars_.append(" ".join(tokens[idx:]))
        # Nombre + primer apellido.
        idx2 = tokens.index(principales[2])
        vars_.append(" ".join(tokens[:idx2]))
    return vars_


def detectar_notario(doc: TextoDocumento) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for patron in _RE_NOTARIO:
        for m in patron.finditer(doc.texto):
            ini, fin = limpiar_nombre(doc.texto, m.start("n"), m.end("n"))
            if fin <= ini or not _nombre_valido(doc.texto[ini:fin]):
                continue
            valor = doc.texto[ini:fin]
            res.append(Hallazgo("notario", ini, fin, "[NOTARIO {n}]", plegar(" ".join(valor.split())),
                                _variantes(" ".join(valor.split()))))
    return res


def detectar_personas(doc: TextoDocumento, excluir: set[str], cargos: bool = True) -> list[Hallazgo]:
    """`excluir`: claves plegadas de nombres ya identificados (p. ej. el notario).
    `cargos`: buscar también nombres tras «administrador», «representante»… (no en los informes,
    donde esas palabras son rótulos de tabla: «Representante, Titular Real: …»)."""
    texto = doc.texto
    res: list[Hallazgo] = []
    vistos: set[str] = set(excluir)

    m_ini = re.search(r"\bCOMPARECE(?:N)?\b", texto) or re.search(r"\bcomparece(?:n)?\b", texto, re.I)
    if m_ini:
        m_fin = _RE_FIN_COMPARECEN.search(texto, m_ini.end())
        seg_ini, seg_fin = m_ini.end(), (m_fin.start() if m_fin else min(len(texto), m_ini.end() + 4000))
        res.extend(_comparecientes(doc, seg_ini, seg_fin, vistos))

    # Resto de personas con tratamiento (Don/Doña…) en todo el documento, y
    # administradores y representantes, que a menudo se citan sin tratamiento.
    candidatos = [(m, False) for m in _RE_PERSONA.finditer(texto)]
    if cargos:
        candidatos += [(m, True) for m in _RE_CARGO.finditer(texto)]
        candidatos += [(m, True) for m in _RE_COLINDANTE.finditer(texto)]
    for m, por_cargo in sorted(candidatos, key=lambda c: c[0].start("n")):
        ini, fin = limpiar_nombre(texto, m.start("n"), m.end("n"))
        if fin <= ini or not _nombre_valido(texto[ini:fin]):
            continue
        if por_cargo and not _parece_persona(texto, ini, fin):
            continue
        for a, b in partir_nombres(texto, ini, fin):
            valor = " ".join(texto[a:b].split())
            clave = plegar(valor)
            if clave in vistos or not _nombre_valido(valor):
                continue
            vistos.add(clave)
            vistos.update(plegar(v) for v in _variantes(valor))
            res.append(Hallazgo("personas", a, b, "[PERSONA {n}]", clave, _variantes(valor)))
    return res


def _parece_persona(texto: str, ini: int, fin: int) -> bool:
    """Tras un cargo sin "Don" exigimos nombre y apellido y que no sea una entidad."""
    tokens = [plegar(t.strip(".,")) for t in texto[ini:fin].split()]
    if _principales(texto[ini:fin]) < 2 or any(t in _NO_PERSONA for t in tokens):
        return False
    return not _RE_FORMA_DETRAS.match(texto, fin)


def _comparecientes(doc: TextoDocumento, seg_ini: int, seg_fin: int, vistos: set[str]) -> list[Hallazgo]:
    texto = doc.texto
    res: list[Hallazgo] = []
    cortes = [m.start() for m in _RE_LADOS.finditer(texto, seg_ini, seg_fin)]
    if not cortes or cortes[0] > seg_ini + 300:
        cortes.insert(0, seg_ini)
    limites = list(zip(cortes, cortes[1:] + [seg_fin]))

    for lado_ini, lado_fin in limites:
        personas = []
        for m in _RE_PERSONA.finditer(texto, lado_ini, lado_fin):
            ini, fin = limpiar_nombre(texto, m.start("n"), m.end("n"))
            if fin <= ini or not _nombre_valido(texto[ini:fin]):
                continue
            conyuge = bool(_RE_CONYUGE.search(texto[max(lado_ini, m.start() - 120):m.start()]))
            for a, b in partir_nombres(texto, ini, fin):
                personas.append((a, b, conyuge, m.start() if a == ini else a))
        partes = [p for p in personas if not p[2]]
        if not partes:
            continue
        for i, (ini, fin, conyuge, pos) in enumerate(personas):
            valor = " ".join(texto[ini:fin].split())
            clave = plegar(valor)
            if clave in vistos:
                continue
            vistos.add(clave)
            if conyuge:
                res.append(Hallazgo("personas", ini, fin, "[PERSONA {n}]", clave, _variantes(valor)))
                continue
            res.append(Hallazgo("personas", ini, fin, "[PERSONA {n}]", clave, _variantes(valor)))

            vistos.update(plegar(v) for v in _variantes(valor))
            # Datos de esta persona hasta la siguiente parte (los cónyuges no cortan).
            sig = next((p[3] for p in personas[i + 1:] if not p[2]), lado_fin)
            res.extend(_datos_de_persona(doc, fin, sig, clave))
    return res


def _datos_de_persona(doc: TextoDocumento, ini: int, fin: int, persona: str) -> list[Hallazgo]:
    """DNI y domicilio que siguen a un compareciente: se etiquetan con su número de persona."""
    texto = doc.texto
    res: list[Hallazgo] = []
    for m in _RE_DNI_EN_PERSONA.finditer(texto, ini, fin):
        v = m.group("v")
        clave = compactar(v)
        tipo = "PASAPORTE" if re.match(r"[A-Z]{2}", clave) else tipo_documento(clave)
        res.append(Hallazgo("documentos", m.start("v"), m.end("v"), f"[{tipo} {{persona}}]", clave,
                            persona=persona))
    for m in _RE_DOMICILIO.finditer(texto, ini, fin):
        f = fin_de_frase(texto, m.end(), 160, _CORTES_DOMICILIO)
        a, b = recortar(texto, m.end(), min(f, fin))
        x = inicio_domicilio(texto, a, b)
        if x is None:
            continue
        a, b = recortar(texto, x, b)
        if b - a >= 3 and tiene_contenido(texto[a:b]):
            res.append(Hallazgo("domicilios", a, b, "[DOMICILIO {persona}]",
                                plegar(" ".join(texto[a:b].split())), persona=persona))
    return res


# Lo que va entre "domicilio" y la dirección: "social en", "a estos efectos en", "en España a efectos de
# notificaciones:", "Social :", "de pago", "de la parte deudora…, el de".
_PREFIJO_DOMICILIO = re.compile(
    r"(?i)(?:de\s+la\s+parte\b[^;]{0,160}?\bel\s+de\s+|de\s+pago\s+)?"
    r"(?:(?:social|profesional|fiscal|habitual|especial)\s*:?\s+)?"
    r"(?:(?:en\s+)?España\s+(?=a\s))?"
    r"(?:a\s+(?:estos\s+|los\s+)?efectos(?:\s+de\s+(?:notificaci[oó]n(?:es)?|requerimientos)"
    r"(?:\s+y\s+(?:notificaci[oó]n(?:es)?|requerimientos))?)?(?:\s+en\s+España)?\s*[:,]?\s*)?"
    r"(?:en\s+)?")


def inicio_domicilio(texto: str, a: int, b: int) -> int | None:
    """Dónde empieza la dirección dentro de lo capturado tras "domicilio"; None si no es una dirección
    ("domicilio social al actual en virtud de escritura…")."""
    if re.match(r"(?i)fiscal\b(?!\s*(?:en\b|:))", texto[a:b]):
        return None  # "Domicilio fiscal" como rótulo de la tabla de titulares del Catastro
    m = _PREFIJO_DOMICILIO.match(texto, a, b)
    ini = m.end() if m else a
    if re.match(r"(?i)(?:al\s+)?actual\b", texto[ini:b]):
        return None
    return ini


def detectar_domicilios(doc: TextoDocumento) -> list[Hallazgo]:
    texto = doc.texto
    res: list[Hallazgo] = []
    for m in _RE_DOMICILIO.finditer(texto):
        f = fin_de_frase(texto, m.end(), 160, _CORTES_DOMICILIO)
        a, b = recortar(texto, m.end(), f)
        ini = inicio_domicilio(texto, a, b)
        if ini is None:
            continue
        a, b = recortar(texto, ini, b)
        frag = texto[a:b]
        # "su domicilio habitual" y similares no son direcciones.
        if b - a < 4 or not tiene_contenido(frag) or not re.search(r"\d|calle|c/|avda|avenida|plaza|paseo|carrer|pla[çc]a|passeig|camino|ronda|urbanizaci",
                                      plegar(frag)):
            continue
        res.append(Hallazgo("domicilios", a, b, "[DOMICILIO {n}]", plegar(" ".join(frag.split()))))
    for m in _RE_VECINO.finditer(texto):
        a, b = recortar(texto, m.start("v"), m.end("v"))
        if b > a:
            res.append(Hallazgo("domicilios", a, b, "[MUNICIPIO {n}]", plegar(texto[a:b])))
    # Situación de la finca.
    for m in re.finditer(r"\b(?:sita|situada|radicada|ubicada|sito|situado|ubicaci[óo]n\s+es)\s+en\s+(?:la\s+|el\s+)?|"
                         r"\blocalizaci[óo]n\s*:[\s\-]*(?=\S*\s*[A-ZÁÉÍÓÚÑ])", texto, re.I):
        f = fin_de_frase(texto, m.end(), 200, _CORTES_FINCA)
        a, b = recortar(texto, m.end(), f)
        if re.match(r"España\b", texto[a:b]):
            continue  # "sita en España supera el importe…"
        if b - a >= 4 and tiene_contenido(texto[a:b]):
            res.append(Hallazgo("domicilios", a, b, "[DIRECCIÓN FINCA {n}]",
                                plegar(" ".join(texto[a:b].split()))))
    for m in _RE_VECINO_DOMICILIO.finditer(texto):
        f = fin_de_frase(texto, m.end(), 160, _CORTES_DOMICILIO)
        a, b = recortar(texto, m.end(), f)
        if b - a >= 4 and tiene_contenido(texto[a:b]):
            res.append(Hallazgo("domicilios", a, b, "[DOMICILIO {n}]", plegar(" ".join(texto[a:b].split()))))
    # Cualquier "Calle/Avenida/Plaza… Nombre, número N" aunque no lo anuncie ninguna fórmula.
    for m in _RE_VIA.finditer(texto):
        f = fin_de_frase(texto, m.end(), 120, _CORTES_DOMICILIO)
        a, b = recortar(texto, m.start(), f)
        if b > a and tiene_contenido(texto[a:b]):
            res.append(Hallazgo("domicilios", a, b, "[DIRECCIÓN {n}]", plegar(" ".join(texto[a:b].split()))))
    return res
