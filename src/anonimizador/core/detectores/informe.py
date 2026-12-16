"""Informes del OCP («Comunicación de operativa»): tablas de intervinientes, relación de
documentos, expedientes relacionados… Los nombres no llevan «Don» ni fórmulas notariales:
se reconocen por su posición (celdas, «para X (», «a través de X, con NIF»), por ir en
mayúsculas, por empezar por un nombre de pila o por la forma de sociedad."""
from __future__ import annotations

import re

from ..documento import TextoDocumento, plegar
from ..entidades import Hallazgo
from .comun import MAY, MIN, NOMBRE, limpiar_nombre, recortar
from .identificadores import cif_valido, compactar, dni_valido
from .listas import LUGARES, NOMBRES_PILA
from .registro import _FORMA, _NO_DENOMINACION


# Nombre en una sola línea: lo que sigue en la línea de abajo se decide por la columna (x).
NOMBRE_L = NOMBRE.replace(r"\s+", r"[ \t]+")


def es_informe(doc: TextoDocumento) -> bool:
    pl = doc.plegado
    return "comunicacion de operativa" in pl or (
        "organo centralizado de prevencion" in pl and "intervinientes" in pl)


# --- Tokens ----------------------------------------------------------------------------------
# Palabra en mayúsculas ("BETANCOURT", "FERNANDEZ-RUBIES", "(EUROPE)"); admite alguna cifra.
_MAYUS = rf"(?<![\w(])(?:[{MAY}][{MAY}0-9'’&.\-]*[{MAY}0-9.]|\([{MAY}]{{2,}}\))(?![\w])"
_SEP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"  # obligatorio: sin él el patrón retrocede sin fin
# En mayúsculas no se cruza de línea: en las tablas, la línea siguiente suele ser otra fila.
_RE_SEQ_MAYUS = re.compile(rf"{_MAYUS}(?:[ \t]+(?:(?:DE|DEL|DE LA|Y|&)[ \t]+)?{_MAYUS})*")
# Palabra con mayúscula inicial (o toda en mayúsculas) para nombres en el texto corrido.
_CAP = rf"(?:[{MAY}][{MIN}'’]+(?:-[{MAY}]?[{MIN}'’]+)*|[{MAY}]{{2,}}(?:-[{MAY}]+)*(?![\w]))"
_RE_SEQ_CAP = re.compile(rf"(?<![\w\-]){_CAP}(?:{_SEP}(?:(?:de|del|de la|y|&)[ \t]+)?{_CAP}(?![\w]))*")

# Palabras que delatan una empresa (además de S.A., S.L.…).
_EMPRESA = {
    "corp", "corporation", "corporacion", "inc", "incorporated", "ltd", "limited", "llc", "llp", "plc",
    "gmbh", "ag", "se", "sarl", "sas", "bv", "nv", "spa", "srl", "sa", "sl", "slu", "sau", "co",
    "group", "grupo", "bank", "banque", "banco", "banca", "credit", "credito", "capital", "holding",
    "holdings", "investments", "investment", "investor", "investors", "inversiones", "partners",
    "developments", "development", "energy", "financial", "finance", "logistics", "trust", "fund",
    "funds", "fondo", "ventures", "management", "asset", "assets", "global", "international",
    "industries", "properties", "securities", "services", "solutions", "technologies", "consulting",
    "advisors", "equity", "enterprises", "trading", "resources", "foundation",
    "inmobiliaria", "promociones", "construcciones", "patrimonial",
}
# Instituciones y rótulos del propio informe: no son datos de las partes.
_INSTITUCIONES = [
    "organo centralizado de prevencion", "consejo general del notariado", "banco de espana", "sepblac",
    "comunicacion de operativa", "policia nacional", "guardia civil", "agencia tributaria",
    "agencia estatal de administracion tributaria", "registro mercantil", "registro de la propiedad",
    "juzgado", "tribunal", "audiencia", "fiscalia", "ministerio", "banco central europeo", "bdinforma",
    "bd informa", "wikipedia", "unidad de inteligencia financiera", "comision de prevencion",
    "area de gestion", "firma autorizada",
]
_PALABRAS_RESERVADAS = {
    "comunicacion", "operativa", "organo", "centralizado", "prevencion", "blanqueo", "notariado", "sepblac",
    "ocp", "cif", "nif", "nie", "dni", "ctl", "iui", "ovc", "pdf", "xlsx", "txt", "anexo", "pagina",
    "expediente", "expedientes", "protocolo", "notario", "notaria", "intervinientes", "tipo", "doc",
    "persona", "personas", "relacionada", "relacionadas", "resumen", "motivo", "fecha", "referencia",
    "documento", "nombre", "descripcion", "pasaporte",
}
# Tipos de interviniente: rótulos de la columna «Tipo», nunca nombres.
_TIPOS = {"transmitente", "adquirente", "socios", "socio", "sociedad", "acreedor", "deudor", "acreditado",
          "prestamista", "prestatario", "vendedor", "comprador", "representante", "apoderado",
          "administrador", "titular", "real", "fiador", "avalista", "donante", "donatario", "otros"}
