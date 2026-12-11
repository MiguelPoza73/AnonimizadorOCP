"""Restaurar un informe: las etiquetas de un Word (.docx) vuelven a ser los datos reales.

El informe lo escribe una IA a partir de los PDF anonimizados, así que contiene las mismas
etiquetas ([PERSONA 1], [NOTARIO 1], [*3]…). La tabla de consulta (.csv) que se guardó al
anonimizar dice qué dato hay detrás de cada una. Se crea una copia del Word con los datos
reales; el informe original no se modifica.

El .docx es un ZIP de XML. Word parte el texto de un párrafo en fragmentos (runs) según el
formato, la corrección ortográfica o el historial de edición, así que una etiqueta puede estar
repartida en varios: "[PERS" + "ONA 1]". Se busca sobre el texto completo de cada párrafo y,
al sustituir, se parte el fragmento para que el dato restaurado quede en uno propio (con el
mismo formato que tenía la etiqueta y, si se pide, resaltado).
"""
from __future__ import annotations

import copy
import csv
import io
import re
import unicodedata
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from .entidades import CATEGORIAS

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
XML = "http://www.w3.org/XML/1998/namespace"
W_P, W_R, W_T, W_RPR = f"{{{W}}}p", f"{{{W}}}r", f"{{{W}}}t", f"{{{W}}}rPr"
MC_FALLBACK = f"{{{MC}}}Fallback"

