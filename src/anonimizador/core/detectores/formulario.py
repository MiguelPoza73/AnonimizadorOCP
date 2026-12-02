"""Formularios con casillas, como las hojas de cotejo notariales.

En estos documentos cada dato va en una casilla blanca con su rótulo encima o a
la izquierda ("Notaría:", "Vendedor", "NOMBRE DE VÍA"…). Al reconstruir el texto
por líneas las columnas se mezclan y las reglas de las escrituras no sirven, así
que aquí se trabaja con la geometría: se localiza cada casilla, se busca su
rótulo y es el rótulo el que decide si el contenido se anonimiza y con qué
etiqueta.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pymupdf

from ..documento import TextoDocumento, plegar
from ..entidades import Hallazgo
from .identificadores import compactar, tipo_documento
from .personas import _variantes
from .registro import _FORMA, _hallazgo_sociedad


@dataclass
class Casilla:
    pagina: int
    rect: pymupdf.Rect
    texto: str = ""
    rotulo: str = ""  # plegado y normalizado
    spans: list[pymupdf.Rect] = field(default_factory=list)


@dataclass
class _Span:
    rect: pymupdf.Rect
    texto: str
    casilla: Casilla | None  # None si es un rótulo


def _es_blanco(fill) -> bool:
    return bool(fill) and all(c >= 0.95 for c in fill[:3])


def _rellenos(page: pymupdf.Page) -> tuple[list[tuple[pymupdf.Rect, bool]], list[pymupdf.Rect]]:
    """Rectángulos rellenos en orden de pintado (rect, es_blanco) y rectángulos solo con borde."""
    rellenos, bordes = [], []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] not in ("re", "qu"):
                continue
            r = pymupdf.Rect(it[1]) if it[0] == "re" else it[1].rect
            if d.get("fill"):
                rellenos.append((r, _es_blanco(d["fill"])))
            elif d.get("color") and 4 < r.height < 20:
                bordes.append(r)
    return rellenos, bordes


def _normalizar_rotulo(t: str) -> str:
    t = plegar(" ".join(t.split())).strip(" :.")
    return re.sub(r"\s+\d+$", "", t)  # "tipo y numero de documento 1"


def extraer_casillas(doc: pymupdf.Document) -> list[Casilla]:
    casillas: list[Casilla] = []
    for page in doc:
        rellenos, bordes = _rellenos(page)
        if not any(b for _, b in rellenos) and not bordes:
            continue
        spans: list[_Span] = []
        por_rect: dict[tuple, Casilla] = {}
        for bloque in page.get_text("dict")["blocks"]:
            for linea in bloque.get("lines", []):
                for s in linea["spans"]:
                    if not s["text"].strip():
                        continue
                    r = pymupdf.Rect(s["bbox"])
                    c = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
                    # El relleno pintado el último bajo el texto es el que se ve.
                    fondo = next(((i, rr, b) for i, (rr, b) in reversed(list(enumerate(rellenos)))
                                  if rr.contains(c)), None)
                    cas = None
                    caja = None
                    # Casilla blanca de tamaño de campo (no un panel blanco de fondo)…
                    if fondo and fondo[2] and fondo[1].height < 40:
                        caja = fondo[1]
                    # …o casilla solo con borde, como las de Acreedor/Deudor (salvo rótulos enmarcados).
                    elif not _es_rotulo_conocido(s["text"]):
                        caja = min((b for b in bordes if b.contains(c)), key=lambda b: b.get_area(), default=None)
                    if caja is not None:
                        k = (round(caja.x0), round(caja.y0), round(caja.x1), round(caja.y1))
                        cas = por_rect.get(k)
                        if cas is None:
                            cas = por_rect[k] = Casilla(page.number, caja)
                        cas.spans.append(r)
                    spans.append(_Span(r, s["text"], cas))
        for cas in por_rect.values():
            partes = sorted((sp for sp in spans if sp.casilla is cas), key=lambda sp: (round(sp.rect.y0), sp.rect.x0))
            cas.texto = " ".join(" ".join(sp.texto for sp in partes).split())
        rotulos = [sp for sp in spans if sp.casilla is None and not re.fullmatch(r"\s*\d+\s*", sp.texto)]
        _asignar_rotulos(list(por_rect.values()), rotulos)
        casillas.extend(por_rect.values())
    return casillas


def _asignar_rotulos(casillas: list[Casilla], rotulos: list[_Span]) -> None:
    def encima(cas: Casilla) -> _Span | None:
        cands = [sp for sp in rotulos
                 if -1 <= cas.rect.y0 - sp.rect.y1 <= 4 and sp.rect.x0 < cas.rect.x1 and sp.rect.x1 > cas.rect.x0 - 2]
        return min(cands, key=lambda sp: abs(sp.rect.x0 - cas.rect.x0), default=None)

    def izquierda(cas: Casilla):
        cy = (cas.rect.y0 + cas.rect.y1) / 2
        cands = [(cas.rect.x0 - sp.rect.x1, sp) for sp in rotulos
                 if sp.rect.y0 - 3 <= cy <= sp.rect.y1 + 3 and sp.rect.x1 <= cas.rect.x0 + 1]
        cands += [(cas.rect.x0 - o.rect.x1, o) for o in casillas
                  if o is not cas and o.rect.y0 - 1 <= cy <= o.rect.y1 + 1 and o.rect.x1 <= cas.rect.x0 + 1]
        cands = [c for c in cands if c[0] < 80]
        return min(cands, key=lambda c: c[0], default=(None, None))[1]

    resueltas: dict[int, str] = {}

    def rotulo(cas: Casilla, prof: int = 0) -> str:
        if id(cas) in resueltas or prof > 6:
            return resueltas.get(id(cas), "")
        sp = encima(cas)
        if sp is not None:
            r = _normalizar_rotulo(sp.texto)
        else:
            vecino = izquierda(cas)
            if isinstance(vecino, Casilla):
                r = rotulo(vecino, prof + 1)
            elif vecino is not None:
                r = _normalizar_rotulo(vecino.texto)
            else:
                # Sin rótulo propio (segundo "Hipotecante no deudor"): hereda el de la casilla de encima.
                arriba = [o for o in casillas if o is not cas and 0 <= cas.rect.y0 - o.rect.y1 <= 30
                          and abs(o.rect.x0 - cas.rect.x0) < 3]
                r = rotulo(min(arriba, key=lambda o: cas.rect.y0 - o.rect.y1), prof + 1) if arriba else ""
        resueltas[id(cas)] = r
        return r

    for cas in casillas:
        cas.rotulo = rotulo(cas)
    # "Nº" es el número de protocolo en la cabecera y el número de la calle en las direcciones.
    for cas in casillas:
        if cas.rotulo in ("no", "nº"):
            fila = [sp for sp in rotulos if abs(sp.rect.y0 - (cas.rect.y0 - 7)) < 4]
            if any(_normalizar_rotulo(sp.texto) == "folios" for sp in fila):
                cas.rotulo = "nº protocolo"


# (patrón del rótulo, categoría, etiqueta). El primero que encaja decide; sin regla, no se toca.
_ROLES = (r"vendedor|comprador|acreedor|deudor|hipotecante(?: no)?(?: deudor)?|poderdante|apoderado|"
          r"otorgante|interviniente|titular|beneficiario|ordenante|prestamista|prestatario|fiador|avalista|"
          r"donante|donatario|arrendador|arrendatario|cedente|cesionario|transmitente|adquirente|"
          r"causante|heredero|legatario|usufructuario|nudo propietario|representante|socio|administrador")
_REGLAS: list[tuple[str, str, str]] = [
    (r"fecha nacim.*|fecha de nacimiento", "", ""),
    (r"notaria", "notario", "[NOTARÍA]"),
    (r"notario(?: d/d.*)?|notario sustituto", "notario", "[NOTARIO {n}]"),
    (r"cc", "registro", "[CÓDIGO NOTARÍA]"),
    (r"cuv|c\.?u\.?v\.?", "registro", "[CUV]"),
    (r"nº protocolo", "registro", "[Nº PROTOCOLO]"),
    (r"fecha (?:autorizacion|adquisicion|vencimiento|otorgamiento)", "fechas", "[FECHA]"),
    (rf"(?:{_ROLES})(?:es|as|s)?|nombre|razon social|nombre/razon social|apellidos|nombre y apellidos", "nombre", ""),
    (r"tipo y numero de documento|n\.?i\.?f\.?|d\.?n\.?i\.?|n\.?i\.?e\.?|documento", "documento", ""),
    (r"(?:en )?municipio|aprox\.? postal|pedania|localidad", "domicilios", "[MUNICIPIO {n}]"),
    (r"provincia", "domicilios", "[PROVINCIA {n}]"),
    (r"cp|c\.p|codigo postal", "domicilios", "[CP]"),
    (r"nombre de via|domicilio|direccion", "domicilios", "[VÍA {n}]"),
    (r"nº|no|dup|2º nº|2º no|2º dup|bloque|esc|escalera|planta|piso|puerta|resto|aptdo\.? correos",
     "domicilios", "[DOMICILIO]"),
    (r"direccion de correo electronico|correo electronico|email|e-mail", "contacto", "[EMAIL]"),
    (r"telefono|movil|fax", "contacto", "[TELÉFONO]"),
    (r"referencia catastral|referencia identificada por el notario", "catastro", "[REF. CATASTRAL {n}]"),
    (r"nombre registro prop|registro de la propiedad", "registro", "[REGISTRO {n}]"),
    (r"cod\.? registro prop", "registro", "[CÓD. REGISTRO]"),
    (r"seccion", "registro", "[SECCIÓN]"),
    (r"finca registral|sub", "registro", "[FINCA Nº]"),
    (r"codigo registral unico|idufir|cru", "registro", "[IDUFIR]"),
    (r"matricula", "matriculas", "[MATRÍCULA {n}]"),
    (r"iban|cuenta|numero de cuenta", "bancarios", "[CUENTA {n}]"),
]
_REGLAS_RE = [(re.compile(rf"(?:{p})$"), c, e) for p, c, e in _REGLAS]
_VACIOS = re.compile(r"^(?:si|no|-|0|00|0,00 ?€)?$", re.I)


def _es_rotulo_conocido(t: str) -> bool:
    n = _normalizar_rotulo(t)
    return any(p.match(n) for p, c, _ in _REGLAS_RE if c) or n in ("datos registrales", "datos catastrales")


def _rangos(texto: TextoDocumento, cas: Casilla) -> list[tuple[int, int]]:
    """Tramos contiguos del texto del documento cuyos caracteres caen en la casilla."""
    zona = pymupdf.Rect(cas.rect.x0 - 0.5, cas.rect.y0 - 1, cas.rect.x1 + 0.5, cas.rect.y1 + 1)
    rangos: list[list[int]] = []
    for i, g in enumerate(texto.glifos):
        if g is None or g.pagina != cas.pagina:
            continue
        if not zona.contains(pymupdf.Point((g.x0 + g.x1) / 2, g.base - 0.3 * g.tam)):
            continue
        if rangos and texto.texto[rangos[-1][1]:i].strip() == "":
            rangos[-1][1] = i + 1
        else:
            rangos.append([i, i + 1])
    return [(a, b) for a, b in rangos]


def detectar_formulario(texto: TextoDocumento, casillas: list[Casilla]) -> list[Hallazgo]:
    res: list[Hallazgo] = []
    for cas in casillas:
        valor = cas.texto
        if _VACIOS.match(plegar(valor)):
            continue
        regla = next(((c, e) for p, c, e in _REGLAS_RE if p.match(cas.rotulo)), None)
        if regla is None or not regla[0]:
            continue
        categoria, etiqueta = regla
        rangos = _rangos(texto, cas)
        if not rangos:
            continue
        if categoria == "nombre":
            if re.fullmatch(r"[\d\s.,%]+", valor):
                continue  # número de orden del sujeto
            if _FORMA.search(valor) or re.search(r"\b(?:banco|caja|caixa)\b", plegar(valor)):
                base = _hallazgo_sociedad(texto.texto, rangos[0][0], rangos[-1][1], valor)
                res += [Hallazgo("sociedades", a, b, base.etiqueta, base.clave, base.variantes, valor) for a, b in rangos]
            else:
                clave = plegar(valor).lower()
                res += [Hallazgo("personas", a, b, "[PERSONA {n}]", clave, _variantes(valor), valor) for a, b in rangos]
            continue
        if categoria == "documento":
            m = re.search(r"([A-Z0-9][A-Z0-9.\-]{4,})\s*$", valor)
            if not m:
                continue
            num = compactar(m.group(1))
            tipo = ("PASAPORTE" if plegar(valor).startswith("pasaporte")
                    else "NIF" if re.match(r"[A-W]\d", num) else tipo_documento(num))
            # Solo el número, no "NIF - ".
            for a, b in rangos:
                frag = texto.texto[a:b]
                k = frag.find(m.group(1))
                if k >= 0:
                    res.append(Hallazgo("documentos", a + k, a + k + len(m.group(1)), f"[{tipo} {{n}}]", num))
            continue
        clave = f"{etiqueta}:{plegar(valor)}" if "{n}" not in etiqueta else plegar(valor)
        res += [Hallazgo(categoria, a, b, etiqueta, clave, valor=valor) for a, b in rangos]
    return res


def es_formulario(casillas: list[Casilla]) -> bool:
    """Hoja de cotejo u otro formulario: los detectores de prosa no se aplican.

    No basta con que haya casillas: algunas escrituras tienen recuadros blancos detrás
    del texto (p. ej. la cláusula de protección de datos). Exigimos varios rótulos
    distintos propios de un formulario (Notaría, CP, Nombre de vía, Provincia…)."""
    conocidos = {c.rotulo for c in casillas if c.rotulo and _es_rotulo_conocido(c.rotulo)}
    return len(conocidos) >= 6


def rangos_protegidos(texto: TextoDocumento, casillas: list[Casilla]) -> list[tuple[int, int]]:
    """Casillas que no deben anonimizarse aunque otro detector las reconozca (fecha de nacimiento)."""
    res = []
    for cas in casillas:
        regla = next(((c, e) for p, c, e in _REGLAS_RE if p.match(cas.rotulo)), None)
        if regla is not None and not regla[0]:
            res += _rangos(texto, cas)
    return res