_CONECTORES = {"de", "del", "la", "las", "los", "y", "&", "e", "i"}


def _tokens(valor: str) -> list[str]:
    return [t for t in plegar(" ".join(valor.split())).replace("-", " ").split() if t not in _CONECTORES]


def _normal(valor: str) -> str:
    """Una sola línea y sin el corte de guion: "Martínez-\nGil" → "Martínez-Gil"."""
    return re.sub(r"-\s+(?=\w)", "-", " ".join(valor.split()))


def _es_empresa(valor: str) -> bool:
    toks = [t.strip(".,()") for t in plegar(valor).split()]
    return any(t in _EMPRESA for t in toks) or bool(_FORMA.search(valor))


def _es_institucion(valor: str) -> bool:
    pl = plegar(" ".join(valor.split()))
    return any(pl.startswith(i) or f" {i}" in pl for i in _INSTITUCIONES)


def _clave_sociedad(valor: str) -> str:
    """"IPC INVESTMENTS CORP", "IPC Investments Corporation" e "IPC INVESTMENTS" → "ipc investments"."""
    nucleo = _FORMA.sub("", " ".join(valor.split())).strip(" ,")
    toks = plegar(nucleo).replace(",", " ").split()
    formas = {"corp", "corporation", "inc", "incorporated", "ltd", "limited", "llc", "llp", "plc", "gmbh",
              "ag", "se", "sarl", "sas", "bv", "nv", "spa", "srl", "co", "(europe)"}
    while len(toks) > 1 and toks[-1].strip(".") in formas:
        toks.pop()
    return " ".join(toks)


# --- Geometría: columnas de las tablas -------------------------------------------------------
def _glifo(doc: TextoDocumento, i: int):
    return doc.glifos[i] if 0 <= i < len(doc.glifos) else None


def _hueco(doc: TextoDocumento, i: int, j: int) -> bool:
    """¿Hay un salto de columna entre el carácter i y el j (misma línea, mucho espacio)?"""
    gi, gj = _glifo(doc, i), _glifo(doc, j)
    if gi is None or gj is None or gi.pagina != gj.pagina or abs(gi.base - gj.base) > 0.3 * gi.tam:
        return False
    return gj.x0 - gi.x1 > 0.9 * max(gi.tam, gj.tam)


def _segmentos(doc: TextoDocumento, a: int, b: int) -> list[tuple[int, int]]:
    """Parte [a, b) en los saltos de columna y de línea."""
    t = doc.texto
    trozos, ini = [], a
    for m in re.finditer(r"\s+", t[a:b]):
        x, y = a + m.start(), a + m.end()
        if "\n" in m.group() or _hueco(doc, x - 1, y):
            trozos.append((ini, x))
            ini = y
    trozos.append((ini, b))
    return [(x, y) for x, y in trozos if y > x]


def _inicio_celda(doc: TextoDocumento, a: int) -> int:
    """Posición donde empieza la celda (columna) que contiene el carácter `a`."""
    t = doc.texto
    i = a
    while i > 0 and t[i - 1] != "\n":
        if t[i - 1] in " \t":
            j = i - 1
            while j > 0 and t[j - 1] in " \t":
                j -= 1
            if j == 0 or t[j - 1] == "\n" or _hueco(doc, j - 1, i):
                return i
            i = j
            continue
        i -= 1
    return i


def _fin_de_celda(doc: TextoDocumento, b: int) -> bool:
    t = doc.texto
    j = b
    while j < len(t) and t[j] in " \t":
        j += 1
    return j >= len(t) or t[j] == "\n" or _hueco(doc, b - 1, j)


_RE_TROZO_MAYUS = re.compile(rf"{_MAYUS}(?:[ \t]+(?:(?:DE|DEL|DE LA|Y|&)[ \t]+)?{_MAYUS})*")
_RE_TROZO_CAP = re.compile(rf"{_CAP}(?:[ \t]+(?:(?:de|del|de la|y)[ \t]+)?{_CAP}(?![\w]))*")