# Partes del .docx con texto del informe: cuerpo, encabezados, pies, notas y comentarios.
_PARTES = re.compile(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$")

COLOR_RESTAURADO = "D3EFDD"   # verde suave: dato real puesto por el programa
COLOR_DESCONOCIDA = "FFE58F"  # amarillo: etiqueta que no está en la tabla de consulta

# Categorías cuyos datos se escriben con mayúscula inicial si en la escritura estaban en mayúsculas.
_CON_MAYUSCULA_INICIAL = {"personas", "notario", "sociedades", "domicilios"}
# Y estos datos registrales, que son nombres de lugar: "[REGISTRO 1]" = "de ADEJE" → "de Adeje".
_ETIQUETAS_DE_LUGAR = {"REGISTRO", "RESIDENCIA NOTARIO", "NOTARIA"}


# =============================================================== tabla de consulta
@dataclass
class Dato:
    """Una fila de la tabla de consulta."""

    etiqueta: str           # "[PERSONA 1]"
    categoria: str          # clave: "personas"
    original: str           # texto original de la tabla (puede llevar variantes "A / B")
    abreviatura: str = ""   # "[*3]"

    @property
    def nombre_categoria(self) -> str:
        return CATEGORIAS.get(self.categoria, (self.categoria, ""))[0]


def _plegar(texto: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.lower().split())


def clave_etiqueta(texto: str) -> str:
    """Forma comparable de una etiqueta: "[Notaria  1]" y "[NOTARÍA 1]" → "NOTARIA 1"."""
    texto = texto.strip().strip("[]").replace("°", "º")
    texto = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    texto = " ".join(texto.upper().split())
    return re.sub(r"^\*\s+", "*", texto)


def leer_tabla(ruta: str | Path) -> list[Dato]:
    """Lee la tabla de consulta de un documento o de un expediente. Admite que se haya abierto y
    guardado con Excel (otra codificación o separador)."""
    crudo = Path(ruta).read_bytes()
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            texto = crudo.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    lineas = texto.splitlines()
    cabecera = next((i for i, l in enumerate(lineas) if _plegar(l.lstrip('"')).startswith("etiqueta")), None)
    if cabecera is None:
        raise ValueError("El archivo no parece una tabla de consulta del Anonimizador: no tiene la columna "
                         "«Etiqueta». Usa el .csv que se guardó al anonimizar los documentos.")
    separador = max(";,\t", key=lineas[cabecera].count)
    filas = list(csv.reader(io.StringIO("\n".join(lineas[cabecera:])), delimiter=separador))
    columnas = [_plegar(c) for c in filas[0]]

    def col(*nombres: str) -> int | None:
        return next((i for i, c in enumerate(columnas) if c in nombres), None)

    i_et, i_cat, i_orig = col("etiqueta"), col("categoria"), col("texto original", "original")
    i_abr = col("abreviatura en el pdf", "abreviatura", "en el pdf")
    if i_orig is None:
        raise ValueError("La tabla de consulta no tiene la columna «Texto original».")
    por_nombre = {_plegar(v[0]): k for k, v in CATEGORIAS.items()}
    datos = []
    for fila in filas[1:]:
        if len(fila) <= max(i_et, i_orig) or not fila[i_et].strip().startswith("["):
            continue
        cat = _plegar(fila[i_cat]) if i_cat is not None and i_cat < len(fila) else ""
        abr = fila[i_abr].strip() if i_abr is not None and i_abr < len(fila) else ""
        datos.append(Dato(fila[i_et].strip(), por_nombre.get(cat, "manual"), fila[i_orig].strip(), abr))
    if not datos:
        raise ValueError("La tabla de consulta está vacía.")
    return datos


# =============================================================== texto que se escribe
_FORMA_JURIDICA = re.compile(r"^(S\.?L\.?U?|S\.?A\.?U?|S\.?L\.?L|S\.?L\.?P|S\.?C\.?P?|C\.?B|S\.?COOP)\.?,?$", re.I)
_ROMANO = re.compile(r"^(?=[IVXLC]{2,}$)C{0,3}(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_ENLACES = {"de", "del", "la", "las", "los", "y", "e", "el", "da", "das", "do", "dos", "van", "von", "der",
            "di", "en", "a"}


def _tiene_minusculas(texto: str) -> bool:
    return any(c.islower() and c not in "ºª" for c in texto)  # "3º" no cuenta como minúscula


def _capitalizar(s: str) -> str:
    i = next((k for k, c in enumerate(s) if c.isalpha()), len(s))
    return s[:i] + s[i:i + 1].upper() + s[i + 1:].lower()


def _palabra(p: str) -> str:
    """"GARCÍA-PÉREZ" → "García-Pérez"; "O'NEILL" → "O'Neill"; "(ADEJE)" → "(Adeje)"."""
    return "-".join("'".join(_capitalizar(s) for s in trozo.split("'")) for trozo in p.split("-"))


def mayuscula_inicial(texto: str) -> str:
    """"VADIM SKOSYRSKIY LAPTEV" → "Vadim Skosyrskiy Laptev"; "INVERSIONES DEL SUR, S.L." →
    "Inversiones del Sur, S.L.". Solo si el texto está entero en mayúsculas."""
    if not any(c.isalpha() for c in texto) or len(texto.strip()) <= 3:  # abreviaturas sueltas: "IZ", "SN"
        return texto
    # Solo si está en mayúsculas (salvo enlaces ya en minúscula: "de ADEJE").
    if any(_tiene_minusculas(w) and w.strip(",.") not in _ENLACES for w in texto.split()):
        return texto
    salida, primera = [], True
    for p in texto.split(" "):
        trozos = []
        for q in re.split(r"(,)", p):  # "BANCARIA,S.A." → "BANCARIA" "," "S.A."
            nucleo = q.strip(".;:()")
            if not nucleo or q == ",":
                trozos.append(q)
                continue
            if any(c.isdigit() for c in q) or _FORMA_JURIDICA.match(q) or _ROMANO.match(nucleo):
                trozos.append(q)
            elif nucleo.lower() in _ENLACES and nucleo == q and (not primera or q.islower()):
                trozos.append(q.lower())
            else:
                trozos.append(_palabra(q))
            primera = False
        salida.append("".join(trozos))
    return " ".join(salida)


def texto_restaurado(dato: Dato) -> str:
    """El texto que sustituye a la etiqueta: de las formas en que aparecía el dato, la más completa
    (y, a igualdad, la que no está en mayúsculas), con mayúscula inicial en nombres y lugares."""
    formas = [f.strip() for f in dato.original.split(" / ") if f.strip()] or [dato.original]
    # A igualdad, el orden natural ("Juan Pruebas", no "PRUEBAS, JUAN") y la primera forma (la de la escritura).
    elegida = max(enumerate(formas), key=lambda i_f: (len(re.findall(r"\w+", i_f[1])), _tiene_minusculas(i_f[1]),
                                                      "," not in i_f[1], -i_f[0]))[1]
    nombre = re.sub(r" \d+$", "", clave_etiqueta(dato.etiqueta))
    if dato.categoria in _CON_MAYUSCULA_INICIAL or nombre in _ETIQUETAS_DE_LUGAR:
        return mayuscula_inicial(elegida)
    return elegida


# =============================================================== análisis del informe
_ENTRE_CORCHETES = re.compile(r"\[([^\[\]\n]{1,60})\]")
_PARECE_ETIQUETA = re.compile(r"^(\*\d+|[A-ZÑÇ.º/ ]{2,40} \d+)$")
# Nombres de etiqueta del programa: "[PERSONA 9]" sin dato en la tabla se señala; "[ANEXO 1]" no.
_NOMBRES_DEL_PROGRAMA = {
    "PERSONA", "NOTARIO", "NOTARIA", "RESIDENCIA NOTARIO", "DNI", "NIE", "NIF", "PASAPORTE", "PERMISO RESIDENCIA",
    "DOMICILIO", "DIRECCION", "DIRECCION FINCA", "MUNICIPIO", "CP", "SOCIEDAD", "IBAN", "CUENTA", "REF. CATASTRAL",
    "REGISTRO", "TOMO", "LIBRO", "FOLIO", "FINCA", "FINCA Nº", "INSCRIPCION", "IDUFIR", "CSV", "Nº PROTOCOLO",
    "CUV", "CODIGO NOTARIA", "FECHA", "MATRICULA", "TELEFONO", "EMAIL", "OCULTO",
    "COPIA DE DOCUMENTO DE IDENTIDAD"}


@dataclass
class Fila:
    """Una etiqueta encontrada en el informe y lo que la sustituye (editable en la revisión)."""

    etiqueta: str            # como en la tabla de consulta: "[PERSONA 1]" o "[*3]"
    dato: Dato | None        # None: la etiqueta no está en la tabla de consulta
    sustituto: str
    veces: int = 0
    activa: bool = True

    @property
    def abreviatura_de(self) -> str:
        """"[REGISTRO 1]" si la fila es la abreviatura [*n] de esa etiqueta."""
        return self.dato.etiqueta if self.dato and self.etiqueta != self.dato.etiqueta else ""


@dataclass
class Restauracion:
    ruta: Path                     # informe (.docx)
    ruta_tabla: Path               # tabla de consulta (.csv)
    datos: list[Dato]
    filas: list[Fila] = field(default_factory=list)  # en el orden en que aparecen en el informe
    sin_corchetes: list[str] = field(default_factory=list)  # avisos: "la persona 2" sin corchetes
    parrafos: int = 0

    @property
    def conocidas(self) -> list[Fila]:
        return [f for f in self.filas if f.dato]

    @property
    def desconocidas(self) -> list[Fila]:
        return [f for f in self.filas if not f.dato]

    @property
    def avisos(self) -> list[str]:
        avisos = [f"{f.etiqueta} no está en la tabla de consulta (la IA pudo inventarla o la tabla es de otro "
                  "documento): se deja tal cual, resaltada en amarillo." for f in self.desconocidas]
        return avisos + self.sin_corchetes


def _mapa(datos: list[Dato]) -> dict[str, tuple[str, Dato]]:
    """clave → (etiqueta tal como se muestra, dato). Incluye las abreviaturas [*n]."""
    mapa: dict[str, tuple[str, Dato]] = {}
    for d in datos:
        mapa.setdefault(clave_etiqueta(d.etiqueta), (d.etiqueta, d))
        if d.abreviatura:
            mapa.setdefault(clave_etiqueta(d.abreviatura), (d.abreviatura, d))
    return mapa


def _abrir(ruta: Path) -> zipfile.ZipFile:
    if ruta.suffix.lower() == ".doc":
        raise ValueError("Es un .doc antiguo. Ábrelo en Word y guárdalo como .docx (Archivo › Guardar como).")
    try:
        z = zipfile.ZipFile(ruta)
        z.getinfo("word/document.xml")
        return z
    except (zipfile.BadZipFile, KeyError) as e:
        raise ValueError(f"«{ruta.name}» no es un documento de Word (.docx) válido.") from e


def _partes(z: zipfile.ZipFile) -> list[str]:
    return [n for n in z.namelist() if _PARTES.match(n)]


def _parrafo(t) -> object:
    return next(t.iterancestors(W_P), None)


def _textos(p) -> list:
    """Elementos w:t del párrafo (sin los de párrafos anidados, como los de un cuadro de texto)."""
    return [t for t in p.iter(W_T) if _parrafo(t) is p]


def _texto_parrafo(p) -> str:
    return "".join(t.text or "" for t in _textos(p))


def _cuenta(p) -> bool:
    """Los cuadros de texto se guardan dos veces (versión moderna y de compatibilidad): solo se cuenta una."""
    return not any(a.tag == MC_FALLBACK for a in p.iterancestors())


def _nombre(clave: str) -> str:
    """"DNI PERSONA 1" → "DNI PERSONA"."""
    return re.sub(r" \d+$", "", clave)


def _coincidencias(texto: str, mapa: dict) -> list[tuple[int, int, str, Dato | None]]:
    """(inicio, fin, etiqueta, dato) de cada etiqueta entre corchetes: las de la tabla y las que tienen
    forma de etiqueta del programa pero no están en ella ("[PERSONA 9]")."""
    nombres = {_nombre(c) for c in mapa} | _NOMBRES_DEL_PROGRAMA
    res = []
    for m in _ENTRE_CORCHETES.finditer(texto):
        clave = clave_etiqueta(m.group(1))
        if clave in mapa:
            etiqueta, dato = mapa[clave]
            res.append((m.start(), m.end(), etiqueta, dato))
        elif _PARECE_ETIQUETA.match(clave) and (clave.startswith("*") or _nombre(clave) in nombres
                                                 or _nombre(clave).split(" ")[-1] in nombres):
            res.append((m.start(), m.end(), f"[{clave}]", None))
    return res


def _patron_sin_corchetes(mapa: dict) -> re.Pattern | None:
    nombres = sorted({_nombre(c) for c in mapa if not c.startswith("*")}, key=len, reverse=True)
    if not nombres:
        return None
    return re.compile(r"(?<![\w\[])(" + "|".join(re.escape(n) for n in nombres) + r")\s+(\d+)(?![\w\]])")


def analizar_informe(ruta_docx: str | Path, ruta_csv: str | Path) -> Restauracion:
    ruta_docx, ruta_csv = Path(ruta_docx), Path(ruta_csv)
    datos = leer_tabla(ruta_csv)
    mapa = _mapa(datos)
    sin_corchetes = _patron_sin_corchetes(mapa)
    rest = Restauracion(ruta_docx, ruta_csv, datos)
    filas: dict[str, Fila] = {}
    with _abrir(ruta_docx) as z:
        for parte in _partes(z):
            raiz = etree.fromstring(z.read(parte))
            for p in raiz.iter(W_P):
                if not _cuenta(p):
                    continue
                texto = _texto_parrafo(p)
                if not texto.strip():
                    continue
                rest.parrafos += 1
                encontradas = _coincidencias(texto, mapa)
                for _, _, etiqueta, dato in encontradas:
                    fila = filas.get(etiqueta)
                    if fila is None:
                        fila = filas[etiqueta] = Fila(etiqueta, dato, texto_restaurado(dato) if dato else "",
                                                      activa=dato is not None)
                    fila.veces += 1
                if sin_corchetes:
                    for m in sin_corchetes.finditer(_plegar_mayus(texto)):
                        if any(a <= m.start() < b for a, b, _, _ in encontradas):
                            continue
                        if clave_etiqueta(f"{m.group(1)} {m.group(2)}") in mapa:
                            ini = max(0, m.start() - 30)
                            contexto = texto[ini:m.end() + 30].strip()
                            rest.sin_corchetes.append(
                                f"«{texto[m.start():m.end()]}» parece una etiqueta escrita sin corchetes "
                                f"(«…{contexto}…»): no se sustituye, revísala.")
    rest.filas = list(filas.values())
    return rest


def _plegar_mayus(texto: str) -> str:
    """Mayúsculas sin tildes con la misma longitud que el texto (para conservar las posiciones)."""
    def uno(c: str) -> str:
        r = clave_etiqueta(c) if c.strip() else c
        return r if len(r) == 1 else c
    return "".join(uno(c) for c in texto)


# =============================================================== escritura del informe
@dataclass
class ResultadoRestauracion:
    ruta_salida: Path
    sustituciones: int
    pendientes: list[str]          # etiquetas marcadas que siguen en el informe (no debería haber)
    desconocidas: list[str]        # etiquetas que no estaban en la tabla (resaltadas en amarillo)

    @property
    def correcto(self) -> bool:
        return not self.pendientes


def ruta_restaurada_por_defecto(ruta_docx: Path) -> Path:
    return ruta_docx.with_name(f"{ruta_docx.stem}_restaurado.docx")


def _preservar(t) -> None:
    t.set(f"{{{XML}}}space", "preserve")


def _partir(t, posicion: int) -> None:
    """Parte el run de `t` para que el texto desde `posicion` empiece un run nuevo con el mismo formato."""
    r = t.getparent()
    texto = t.text or ""
    nuevo = etree.Element(W_R, attrib=dict(r.attrib))
    rpr = r.find(W_RPR)
    if rpr is not None:
        nuevo.append(copy.deepcopy(rpr))
    resto = etree.SubElement(nuevo, W_T)
    resto.text = texto[posicion:]
    _preservar(resto)
    t.text = texto[:posicion]
    _preservar(t)
    hijos = list(r)
    for h in hijos[hijos.index(t) + 1:]:
        nuevo.append(h)
    r.addnext(nuevo)


# Orden de los elementos de formato de un run (el esquema de Word lo exige): el sombreado va antes que estos.
_DESPUES_DE_SHD = {f"{{{W}}}{n}" for n in ("fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout",
                                          "specVanish", "oMath", "rPrChange")}


def _sombrear(r, color: str) -> None:
    rpr = r.find(W_RPR)
    if rpr is None:
        rpr = etree.Element(W_RPR)
        r.insert(0, rpr)
    for viejo in rpr.findall(f"{{{W}}}shd") + rpr.findall(f"{{{W}}}highlight"):
        rpr.remove(viejo)
    shd = etree.Element(f"{{{W}}}shd", {f"{{{W}}}val": "clear", f"{{{W}}}color": "auto", f"{{{W}}}fill": color})
    siguiente = next((h for h in rpr if h.tag in _DESPUES_DE_SHD), None)
    if siguiente is not None:
        siguiente.addprevious(shd)
    else:
        rpr.append(shd)


def _sustituir(p, ini: int, fin: int, texto: str, color: str | None) -> None:
    """Sustituye los caracteres [ini, fin) del párrafo por `texto`, en un run propio."""
    for pos in (fin, ini):  # primero el final, para que las posiciones del inicio no cambien
        acum = 0
        for t in _textos(p):
            largo = len(t.text or "")
            if largo and acum <= pos < acum + largo:
                _partir(t, pos - acum)
                break
            acum += largo
    acum, primero = 0, None
    for t in _textos(p):
        largo = len(t.text or "")
        if largo and ini <= acum and acum + largo <= fin:
            if primero is None:
                primero = t
                t.text = texto
                _preservar(t)
            else:
                t.text = ""
        acum += largo
    if primero is not None and color:
        _sombrear(primero.getparent(), color)


def restaurar(rest: Restauracion, ruta_salida: str | Path, resaltar: bool = True) -> ResultadoRestauracion:
    """Escribe una copia del informe con los datos reales y la comprueba."""
    ruta_salida = Path(ruta_salida)
    if ruta_salida.resolve() == rest.ruta.resolve():
        raise ValueError("El informe restaurado no puede sustituir al original.")
    mapa = _mapa(rest.datos)
    filas = {f.etiqueta: f for f in rest.filas}
    sustituciones = 0
    with _abrir(rest.ruta) as z:
        partes = set(_partes(z))
        salida = io.BytesIO()
        with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as nuevo:
            for info in z.infolist():
                contenido = z.read(info.filename)
                if info.filename in partes:
                    raiz = etree.fromstring(contenido)
                    for p in list(raiz.iter(W_P)):
                        for ini, fin, etiqueta, _ in reversed(_coincidencias(_texto_parrafo(p), mapa)):
                            fila = filas.get(etiqueta)
                            if fila is None:
                                continue
                            if fila.dato is None:
                                if resaltar:
                                    _sustituir(p, ini, fin, _texto_parrafo(p)[ini:fin], COLOR_DESCONOCIDA)
                            elif fila.activa:
                                _sustituir(p, ini, fin, fila.sustituto, COLOR_RESTAURADO if resaltar else None)
                                sustituciones += _cuenta(p)
                    contenido = etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)
                nuevo.writestr(info, contenido)
    ruta_salida.write_bytes(salida.getvalue())

    # Verificación: se vuelve a leer el informe generado.
    quedan = {f.etiqueta for f in analizar_informe(ruta_salida, rest.ruta_tabla).filas}
    pendientes = [f.etiqueta for f in rest.filas if f.dato and f.activa and f.etiqueta in quedan]
    return ResultadoRestauracion(ruta_salida, sustituciones, pendientes, [f.etiqueta for f in rest.desconocidas])


