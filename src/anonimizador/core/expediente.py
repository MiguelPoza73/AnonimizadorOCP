"""Expediente: varios documentos de una misma operación anonimizados a la vez.

Cada documento se analiza con sus propias reglas (escritura, hoja de cotejo, anexos
escaneados). Después:

1. Búsqueda cruzada: cada dato de un documento se busca también en los demás (un nombre
   claro en la escritura se encuentra en la hoja de cotejo aunque allí no lo detecte
   ninguna regla, o con errores de OCR).
2. Vínculos: el mismo dato en varios documentos forma un grupo con una sola etiqueta
   (mismo documento de identidad, mismo nombre aunque cambie el orden, las tildes o las
   mayúsculas, mismo valor). Los parecidos dudosos se proponen para que la persona decida.
3. Numeración única de todo el expediente: [PERSONA 1] es la misma persona en todos los
   documentos y ningún otro dato usa esa etiqueta.

Con un solo documento no se hace nada de esto: el resultado es exactamente el de analizar().
"""
from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .analizador import Analisis, analizar, nombre_etiqueta, resolver_solapes
from .correspondencias import rango_paginas
from .detectores import propagar_nombres_ocr
from .detectores.ocr_paginas import distancia
from .detectores.registro import _FORMA
from .documento import plegar
from .entidades import CATEGORIAS, Entidad
from .redactor import Abreviador, Resultado, anonimizar

_PERSONAS = ("personas", "notario")
_CONECTORES = {"de", "del", "la", "las", "los", "y", "i", "e", "don", "dona"}


# ---------------------------------------------------------------------------- modelo
@dataclass
class UnionManual:
    """Cómo estaban los grupos antes de unirlos a mano, para poder separarlos."""

    partes: list["Grupo"]  # el principal (copia de cómo estaba) primero; los demás, los mismos objetos
    activas: dict[int, bool]  # id(entidad) -> marcada para anonimizar antes de unir
    # Preguntas del programa que apuntaban a un grupo absorbido: (sugerencia, a, b) como estaban.
    sugerencias: list[tuple["Sugerencia", "Grupo", "Grupo"]] = field(default_factory=list)
    quitadas: list["Sugerencia"] = field(default_factory=list)  # las que la unión dejó sin sentido (a = b)


@dataclass(eq=False)  # dos grupos son el mismo solo si son el mismo objeto
class Grupo:
    """Un dato del expediente: la misma persona, cuenta, fecha… en uno o varios documentos."""

    miembros: list[tuple[int, Entidad]]  # (índice del documento, entidad de ese documento)
    etiqueta: str = ""
    motivo: str = ""  # por qué se unieron ("mismo documento de identidad", …)
    fija: bool = False  # etiqueta escrita por la persona: no se renumera
    union: UnionManual | None = None  # unido a mano: lo que había antes

    @property
    def categoria(self) -> str:
        return self.miembros[0][1].categoria

    @property
    def nombre_categoria(self) -> str:
        return CATEGORIAS.get(self.categoria, (self.categoria, ""))[0]

    @property
    def valores(self) -> list[str]:
        return list(dict.fromkeys(e.valor for _, e in self.miembros))

    @property
    def valor(self) -> str:
        return " / ".join(self.valores)

    @property
    def activa(self) -> bool:
        return all(e.activa for _, e in self.miembros)

    @activa.setter
    def activa(self, valor: bool) -> None:
        for _, e in self.miembros:
            e.activa = valor

    @property
    def veces(self) -> int:
        return sum(len(e.ocurrencias) for _, e in self.miembros)

    @property
    def abreviatura(self) -> str:
        return next((e.abreviatura for _, e in self.miembros if e.abreviatura), "")

    def documentos(self) -> list[int]:
        return sorted({d for d, _ in self.miembros})

    def poner_etiqueta(self, etiqueta: str) -> None:
        self.etiqueta = etiqueta
        for _, e in self.miembros:
            e.etiqueta = etiqueta


@dataclass
class Sugerencia:
    """Dos grupos que podrían ser el mismo dato, pero no hay certeza: decide la persona."""

    a: Grupo
    b: Grupo
    motivo: str