def _continuacion(doc: TextoDocumento, a: int, b: int) -> tuple[int, int] | None:
    """Un nombre largo sigue en la línea de abajo (o dos más abajo) de su misma celda:
    "LEOPOLDO ALEJANDRO BETANCOURT\n…otras columnas…\nLÓPEZ (". Se reconoce por la x."""
    t = doc.texto
    if not _fin_de_celda(doc, b):
        return None
    celda = _inicio_celda(doc, a)
    g0 = _glifo(doc, celda)
    fin_celda = _ultimo_glifo(doc, celda, b)
    if g0 is None or fin_celda is None:
        return None
    centro0 = (g0.x0 + fin_celda.x1) / 2
    mayus = t[a:b].upper() == t[a:b]
    patron = _RE_TROZO_MAYUS if mayus else _RE_TROZO_CAP
    pos = t.find("\n", b)
    for _ in range(2):
        if pos < 0:
            return None
        fin_l = t.find("\n", pos + 1)
        fin_l = len(t) if fin_l < 0 else fin_l
        for x, y in _segmentos(doc, pos + 1, fin_l):
            g, gf = _glifo(doc, x), _ultimo_glifo(doc, x, y)
            if g is None or gf is None or g.pagina != g0.pagina:
                continue
            # Misma columna: alineada a la izquierda o centrada (celdas centradas).
            if abs(g.x0 - g0.x0) > 2.5 and abs((g.x0 + gf.x1) / 2 - centro0) > 3:
                continue
            m = patron.match(t, x, y)
            if not m or _fila_nueva(doc, pos + 1, fin_l, x):
                return None
            # Si la primera palabra cabía en la línea de arriba, no es continuación (otra fila).
            # (Solo en minúsculas: los nombres en mayúsculas de las tablas ya se separan por filas.)
            if not mayus and not t[a:b].endswith("-") and _en_tabla(doc, a, pos + 1, fin_l) \
                    and _cabia(doc, celda, b, x):
                return None
            c, d = recortar(t, m.start(), m.end(), " \t")
            c, d = _quitar_extremos(t, c, d)
            if not mayus:
                c, d = _sin_plaza(t, c, d)
            return (c, d) if d > c else None
        pos = fin_l
    return None


_ANCHOS: dict[tuple[int, int], float] = {}  # (página, x de la columna) → borde derecho visto


def _ultimo_glifo(doc: TextoDocumento, a: int, b: int):
    for i in range(b - 1, a - 1, -1):
        g = _glifo(doc, i)
        if g is not None and not doc.texto[i].isspace():
            return g
    return None


def _borde_derecho(doc: TextoDocumento, pagina: int, x0: float) -> float:
    """El mayor x1 de los trozos de texto que empiezan en esa columna de la página."""
    clave = (pagina, round(x0))
    if clave not in _ANCHOS:
        borde = 0.0
        t = doc.texto
        for m in re.finditer(r"[^\n]+", t):
            g = _glifo(doc, m.start())
            if g is None or g.pagina != pagina:
                continue
            for x, y in _segmentos(doc, m.start(), m.end()):
                gx, gy = _glifo(doc, x), _ultimo_glifo(doc, x, y)
                if gx is not None and gy is not None and abs(gx.x0 - x0) <= 2.5:
                    borde = max(borde, gy.x1)
        _ANCHOS[clave] = borde
    return _ANCHOS[clave]


def _cabia(doc: TextoDocumento, celda: int, b: int, x: int) -> bool:
    """¿La primera palabra de la línea siguiente (en `x`) habría cabido tras `b`?"""
    g0, gb = _glifo(doc, celda), _ultimo_glifo(doc, celda, b)
    m = re.match(r"\S+", doc.texto[x:])
    if g0 is None or gb is None or not m:
        return False
    gi, gf = _glifo(doc, x), _ultimo_glifo(doc, x, x + m.end())
    if gi is None or gf is None:
        return False
    ancho = gf.x1 - gi.x0 + 0.3 * gb.tam
    return gb.x1 + ancho < _borde_derecho(doc, g0.pagina, g0.x0) - 1


def _en_tabla(doc: TextoDocumento, a: int, ini: int, fin: int) -> bool:
    """La línea del nombre o la siguiente tienen varias columnas (no es texto corrido)."""
    t = doc.texto
    ini_a = t.rfind("\n", 0, a) + 1
    fin_a = t.find("\n", a)
    fin_a = len(t) if fin_a < 0 else fin_a
    return len(_segmentos(doc, ini_a, fin_a)) > 1 or len(_segmentos(doc, ini, fin)) > 1


def _fila_nueva(doc: TextoDocumento, ini: int, fin: int, x_propia: int) -> bool:
    """La línea es otra fila de la tabla (lleva el tipo de interviniente en otra columna)."""
    t = doc.texto
    for x, y in _segmentos(doc, ini, fin):
        if x == x_propia:
            continue
        primera = plegar(t[x:y].split()[0].strip(".,:;()")).lower() if t[x:y].split() else ""
        if primera.split("/")[0] in _TIPOS or primera == "acciones":
            return True
    return False