def texto_docx(ruta: str | Path) -> str:
    """Todo el texto del informe (para pruebas y comprobaciones)."""
    with _abrir(Path(ruta)) as z:
        return "\n".join(_texto_parrafo(p) for parte in _partes(z)
                         for p in etree.fromstring(z.read(parte)).iter(W_P) if _cuenta(p))


def describir_informe(ruta: str | Path) -> str:
    """"23 etiquetas distintas" (con forma de etiqueta del programa), para mostrar al cargar el informe."""
    with _abrir(Path(ruta)) as z:
        claves = {clave_etiqueta(m.group(1)) for parte in _partes(z)
                  for p in etree.fromstring(z.read(parte)).iter(W_P) if _cuenta(p)
                  for m in _ENTRE_CORCHETES.finditer(_texto_parrafo(p))}
    n = len({c for c in claves if _PARECE_ETIQUETA.match(c) and (c.startswith("*") or _nombre(c) in
             _NOMBRES_DEL_PROGRAMA or _nombre(c).split(" ")[-1] in _NOMBRES_DEL_PROGRAMA)})
    if not n:
        return "No se han encontrado etiquetas como [PERSONA 1] en el informe."
    return f"{n} etiqueta{'s' if n != 1 else ''} distinta{'s' if n != 1 else ''} encontrada{'s' if n != 1 else ''}"


def describir_tabla(ruta: str | Path) -> str:
    """"12 datos · expediente: escritura.pdf, hoja.pdf" para mostrar al cargar la tabla."""
    datos = leer_tabla(ruta)
    origen = ""
    with open(ruta, encoding="utf-8-sig", errors="replace") as f:
        primera = f.readline().strip().strip('"').split(";")[0]
    for prefijo, nombre in (("CONFIDENCIAL - Datos ocultados en el expediente: ", "expediente: "),
                            ("CONFIDENCIAL - Datos ocultados en ", "")):
        if primera.startswith(prefijo):
            origen = " · " + nombre + primera[len(prefijo):]
            break
    return f"{len(datos)} datos{origen}"