@dataclass
class Expediente:
    documentos: list[Analisis]
    grupos: list[Grupo] = field(default_factory=list)
    sugerencias: list[Sugerencia] = field(default_factory=list)

    # --------------------------------------------------------------- consultas
    @property
    def nombres(self) -> list[str]:
        return [a.ruta.name for a in self.documentos]

    @property
    def codigos(self) -> list[str]:
        """Código corto de cada documento: E1, E2… las escrituras, HC1… las hojas de cotejo e I1… los informes."""
        cuenta: Counter[str] = Counter()
        codigos = []
        for a in self.documentos:
            tipo = "HC" if a.formulario else "I" if a.informe else "E"
            cuenta[tipo] += 1
            codigos.append(f"{tipo}{cuenta[tipo]}")
        return codigos

    @property
    def leyenda(self) -> str:
        """"E1 = escritura.pdf · HC1 = hoja.pdf"."""
        return " · ".join(f"{c} = {n}" for c, n in zip(self.codigos, self.nombres))

    @property
    def num_paginas(self) -> int:
        return sum(a.num_paginas for a in self.documentos)

    @property
    def avisos(self) -> list[str]:
        if len(self.documentos) == 1:
            return list(self.documentos[0].avisos)
        return [f"{c} ({a.ruta.name}): {av}" for c, a in zip(self.codigos, self.documentos) for av in a.avisos]

    def en_documentos(self, grupo: Grupo) -> str:
        """Documentos donde aparece el dato: "E1 · HC1"."""
        codigos = self.codigos
        return " · ".join(codigos[d] for d in grupo.documentos())

    def paginas(self, grupo: Grupo) -> str:
        """"1-3" con un documento; "E1: 1-3 · HC1: 1" con varios (códigos de `codigos`)."""
        codigos = self.codigos
        partes = []
        for d in grupo.documentos():
            a = self.documentos[d]
            pags = sorted({p for i, e in grupo.miembros if i == d for x, y in e.ocurrencias
                           for p in a.texto.paginas(x, y)})
            partes.append(rango_paginas(pags) if len(self.documentos) == 1 else f"{codigos[d]}: {rango_paginas(pags)}")
        return " · ".join(partes)

    # ------------------------------------------------------------- acciones
    def etiqueta_libre(self, etiqueta: str, excepto: Grupo | None = None) -> str:
        """`etiqueta` numerada y sin repetir ninguna del expediente: "[OCULTO]" → "[OCULTO 3]"."""
        usadas = {g.etiqueta for g in self.grupos if g is not excepto}
        etiqueta = " ".join(etiqueta.split()) or "[OCULTO]"
        if not (etiqueta.startswith("[") and etiqueta.endswith("]")):
            etiqueta = f"[{etiqueta}]"
        if etiqueta not in usadas and re.search(r"\d\]$", etiqueta):
            return etiqueta
        nombre = nombre_etiqueta(etiqueta)
        n = 1
        while f"[{nombre} {n}]" in usadas:
            n += 1
        return f"[{nombre} {n}]"

    def cambiar_etiqueta(self, grupo: Grupo, etiqueta: str) -> str:
        grupo.poner_etiqueta(self.etiqueta_libre(etiqueta, excepto=grupo))
        grupo.fija = True
        return grupo.etiqueta

    def anadir_termino(self, termino: str, etiqueta: str = "[OCULTO]") -> Grupo | None:
        """Término añadido a mano: se busca en todos los documentos."""
        termino = " ".join(termino.split())
        miembros = []
        for d, a in enumerate(self.documentos):
            ocurrencias = a.texto.buscar(termino)
            if ocurrencias:
                ent = Entidad("manual", termino, "", ocurrencias, manual=True)
                a.entidades.insert(0, ent)
                miembros.append((d, ent))
        if not miembros:
            return None
        grupo = Grupo(miembros, fija=True)
        grupo.poner_etiqueta(self.etiqueta_libre(etiqueta))
        for _, e in miembros:
            e.plantilla = grupo.etiqueta
        self.grupos.insert(0, grupo)
        return grupo

    @property
    def unidos_a_mano(self) -> list[Grupo]:
        return [g for g in self.grupos if g.union is not None]

    def unir(self, a: Grupo, b: Grupo) -> Grupo:
        """La persona confirma que dos grupos son el mismo dato ("Es el mismo"): una sola etiqueta."""
        if a is b:
            return a
        return self.unificar([a, b], a)

    def unificar(self, grupos: list[Grupo], principal: Grupo) -> Grupo:
        """Une a mano varios grupos en uno. El principal da el tipo, la etiqueta y el estado marcado;
        los demás le ceden sus datos. Solo agrupa: ningún dato cambia sus apariciones."""
        if len(grupos) < 2 or not any(g is principal for g in grupos):
            raise ValueError("Hacen falta al menos dos datos y el principal tiene que estar entre ellos")
        if not all(any(g is x for x in self.grupos) for g in grupos):
            raise ValueError("Alguno de los datos ya no está en el expediente")
        otros = [g for g in grupos if g is not principal]
        copia = Grupo(list(principal.miembros), principal.etiqueta, principal.motivo, principal.fija, principal.union)
        union = UnionManual([copia] + otros, {id(e): e.activa for g in grupos for _, e in g.miembros})
        activa, etiqueta = principal.activa, principal.etiqueta
        for g in otros:
            principal.miembros += g.miembros
        principal.activa = activa
        principal.union = union
        principal.motivo = principal.motivo or "unidos a mano"
        self.grupos = [g for g in self.grupos if not any(g is o for o in otros)]
        for s in self.sugerencias:  # las que apuntaban a un grupo absorbido ahora apuntan al principal
            if any(s.a is o or s.b is o for o in otros):
                union.sugerencias.append((s, s.a, s.b))
            s.a = principal if any(s.a is o for o in otros) else s.a
            s.b = principal if any(s.b is o for o in otros) else s.b
        union.quitadas = [s for s in self.sugerencias if s.a is s.b]
        self.sugerencias = [s for s in self.sugerencias if s.a is not s.b]
        # La etiqueta es exactamente la del principal: queda fija para que la renumeración (por orden de
        # aparición, y con preferencia por las que cuelgan de una persona) no la cambie por la de otro.
        principal.fija = True
        principal.poner_etiqueta(etiqueta)
        self.renumerar()
        return principal

    def separar(self, grupo: Grupo) -> list[Grupo]:
        """Deshace una unión hecha a mano: los grupos vuelven a estar como antes de unirlos."""
        if grupo.union is None or not any(g is grupo for g in self.grupos):
            raise ValueError("Ese dato no es una unión hecha a mano")
        union = grupo.union
        antes, otros = union.partes[0], union.partes[1:]
        # El principal se restaura en el mismo objeto: lo que apuntaba a él (preguntas del programa,
        # la tabla) sigue siendo válido.
        grupo.miembros, grupo.etiqueta, grupo.motivo, grupo.fija, grupo.union = (
            list(antes.miembros), antes.etiqueta, antes.motivo, antes.fija, antes.union)
        partes = [grupo] + otros
        self.grupos += otros
        for g in partes:
            for _, e in g.miembros:
                e.activa = union.activas.get(id(e), e.activa)
        for g in partes:  # una etiqueta escrita a mano que otro dato ha cogido entretanto se numera de nuevo
            if g.fija:
                g.poner_etiqueta(self.etiqueta_libre(g.etiqueta, excepto=g))
        for sug, a, b in union.sugerencias:
            sug.a, sug.b = a, b
        # Vuelven las preguntas que quitó la unión; las que la persona contestó después, no.
        self.sugerencias += [x for x in union.quitadas if not any(x is y for y in self.sugerencias)]
        vivos = {id(g) for g in self.grupos}
        self.sugerencias = [x for x in self.sugerencias if id(x.a) in vivos and id(x.b) in vivos and x.a is not x.b]
        self.renumerar()
        return partes

    def descartar(self, sugerencia: Sugerencia) -> None:
        """Son datos distintos: se mantienen separados."""
        self.sugerencias.remove(sugerencia)

    def renumerar(self) -> None:
        """Etiquetas únicas de todo el expediente, por orden: primero lo del primer documento."""
        orden = {id(g): _posicion(g) for g in self.grupos}
        self.grupos.sort(key=lambda g: orden[id(g)])
        usadas = {g.etiqueta for g in self.grupos if g.fija}
        contador: Counter[str] = Counter()
        dependientes = []
        for g in self.grupos:
            if g.fija:
                continue
            plantilla = _plantilla(g)
            if "{persona}" in plantilla:
                dependientes.append((g, plantilla))
                continue
            g.poner_etiqueta(_siguiente(nombre_etiqueta(plantilla), contador, usadas))
        persona_de: dict[tuple[int, str], Grupo] = {}
        persona_clave: dict[str, Grupo] = {}
        for g in self.grupos:
            if g.categoria in _PERSONAS:
                for d, e in g.miembros:
                    persona_de[(d, e.clave)] = g
                    persona_clave.setdefault(e.clave, g)
        for g, plantilla in dependientes:
            # La persona del mismo documento; si no está (dato copiado de otro documento), la de
            # cualquier documento con esa clave.
            duena = next((persona_de[(d, e.persona)] for d, e in g.miembros if (d, e.persona) in persona_de), None) \
                or next((persona_clave[e.persona] for _, e in g.miembros if e.persona in persona_clave), None)
            if duena is not None:
                etiqueta = plantilla.replace("{persona}", duena.etiqueta.strip("[]"))
                n = 2
                while etiqueta in usadas:  # una persona con dos domicilios
                    etiqueta = f"{plantilla.replace('{persona}', duena.etiqueta.strip('[]'))[:-1]} ({n})]"
                    n += 1
                usadas.add(etiqueta)
                g.poner_etiqueta(etiqueta)
            else:
                g.poner_etiqueta(_siguiente(nombre_etiqueta(plantilla.replace("{persona}", "")), contador, usadas))