class _Registro:
    """Personas y sociedades halladas: une las formas cortas a la completa ("Alejandro
    Betancourt" → "LEOPOLDO ALEJANDRO BETANCOURT LÓPEZ")."""

    def __init__(self, doc: TextoDocumento) -> None:
        self.doc = doc
        self.res: list[Hallazgo] = []
        self.personas: dict[str, tuple[str, str, set[str]]] = {}  # clave -> (categoría, valor, tokens)
        self.ocupado: list[tuple[int, int]] = []

    def libre(self, a: int, b: int) -> bool:
        return not any(a < y and x < b for x, y in self.ocupado)

    def conocida(self, valor: str) -> tuple[str, str, str] | None:
        toks = set(_tokens(valor))
        if not toks:
            return None
        clave = plegar(_normal(valor))
        if clave in self.personas:
            cat, v, _ = self.personas[clave]
            return cat, clave, v
        for clave, (cat, v, tk) in self.personas.items():
            # Subconjunto con al menos un apellido (no solo nombres de pila).
            if toks <= tk and toks - NOMBRES_PILA:
                return cat, clave, v
        return None

    def _tramos(self, a: int, b: int) -> tuple[list[tuple[int, int]], str]:
        t = self.doc.texto
        tramos = [(a, b)]
        for _ in range(2):  # "Notario_Pedro / Antonio Mateos / Salgado.txt"
            sig = _continuacion(self.doc, *tramos[-1])
            if sig is None or not self.libre(*sig) or sig in tramos:
                break
            tramos.append(sig)
        valor = ""
        for x, y in tramos:
            valor += ("" if not valor or valor.endswith("-") else " ") + t[x:y]
        return tramos, _normal(valor)

    def persona(self, a: int, b: int, categoria: str = "personas") -> None:
        t = self.doc.texto
        a, b = recortar(t, a, b, " \n\t,.;:(")
        if b <= a or not self.libre(a, b):
            return
        tramos, valor = self._tramos(a, b)
        previa = self.conocida(valor)
        if previa is not None:
            cat, clave, completo = previa
            et = "[NOTARIO {n}]" if cat == "notario" else "[PERSONA {n}]"
            for x, y in tramos:
                self.res.append(Hallazgo(cat, x, y, et, clave, valor=completo, propagar=False))
        else:
            clave = plegar(valor)
            self.personas[clave] = (categoria, valor, set(_tokens(valor)))
            et = "[NOTARIO {n}]" if categoria == "notario" else "[PERSONA {n}]"
            for k, (x, y) in enumerate(tramos):
                self.res.append(Hallazgo(categoria, x, y, et, clave, _variantes_guion(valor) if k == 0 else [],
                                         valor=valor, propagar=k == 0))
        self.ocupado.extend(tramos)

    def sociedad(self, a: int, b: int) -> None:
        t = self.doc.texto
        a, b = recortar(t, a, b, " \n\t,.;:-")
        if b <= a or not self.libre(a, b):
            return
        tramos, valor = self._tramos(a, b)
        clave = _clave_sociedad(valor)
        if len(clave) < 3:
            return
        for k, (x, y) in enumerate(tramos):
            self.res.append(Hallazgo("sociedades", x, y, "[SOCIEDAD {n}]", clave,
                                     _variantes_guion(valor) if k == 0 else [], valor=valor, propagar=k == 0))
        self.ocupado.extend(tramos)


def _variantes_guion(valor: str) -> list[str]:
    """El nombre también aparece partido a final de línea por el guion ("Martínez-\nGil")."""
    return [valor.replace("-", "- ")] if "-" in valor else []


def _quitar_extremos(t: str, a: int, b: int) -> tuple[int, int]:
    """Quita palabras de cabecera o de tipo al principio/fin de una secuencia ("Socios IPC…")."""
    while True:
        palabras = list(re.finditer(r"\S+", t[a:b]))
        if not palabras:
            return a, a
        pri, ult = palabras[0], palabras[-1]
        lp = plegar(pri.group().strip(".,:;()")).lower()
        lu = plegar(ult.group().strip(".,:;()")).lower()
        if lp in _NO_DENOMINACION or lp in _TIPOS or lp in _PALABRAS_RESERVADAS or lp in _CONECTORES \
                or _es_codigo(pri.group()):
            a = a + (palabras[1].start() if len(palabras) > 1 else len(t[a:b]))
            continue
        if lu in _CONECTORES or lu in _TIPOS or lu in _PALABRAS_RESERVADAS or _es_codigo(ult.group()):
            b = a + (palabras[-2].end() if len(palabras) > 1 else 0)
            continue
        return a, b


