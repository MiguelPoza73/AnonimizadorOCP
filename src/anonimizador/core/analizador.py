"""Orquesta los detectores y consolida los hallazgos en entidades."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from . import detectores as det
from .documento import TextoDocumento, plegar
from .entidades import CATEGORIAS, PRIORIDAD, Entidad, Hallazgo

TODAS = [c for c in CATEGORIAS if c != "manual"]


@dataclass
class Analisis:
    ruta: Path
    texto: TextoDocumento
    entidades: list[Entidad]
    avisos: list[str] = field(default_factory=list)

    @property
    def num_paginas(self) -> int:
        return self.texto.num_paginas

    def ocurrencias_finales(self) -> list[tuple[int, int, Entidad]]:
        """Ocurrencias de las entidades activas, sin solapamientos."""
        return resolver_solapes([e for e in self.entidades if e.activa])

    def anadir_termino(self, termino: str, etiqueta: str = "[OCULTO]") -> Entidad | None:
        termino = " ".join(termino.split())
        ocurrencias = self.texto.buscar(termino)
        if not ocurrencias:
            return None
        ent = Entidad("manual", termino, etiqueta, ocurrencias, manual=True)
        self.entidades.insert(0, ent)
        return ent


def abrir_pdf(ruta: str | Path) -> pymupdf.Document:
    try:
        doc = pymupdf.open(ruta)
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"No se pudo abrir el archivo como PDF: {e}") from e
    if doc.needs_pass:
        raise ValueError("El PDF está protegido con contraseña. Quita la protección e inténtalo de nuevo.")
    if not doc.is_pdf:
        raise ValueError("El archivo no es un PDF.")
    return doc


def analizar(ruta: str | Path, categorias: set[str] | None = None, progreso=None, ocr: bool = True) -> Analisis:
    """`ocr`: leer por OCR las páginas escaneadas (las de texto digital no cambian)."""
    categorias = set(TODAS if categorias is None else categorias)
    ruta = Path(ruta)
    with abrir_pdf(ruta) as doc:
        texto = TextoDocumento.desde_pdf(doc, ocr=ocr, progreso=(lambda p: progreso(int(p * 0.3)))
                                         if progreso else None)
        casillas = det.extraer_casillas(doc)  # hojas de cotejo y otros formularios
    if progreso:
        progreso(30)

    hallazgos: list[Hallazgo] = []
    formulario = det.es_formulario(casillas)
    if formulario:
        # Hoja de cotejo: cada casilla se decide por su rótulo; de los detectores
        # de texto solo se usan los de formato inequívoco (DNI, IBAN, catastro…).
        hallazgos += det.detectar_formulario(texto, casillas)
        otros = {
            "documentos": det.detectar_documentos, "bancarios": det.detectar_bancarios,
            "catastro": det.detectar_catastro, "matriculas": det.detectar_matriculas,
            "contacto": det.detectar_contacto, "fechas": det.detectar_fechas,
        }
    else:
        notario = det.detectar_notario(texto)
        hallazgos += notario
        claves_notario = {h.clave for h in notario if h.clave}
        hallazgos += det.detectar_personas(texto, claves_notario)
        otros = {
            "documentos": det.detectar_documentos, "bancarios": det.detectar_bancarios,
            "catastro": det.detectar_catastro, "matriculas": det.detectar_matriculas,
            "registro": det.detectar_registro, "domicilios": det.detectar_domicilios,
            "sociedades": det.detectar_sociedades, "contacto": det.detectar_contacto,
            "fechas": det.detectar_fechas,
        }
    # Páginas leídas por OCR: copias de documentos de identidad, fichas «Rótulo: valor»…
    hallazgos += det.detectar_ocr(texto)
    for i, (cat, funcion) in enumerate(otros.items()):
        if cat in categorias:
            hallazgos += funcion(texto)
        if progreso:
            progreso(30 + int(50 * (i + 1) / len(otros)))
    hallazgos = [h for h in hallazgos if h.categoria in categorias]
    if formulario:
        protegidos = det.rangos_protegidos(texto, casillas)
        hallazgos = [h for h in hallazgos if not any(h.ini < b and a < h.fin for a, b in protegidos)]

    entidades = consolidar(texto, hallazgos)
    if progreso:
        progreso(100)

    avisos = []
    if texto.paginas_ocr:
        leidas = [p for p in texto.paginas_ocr if p not in texto.paginas_sin_texto]
        if leidas:
            avisos.append(f"Página(s) {_lista(leidas)} escaneadas: se han leído por OCR. El OCR puede leer mal "
                          "fotocopias, sellos o letra pequeña: revisa especialmente estas páginas.")
    if texto.paginas_sin_texto:
        if ocr and texto.paginas_ocr:
            avisos.append(f"Página(s) {_lista(texto.paginas_sin_texto)}: el OCR no ha podido leer texto. "
                          "Revísalas manualmente.")
        else:
            avisos.append(f"Página(s) {_lista(texto.paginas_sin_texto)} sin texto digital (escaneadas) y sin "
                          "OCR: no se anonimizan. Revísalas manualmente.")
    if len(texto.texto.strip()) < 50:
        avisos.append("El PDF no contiene texto digital. Esta versión solo trata escrituras digitales.")
    return Analisis(ruta, texto, entidades, avisos)


def _lista(paginas: list[int]) -> str:
    from .correspondencias import rango_paginas
    return rango_paginas(paginas)


def consolidar(texto: TextoDocumento, hallazgos: list[Hallazgo]) -> list[Entidad]:
    hallazgos = [h for h in hallazgos if h.fin > h.ini]
    hallazgos.sort(key=lambda h: (h.ini, PRIORIDAD.index(h.categoria)))

    # 1) Agrupar por entidad. Las etiquetas concretas (sin "{n}") prevalecen.
    grupos: dict[tuple[str, str], Entidad] = {}
    for h in hallazgos:
        clave = (h.categoria, h.clave or plegar(" ".join(texto.texto[h.ini:h.fin].split())))
        ent = grupos.get(clave)
        if ent is None:
            valor = h.valor or " ".join(texto.texto[h.ini:h.fin].split())
            ent = grupos[clave] = Entidad(h.categoria, valor, h.etiqueta, variantes=list(h.variantes),
                                          pagina_completa=h.pagina_completa, propagar=h.propagar)
        elif h.propagar:
            ent.propagar = True
        elif "{n}" in ent.etiqueta and "{n}" not in h.etiqueta:
            ent.etiqueta = h.etiqueta
        ent.ocurrencias.append((h.ini, h.fin))
    entidades = list(grupos.values())

    # 2) Una misma cifra/nombre detectado en dos categorías: se queda la prioritaria.
    por_valor: dict[str, Entidad] = {}
    for ent in sorted(entidades, key=lambda e: PRIORIDAD.index(e.categoria)):
        k = plegar(ent.valor)
        if k in por_valor and ent.categoria not in ("registro",):
            por_valor[k].ocurrencias += ent.ocurrencias
            ent.ocurrencias = []
        else:
            por_valor.setdefault(k, ent)
    entidades = [e for e in entidades if e.ocurrencias]

    # 3) Propagación: cada valor se busca en todo el documento.
    _quitar_variantes_compartidas(entidades)
    for ent in entidades:
        if (ent.categoria == "registro" and re.fullmatch(r"[\d.]+", ent.valor)) or ent.pagina_completa is not None \
                or not ent.propagar:
            continue  # números cortos (tomo, folio…) solo donde se detectaron
        terminos = [ent.valor] + ent.variantes
        for t in terminos:
            if len(plegar(t).strip()) < 4:
                continue
            ent.ocurrencias += texto.buscar(t)
    # En las páginas OCR, los nombres conocidos también sueltos y con errores de lectura.
    det.propagar_nombres_ocr(texto, entidades)
    for ent in entidades:
        # Quitar las contenidas en otra mayor ("GÓMEZ RUIZ" dentro de "PEDRO GÓMEZ RUIZ").
        occ = sorted(set(ent.ocurrencias), key=lambda o: (o[0], -o[1]))
        ent.ocurrencias = []
        for a, b in occ:
            if ent.ocurrencias and b <= ent.ocurrencias[-1][1]:
                continue
            ent.ocurrencias.append((a, b))

    # 4) Descartar entidades que quedan totalmente tapadas por otras.
    vivas = {id(e) for _, _, e in resolver_solapes(entidades)}
    entidades = [e for e in entidades if id(e) in vivas]

    # 5) Numerar etiquetas "{n}" por orden de aparición (sin huecos).
    entidades.sort(key=lambda e: min(e.ocurrencias))
    bases = Counter(e.etiqueta for e in entidades if "{n}" in e.etiqueta)
    contador: Counter[str] = Counter()
    for ent in entidades:
        if "{n}" in ent.etiqueta:
            base = ent.etiqueta
            contador[base] += 1
            num = f" {contador[base]}" if bases[base] > 1 else ""
            ent.etiqueta = base.replace(" {n}", num).replace("{n}", num.strip())

    return entidades


def _quitar_variantes_compartidas(entidades: list[Entidad]) -> None:
    """Si dos personas comparten apellidos (hermanos, cónyuges), esa variante es ambigua."""
    cuenta = Counter(plegar(v) for e in entidades for v in set(e.variantes))
    valores = {plegar(e.valor) for e in entidades}
    for e in entidades:
        e.variantes = [v for v in e.variantes if cuenta[plegar(v)] == 1 and plegar(v) not in valores]


def resolver_solapes(entidades: list[Entidad]) -> list[tuple[int, int, Entidad]]:
    """Si dos ocurrencias se solapan gana la más larga (y luego la prioritaria),
    ampliándose para cubrir también la otra: nunca queda un trozo sin tapar."""
    occ = [(a, b, e) for e in entidades for a, b in e.ocurrencias]
    occ.sort(key=lambda t: (-(t[1] - t[0]), PRIORIDAD.index(t[2].categoria) if t[2].categoria in PRIORIDAD else 0))
    elegidas: list[list] = []
    for a, b, e in occ:
        solapada = None
        for sel in elegidas:
            if a < sel[1] and sel[0] < b:
                solapada = sel
                break
        if solapada is None:
            elegidas.append([a, b, e])
        else:
            solapada[0] = min(solapada[0], a)
            solapada[1] = max(solapada[1], b)
    # Las ampliaciones pueden crear nuevos solapes: fusionar.
    elegidas.sort(key=lambda s: s[0])
    fusion: list[list] = []
    for s in elegidas:
        if fusion and s[0] < fusion[-1][1]:
            prev = fusion[-1]
            if (s[1] - s[0]) > (prev[1] - prev[0]):
                prev[2] = s[2]
            prev[1] = max(prev[1], s[1])
        else:
            fusion.append(s)
    return [(a, b, e) for a, b, e in fusion]