def _posicion(g: Grupo) -> tuple[int, int]:
    d = min(i for i, _ in g.miembros)
    return d, min((min(e.ocurrencias) for i, e in g.miembros if i == d and e.ocurrencias), default=(0, 0))[0]


def _plantilla(g: Grupo) -> str:
    """La plantilla vinculada a una persona ("[DNI {persona}]") prevalece sobre la genérica."""
    # Solo entre los del mismo tipo que el primero: en un grupo unido a mano manda el principal.
    tipo = g.miembros[0][1].categoria
    plantillas = [e.plantilla or e.etiqueta for _, e in g.miembros if e.categoria == tipo]
    return next((p for p in plantillas if "{persona}" in p), plantillas[0])


def _siguiente(nombre: str, contador: Counter[str], usadas: set[str]) -> str:
    while True:
        contador[nombre] += 1
        etiqueta = f"[{nombre} {contador[nombre]}]"
        if etiqueta not in usadas:
            usadas.add(etiqueta)
            return etiqueta


# --------------------------------------------------------------- análisis conjunto
def analizar_expediente(rutas: list[str | Path], categorias: set[str] | None = None, progreso=None,
                        ocr: bool = True) -> Expediente:
    rutas = [Path(r) for r in rutas]
    if not rutas:
        raise ValueError("No hay documentos que analizar.")
    documentos = []
    for i, ruta in enumerate(rutas):
        parcial = (lambda p, i=i: progreso(int((i + p / 100) * 95 / len(rutas)))) if progreso else None
        documentos.append(analizar(ruta, categorias, parcial, ocr=ocr))
    exp = Expediente(documentos)
    if len(documentos) == 1:
        # Un documento: exactamente lo de siempre, un grupo por dato con su etiqueta.
        exp.grupos = [Grupo([(0, e)], e.etiqueta) for e in documentos[0].entidades]
    else:
        _busqueda_cruzada(documentos)
        exp.grupos = _agrupar(documentos)
        exp.sugerencias = _sugerir(exp.grupos)
        exp.renumerar()
    if progreso:
        progreso(100)
    return exp