def _es_codigo(palabra: str) -> bool:
    """"D01018090443", "F19otros1.pdf": códigos, no nombres."""
    return sum(c.isdigit() for c in palabra) >= max(1, sum(c.isalpha() for c in palabra) - 1)


# --- Patrones de posición ---------------------------------------------------------------------
_NOMBRE_LIBRE = rf"(?:{NOMBRE_L}|[{MAY}][{MAY}0-9'’&.\-]+(?:[ \t]+[{MAY}0-9(][{MAY}0-9'’&.()\-]*)*)"
_RE_RANURAS = [
    # Celda «Persona(s) relacionada(s)»: "- Representante: NOMBRE (DNI)", "- Titular Real: NOMBRE"
    re.compile(rf"(?m)^[^\n]*?(?<![\w])-[ \t]*[^:\n\-]{{0,60}}:[ \t]*(?P<n>{_NOMBRE_LIBRE})"),
    # "BDInforma para NOMBRE (", "Informe de actividad para NOMBRE (", "Datos OVC para NOMBRE ("
    re.compile(rf"\bpara[ \t]+(?P<n>{_NOMBRE_LIBRE})"),
    # "Relacionado a través de NOMBRE, con NIF"
    re.compile(rf"\ba\s+trav[ée]s\s+de\s+(?P<n>{_NOMBRE_LIBRE})\s*,\s*con\b"),
    # "Histórico de titulares reales_V2 de NOMBRE con"
    re.compile(rf"\btitulares\s+reales\S*\s+de[ \t]+(?P<n>{_NOMBRE_LIBRE})"),
    # "su socio Pedro…", "el abogado Juan…", "su mujer Lourdes…"
    re.compile(rf"\b(?i:abogad[oa]|socio|socia|c[óo]nyuge|espos[oa]|marido|mujer|hij[oa]|herman[oa]|"
               rf"padre|madre|empresari[oa]|directiv[oa]|testaferro)\s+(?P<n>{NOMBRE_L})"),
]

_RE_NOTARIO = [
    re.compile(rf"\bdel[ \t]+(?i:notari[oa])[ \t]+(?P<n>{NOMBRE_L})"),
    re.compile(rf"\bD/\.?[ \t]?D(?:ña|ÑA)\.?(?:[ \t]+(?P<n>{NOMBRE_L}))?"),
    re.compile(rf"\b(?i:notari[oa])_(?P<n>{NOMBRE_L})"),
]
# Lista inicial: "1. 12345678Z José Luis Martínez-Gil Vich"
_RE_LISTA_NOTARIOS = re.compile(rf"(?m)^[ \t]*\d+\.[ \t]+(?:\S+[ \t]+)??(?P<n>{NOMBRE_L})[ \t]*$")


def _notarios(doc: TextoDocumento, reg: _Registro) -> None:
    t = doc.texto
    m = re.search(r"\bsiguientes\s+notari[oa]s\s*:", t, re.I)
    if m:
        fin = re.search(r"\n\s*(?!\d+\.)[^\n]*\n", t[m.end():])
        tope = m.end() + 1500
        for ml in _RE_LISTA_NOTARIOS.finditer(t, m.end(), tope):
            if t[m.end():ml.start()].strip() and not re.fullmatch(r"(?:\s*\d+\.[^\n]*)*\s*", t[m.end():ml.start()]):
                break
            a, b = limpiar_nombre(t, ml.start("n"), ml.end("n"))
            if len(_tokens(t[a:b])) >= 2:
                reg.persona(a, b, "notario")
        del fin
    for patron in _RE_NOTARIO:
        for m in patron.finditer(t):
            if m.group("n") is None:  # "D/.Dña" a final de línea: el nombre sigue más abajo
                sig = _continuacion(doc, m.start(), m.end())
                if sig is None:
                    continue
                a, b = sig
            else:
                a, b = limpiar_nombre(t, m.start("n"), m.end("n"))
            # "D/.Dña NOMBRE de Madrid de": la plaza del notario no es parte del nombre.
            if patron is _RE_NOTARIO[1]:
                a, b = _sin_plaza(t, a, b)
            valor = _normal(t[a:b])
            if len(_tokens(valor)) < 1:
                continue
            tramos, completo = reg._tramos(a, b)
            if reg.conocida(completo) is not None:
                reg.persona(a, b, "notario")
                continue
            # Nombre del archivo truncado: "Notario_Ignacio Gil-Antuñano Vizcaín.txt"
            pl = plegar(completo)
            for clave, (cat, v, _) in reg.personas.items():
                if cat == "notario" and clave.startswith(pl) and len(pl) >= 0.7 * len(clave):
                    for x, y in tramos:
                        reg.res.append(Hallazgo("notario", x, y, "[NOTARIO {n}]", clave, valor=v, propagar=False))
                    reg.ocupado.extend(tramos)
                    break
            else:
                if len(_tokens(completo)) >= 2:
                    reg.persona(a, b, "notario")


def _sin_plaza(t: str, a: int, b: int) -> tuple[int, int]:
    """Quita un "de Madrid" final (la plaza del notario, el lugar)."""
    corte = re.search(r"[ \t]+de[ \t]+(\S+)$", t[a:b])
    if corte and (plegar(corte.group(1)).lower() in LUGARES or corte.group(1)[:1].isupper()):
        return a, a + corte.start()
    return a, b


def _secuencia(t: str, a: int, b: int, reg: _Registro, por_posicion: bool) -> None:
    """Clasifica una secuencia de palabras con mayúscula: sociedad, persona o nada."""
    a, b = _quitar_extremos(t, a, b)
    if b <= a or not reg.libre(a, b):
        return
    valor = reg._tramos(a, b)[1]
    toks = _tokens(valor)
    letras = sum(c.isalpha() for c in valor)
    if letras < 4 or _es_institucion(valor) or any(tk in _PALABRAS_RESERVADAS for tk in toks):
        return
    if " ".join(toks) in LUGARES:
        return
    if _es_empresa(valor):
        reg.sociedad(a, b)
        return
    if reg.conocida(valor) is not None:
        reg.persona(a, b)
        return
    mayus = valor.upper() == valor
    if toks[0] in NOMBRES_PILA and len(toks) >= 2:
        reg.persona(a, b)
    elif (por_posicion or mayus) and len(toks) <= 6 and (len(toks) >= 2 or por_posicion and mayus):
        reg.persona(a, b)


def _partir_y(t: str, a: int, b: int) -> list[tuple[int, int]]:
    """"Carlos Javier X Y y Silvia Soler Ruiz" son dos personas."""
    trozos, ini = [], a
    for m in re.finditer(r"\s+(?:y|e|Y|E)\s+", t[a:b]):
        izq = t[ini:a + m.start()]
        der = t[a + m.end():b]
        if len(_tokens(izq)) >= 2 and len(_tokens(der)) >= 2 and der.split()[0].lower() not in _CONECTORES:
            trozos.append((ini, a + m.start()))
            ini = a + m.end()
    trozos.append((ini, b))
    return trozos


def _apellidos_sueltos(doc: TextoDocumento, reg: _Registro) -> None:
    """"Betancourt ha usado…": el primer apellido suelto de una persona del informe."""
    t = doc.texto
    vistos: dict[str, list[str]] = {}
    for clave, (cat, valor, _) in reg.personas.items():
        if cat != "personas":
            continue
        partes = [p for p in _normal(valor).split() if plegar(p).lower() not in _CONECTORES]
        nombres = 0
        while nombres < len(partes) and plegar(partes[nombres]).lower() in NOMBRES_PILA:
            nombres += 1
        if nombres == 0 or nombres >= len(partes):
            continue
        apellido = partes[nombres]
        if len(apellido) >= 5:
            vistos.setdefault(plegar(apellido).lower(), []).append(clave)
    for ap, claves in vistos.items():
        if len(claves) != 1 or ap in NOMBRES_PILA or ap in LUGARES:
            continue
        clave = claves[0]
        for m in re.finditer(rf"(?<![\w]){re.escape(ap)}(?![\w])", doc.plegado):
            a, b = m.start(), m.end()
            if not t[a].isupper() or not reg.libre(a, b):
                continue
            reg.res.append(Hallazgo("personas", a, b, "[PERSONA {n}]", clave, valor=reg.personas[clave][1],
                                    propagar=False))
            reg.ocupado.append((a, b))