def _busqueda_cruzada(documentos: list[Analisis]) -> None:
    """Cada dato de un documento se busca en los demás. Donde aparece y no lo había detectado
    ninguna regla, se añade a ese documento (luego se vincula con el original)."""
    originales = [list(a.entidades) for a in documentos]
    propias = [{id(e) for e in ents} for ents in originales]
    for d, destino in enumerate(documentos):
        tapado = [(x, y) for e in destino.entidades for x, y in e.ocurrencias]
        ajenas = []
        for o, entidades in enumerate(originales):
            if o == d:
                continue
            for e in entidades:
                if not e.propagar or e.pagina_completa is not None or e.categoria == "manual":
                    continue
                if e.categoria == "registro" and re.fullmatch(r"[\d.\s]+", e.valor):
                    continue  # números cortos (tomo, folio…): solo donde se detectaron
                copia = Entidad(e.categoria, e.valor, e.plantilla or e.etiqueta, variantes=list(e.variantes),
                                clave=e.clave, persona=e.persona, plantilla=e.plantilla or e.etiqueta)
                for t in [e.valor] + e.variantes:
                    if len(plegar(t).strip()) >= 4:
                        copia.ocurrencias += destino.texto.buscar(t)
                ajenas.append(copia)
        # En las páginas OCR del destino, también los nombres sueltos o mal leídos.
        propagar_nombres_ocr(destino.texto, [e for e in ajenas if e.categoria in _PERSONAS])
        for copia in ajenas:
            nuevas = sorted({o for o in copia.ocurrencias if not any(o[0] < y and x < o[1] for x, y in tapado)})
            if nuevas:
                copia.ocurrencias = nuevas
                destino.entidades.append(copia)
                tapado += nuevas
        # Las copias pueden quedar tapadas por otras mayores: se quitan las que no aportan nada.
        vivas = {id(e) for _, _, e in resolver_solapes(destino.entidades)}
        destino.entidades = [e for e in destino.entidades if id(e) in vivas or id(e) in propias[d]]