def detectar_informe_nombres(doc: TextoDocumento) -> list[Hallazgo]:
    """Notarios, personas y sociedades de un informe."""
    t = doc.texto
    _ANCHOS.clear()
    reg = _Registro(doc)
    # Etiquetas que ya trae el texto ("[PERSONA 1]"): no son datos.
    for m in re.finditer(r"\[[^\]\n]{1,40}\]", t):
        reg.ocupado.append((m.start(), m.end()))
    _notarios(doc, reg)
    # Títulos de las operaciones ("1.- COMPRAVENTA DE VALORES (Protocolo").
    for m in re.finditer(r"(?m)^\s*\d+\.-\s*[^\n(]*", t):
        reg.ocupado.append((m.start(), m.end()))
    for patron in _RE_RANURAS:
        for m in patron.finditer(t):
            a, b = limpiar_nombre(t, m.start("n"), m.end("n"))
            for s0, s1 in _segmentos(doc, a, b):
                for x, y in _partir_y(t, s0, s1):
                    _secuencia(t, x, y, reg, True)
    # Celdas y texto en mayúsculas (tablas de intervinientes, expedientes relacionados).
    for m in _RE_SEQ_MAYUS.finditer(t):
        for x, y in _segmentos(doc, m.start(), m.end()):
            _secuencia(t, x, y, reg, False)
    # Texto corrido: "Leopoldo Alejandro Betancourt López es…", "Frontera Energy Corporation".
    for m in _RE_SEQ_CAP.finditer(t):
        a, b = limpiar_nombre(t, m.start(), m.end())
        for s0, s1 in _segmentos(doc, a, b):
            for x, y in _partir_y(t, s0, s1):
                x, y = _quitar_extremos(t, x, y)
                if y <= x:
                    continue
                if not reg.libre(x, y):
                    continue
                valor = reg._tramos(x, y)[1]
                toks = _tokens(valor)
                if not toks or _es_institucion(valor):
                    continue
                if _es_empresa(valor) and len(toks) >= 2:
                    reg.sociedad(x, y)
                elif len(toks) >= 2 and (toks[0] in NOMBRES_PILA or reg.conocida(valor) is not None):
                    _persona_recortada(t, x, y, reg)
    _apellidos_sueltos(doc, reg)
    return reg.res


def _persona_recortada(t: str, a: int, b: int, reg: _Registro) -> None:
    """"Pedro Mateos Salgado de Madrid": si una parte inicial es una persona conocida, solo esa."""
    palabras = list(re.finditer(r"\S+", t[a:b]))
    for k in range(len(palabras), 0, -1):
        fin = a + palabras[k - 1].end()
        if k >= 2 and reg.conocida(_normal(t[a:fin])) is not None:
            reg.persona(a, fin)
            return
        # "Alejandro Betancourt-Wikipedia": el último trozo tras el guion sobra.
        if "-" in palabras[k - 1].group():
            corte = a + palabras[k - 1].start() + palabras[k - 1].group().rindex("-")
            if reg.conocida(_normal(t[a:corte])) is not None and len(_tokens(t[a:corte])) >= 2:
                reg.persona(a, corte)
                return
    valor = _normal(t[a:b])
    if " ".join(_tokens(valor)[-1:]) in LUGARES:  # "… de Madrid"
        corte = re.search(r"\s+de\s+\S+$", t[a:b])
        if corte:
            b = a + corte.start()
    reg.persona(a, b)


# --- Expedientes, referencias, lugares, webs y direcciones --------------------------------------
_RE_EXPEDIENTE = re.compile(r"(?<![\w/])(?P<v>\d{12}|D\d{11})(?![\w/])")
_RE_EXPEDIENTES_CAB = re.compile(r"\bExpedientes?\s*:\s*(?P<v>\d{6,})")
_RE_ASUNTO = re.compile(r"\b(?i:asunto)\s+(?:(?i:n[úu]mero|n\.?\s?º)\s*)?(?P<v>\d+[\-/]\d{2,4})(?![\w])")
_RE_REFERENCIA = re.compile(r"(?<![\w/.\-])(?P<v>\d{3,6}/\d{4})(?![\w/])")
_NORMA_ANTES = re.compile(r"(?i:ley|r\.?\s?d\.?|real\s+decreto|decreto|orden|reglamento|directiva|"
                          r"circular|art[íi]culo|art\.)[\s\w.\-]{0,6}$")
_RE_PROTOCOLO = re.compile(r"\bprotocolo\s+(?i:general\s+)?(?i:n[úu]mero|n\.?\s?º)\s*(?P<v>\d[\d.]*)", re.I)
_RE_WEB = re.compile(r"(?i:https?://|www\.)[^\s()<>\"]+(?:\n[^\s()<>\"]+(?=/|\.\w))?")
_RE_DIRECCION = re.compile(
    rf"(?<![\w])(?:[Cc]/|C/\.?|[Cc]alle|[Aa]vda\.?|[Aa]venida|[Pp]laza|[Pp]za\.|[Pp]aseo|[Pp]º)\s*"
    rf"[{MAY}][^,\n]{{1,40}},\s*(?:n[º.o]*\s*)?\d+[^\n]{{0,30}}?(?<!\d)\d{{5}}(?!\d)(?:[ \t]+[{MAY}][\w\-]+(?:[ \t]+(?:de[ \t]+)?[{MAY}][\w\-]+)*)?")
_RE_LUGAR_MARCA = re.compile(
    rf"\b(?i:residentes?|domiciliad[oa]s?|constituid[oa]s?|radicad[oa]s?|registrad[oa]s?|con\s+residencia|"
    rf"filial|sede|nacid[oa]s?)\s+(?i:en)\s+(?:(?i:el\s+para[íi]so\s+fiscal\s+de|la\s+isla\s+de)\s+)?"
    rf"(?P<v>[{MAY}][{MIN}{MAY}\-]+(?:\s+(?:de\s+)?[{MAY}][{MIN}{MAY}\-]+){{0,3}})")
# Pasaporte suelto en una celda: "(088750844P)", "AB1234567".
_RE_PASAPORTE_SUELTO = re.compile(r"(?<![\w/.\-])(?P<v>\d{9,10}[A-Z]|[A-Z]{1,3}\d{6,9}[A-Z]?)(?![\w/])")
_RE_DOC_SUELTO = re.compile(
    r"\bcon\s+(?P<t>Pasaporte|NIE|NIF|CIF|DNI)\s*\n?\s*(?P<v>(?=[A-Z0-9]*\d)[A-Z0-9]{5,12})(?![\w])")


def detectar_informe_datos(doc: TextoDocumento) -> list[Hallazgo]:
    """Números de expediente y referencias, lugares, webs, direcciones y documentos sueltos."""
    t, pl = doc.texto, doc.plegado
    res: list[Hallazgo] = []
    for patron in (_RE_EXPEDIENTES_CAB, _RE_EXPEDIENTE):
        for m in patron.finditer(t):
            res.append(Hallazgo("expedientes", m.start("v"), m.end("v"), "[EXPEDIENTE {n}]", m.group("v")))
    for m in _RE_ASUNTO.finditer(t):
        res.append(Hallazgo("expedientes", m.start("v"), m.end("v"), "[Nº ASUNTO {n}]", m.group("v")))
    for m in _RE_REFERENCIA.finditer(t):
        if _NORMA_ANTES.search(t[max(0, m.start() - 25):m.start()]):
            continue
        res.append(Hallazgo("expedientes", m.start("v"), m.end("v"), "[REFERENCIA {n}]", m.group("v")))
    for m in _RE_PROTOCOLO.finditer(t):
        a, b = recortar(t, m.start("v"), m.end("v"), " .")
        res.append(Hallazgo("registro", a, b, "[Nº PROTOCOLO {n}]", re.sub(r"\D", "", t[a:b])))
    for m in _RE_WEB.finditer(t):
        a, b = recortar(t, m.start(), m.end(), " \n.,;:")
        res.append(Hallazgo("contacto", a, b, "[WEB {n}]", re.sub(r"\s", "", plegar(t[a:b])),
                            valor=re.sub(r"\s", "", t[a:b])))
    for m in _RE_DIRECCION.finditer(t):
        a, b = recortar(t, m.start(), m.end(), " \n.,;:")
        res.append(Hallazgo("domicilios", a, b, "[DIRECCIÓN {n}]", plegar(" ".join(t[a:b].split()))))
    for m in _RE_DOC_SUELTO.finditer(t):
        v = m.group("v")
        tipo = {"pasaporte": "PASAPORTE", "cif": "NIF"}.get(m.group("t").lower(), m.group("t").upper())
        res.append(Hallazgo("documentos", m.start("v"), m.end("v"), f"[{tipo} {{n}}]", compactar(v)))
    for m in _RE_PASAPORTE_SUELTO.finditer(t):
        v = m.group("v")
        if dni_valido(v) or cif_valido(v) or re.fullmatch(r"[A-Z]\d{8}", v):
            continue  # DNI, NIE y NIF los etiqueta su propio detector
        res.append(Hallazgo("documentos", m.start("v"), m.end("v"), "[PASAPORTE {n}]", compactar(v)))
    # Lugares: países, comunidades y ciudades de la lista, y los que siguen a «residentes en»…
    for lugar in sorted(LUGARES, key=len, reverse=True):
        for m in re.finditer(rf"(?<![\w]){re.escape(lugar).replace(r'\ ', r'\s+')}(?![\w])", pl):
            if t[m.start()].isupper():
                res.append(Hallazgo("lugares", m.start(), m.end(), "[LUGAR {n}]", lugar))
    for m in _RE_LUGAR_MARCA.finditer(t):
        a, b = recortar(t, m.start("v"), m.end("v"))
        valor = " ".join(t[a:b].split())
        if plegar(valor) in ("espana",) or _es_institucion(valor):
            continue
        res.append(Hallazgo("lugares", a, b, "[LUGAR {n}]", plegar(valor)))
    return res