# ------------------------------------------------------------------------ vínculos
def clave_nombre(valor: str) -> tuple[str, ...]:
    """Nombre sin tildes, mayúsculas, guiones ni orden: "GUTIERREZ, Juan-Benito" = "Juan Benito Gutiérrez"."""
    tokens = [t for t in re.split(r"[^a-z]+", plegar(valor)) if t and t not in _CONECTORES]
    return tuple(sorted(tokens))


def _clave_vinculo(e: Entidad) -> tuple[str, str] | None:
    if e.pagina_completa is not None or e.categoria == "manual":
        return None
    if e.categoria in _PERSONAS:
        nombre = clave_nombre(e.valor)
        return ("persona", " ".join(nombre)) if len(nombre) >= 2 else None
    if e.categoria == "sociedades":
        nucleo = " ".join(clave_nombre(_FORMA.sub("", e.valor)))
        return ("sociedad", nucleo) if nucleo else None
    if e.categoria in ("documentos", "bancarios", "catastro", "matriculas", "contacto"):
        return (e.categoria, re.sub(r"[\s.\-]", "", plegar(e.valor)))
    valor = " ".join(plegar(e.valor).split())
    return (e.categoria, valor) if len(valor) >= 3 else None


def _agrupar(documentos: list[Analisis]) -> list[Grupo]:
    """Une el mismo dato de documentos distintos (nunca dos datos del mismo documento:
    eso ya lo decidió el análisis de ese documento)."""
    nodos = [(d, e) for d, a in enumerate(documentos) for e in a.entidades]
    padre = list(range(len(nodos)))
    motivo: dict[int, str] = {}

    def raiz(i: int) -> int:
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    def unir(i: int, j: int, por: str) -> None:
        ri, rj = raiz(i), raiz(j)
        if ri == rj:
            return
        docs_i = {nodos[k][0] for k in range(len(nodos)) if raiz(k) == ri}
        docs_j = {nodos[k][0] for k in range(len(nodos)) if raiz(k) == rj}
        if docs_i & docs_j:
            return  # ya hay un dato de ese documento en el grupo: no se mezclan
        padre[rj] = ri
        motivo.setdefault(ri, por)

    # 1) Mismo valor (normalizado).
    por_clave: dict[tuple[str, str], int] = {}
    for i, (d, e) in enumerate(nodos):
        k = _clave_vinculo(e)
        if k is None:
            continue
        if k in por_clave:
            unir(por_clave[k], i, "mismo nombre" if k[0] == "persona" else "mismo valor")
        else:
            por_clave[k] = i
    # 1b) Mismo nombre de lugar en categorías distintas: "Adeje" es municipio en la escritura y
    # nombre del registro en la hoja de cotejo; "Barcelona", plaza del notario y notaría.
    por_lugar: dict[str, int] = {}
    for i, (d, e) in enumerate(nodos):
        if e.categoria not in ("domicilios", "registro", "notario") or re.search(r"\d", e.valor):
            continue
        lugar = " ".join(plegar(e.valor).split())
        if len(lugar) < 5 or (e.categoria == "notario" and len(clave_nombre(e.valor)) >= 2
                              and not _es_lugar_conocido(lugar, nodos)):
            continue
        if lugar in por_lugar:
            unir(por_lugar[lugar], i, "mismo lugar")
        else:
            por_lugar[lugar] = i
    # 2) Mismo documento de identidad vinculado a personas escritas de forma distinta.
    persona_idx = {(d, e.clave): i for i, (d, e) in enumerate(nodos) if e.categoria in _PERSONAS}
    for i, (d, e) in enumerate(nodos):
        if e.categoria != "documentos" or not e.persona:
            continue
        for j, (d2, e2) in enumerate(nodos):
            if d2 != d and e2.categoria == "documentos" and e2.persona and \
                    _clave_vinculo(e2) == _clave_vinculo(e):
                a, b = persona_idx.get((d, e.persona)), persona_idx.get((d2, e2.persona))
                if a is not None and b is not None:
                    unir(a, b, "mismo documento de identidad")

    grupos: dict[int, Grupo] = {}
    for i, (d, e) in enumerate(nodos):
        r = raiz(i)
        g = grupos.setdefault(r, Grupo([], motivo=motivo.get(r, "")))
        g.miembros.append((d, e))
    return list(grupos.values())


def _es_lugar_conocido(lugar: str, nodos) -> bool:
    """Un valor de la categoría notario solo se trata como lugar (la notaría) si ese mismo texto
    es un domicilio o un registro en algún documento: así no se toma por lugar el nombre del notario."""
    return any(e.categoria in ("domicilios", "registro") and " ".join(plegar(e.valor).split()) == lugar
               for _, e in nodos)


def _sugerir(grupos: list[Grupo]) -> list[Sugerencia]:
    """Parecidos que no son seguros: nombre incompleto o con un carácter distinto."""
    res = []
    candidatos = [g for g in grupos if g.categoria in _PERSONAS + ("sociedades",)]
    for i, a in enumerate(candidatos):
        for b in candidatos[i + 1:]:
            if set(a.documentos()) & set(b.documentos()):
                continue  # solo entre documentos distintos
            if (a.categoria == "sociedades") != (b.categoria == "sociedades"):
                continue
            motivo = _parecido(a, b)
            if motivo:
                res.append(Sugerencia(a, b, motivo))
    return res


def _parecido(a: Grupo, b: Grupo) -> str:
    texto_a = _FORMA.sub("", a.valores[0]) if a.categoria == "sociedades" else a.valores[0]
    texto_b = _FORMA.sub("", b.valores[0]) if b.categoria == "sociedades" else b.valores[0]
    ta, tb = clave_nombre(texto_a), clave_nombre(texto_b)
    comunes = set(ta) & set(tb)
    if len(comunes) >= 2 and (set(ta) <= set(tb) or set(tb) <= set(ta)):
        return "nombre incompleto"
    if len(ta) == len(tb) >= 2:
        pares = list(zip(sorted(ta), sorted(tb)))
        distintos = [(x, y) for x, y in pares if x != y]
        if distintos and len(distintos) <= max(1, len(ta) // 2) and \
                all(len(x) >= 4 and distancia(x, y) <= (2 if len(x) >= 8 else 1) for x, y in distintos):
            return "escritura parecida (posible error de lectura)"
    return ""


# ------------------------------------------------------------------- generación
def rutas_salida(exp: Expediente, carpeta: str | Path) -> list[Path]:
    carpeta = Path(carpeta)
    return [carpeta / f"{a.ruta.stem}_anonimizado.pdf" for a in exp.documentos]


def anonimizar_expediente(exp: Expediente, carpeta: str | Path, progreso=None) -> list[Resultado]:
    """Un PDF anonimizado por documento, con abreviaturas comunes a todo el expediente."""
    abreviador = Abreviador()
    salidas = rutas_salida(exp, carpeta)
    resultados = []
    n = len(exp.documentos)
    for i, (a, salida) in enumerate(zip(exp.documentos, salidas)):
        parcial = (lambda p, i=i: progreso(int((i + p / 100) * 100 / n))) if progreso else None
        resultados.append(anonimizar(a, salida, parcial, abreviador=abreviador))
    return resultados


@dataclass
class FilaExpediente:
    etiqueta: str
    categoria: str
    original: str
    veces: int
    paginas: str
    abreviatura: str = ""
    documentos: str = ""


def correspondencias_expediente(exp: Expediente) -> list[FilaExpediente]:
    return [FilaExpediente(g.etiqueta, g.nombre_categoria, g.valor, g.veces, exp.paginas(g), g.abreviatura,
                           exp.en_documentos(g))
            for g in exp.grupos if g.activa and g.veces]


def exportar_csv_expediente(exp: Expediente, ruta: str | Path) -> Path:
    """La tabla de consulta del expediente: una fila por dato, con sus documentos y páginas."""
    ruta = Path(ruta)
    with ruta.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([f"CONFIDENCIAL - Datos ocultados en el expediente: {', '.join(exp.nombres)}"])
        w.writerow([f"Documentos: {exp.leyenda}"])
        w.writerow(["Etiqueta", "Categoría", "Texto original", "Veces", "Documentos", "Páginas",
                    "Abreviatura en el PDF"])
        for c in correspondencias_expediente(exp):
            w.writerow([c.etiqueta, c.categoria, c.original, c.veces, c.documentos, c.paginas, c.abreviatura])
    return ruta
