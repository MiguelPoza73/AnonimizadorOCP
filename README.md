# Anonimizador de Escrituras

Aplicación de escritorio para Windows que recibe una escritura notarial o una **hoja de cotejo** en PDF y
devuelve **el mismo PDF anonimizado**: los datos sensibles se **eliminan realmente del archivo** (no se tapan con un recuadro) y en
su lugar aparece una etiqueta:

| Dato | Se sustituye por |
|---|---|
| Comparecientes | `PARTE A`, `PARTE B` (o `PARTE B1`, `PARTE B2` si hay varios en un lado) |
| Cónyuges, administradores, representantes, anteriores titulares | `[PERSONA 1]`, `[PERSONA 2]`… |
| Notario | `[NOTARIO]` |
| Fechas (en número o en letra) | `[FECHA]` — se conservan las de leyes y sentencias citadas y las de nacimiento |
| DNI / NIE / NIF / pasaporte | `[DNI PARTE A]`, `[NIE PARTE B]`, `[NIF]`… |
| IBAN / cuenta | `[IBAN]`, `[CUENTA]` |
| Matrículas de vehículos | `[MATRÍCULA]` |
| Referencia catastral | `[REF. CATASTRAL]` |
| Registro, tomo, libro, folio, finca, inscripción, IDUFIR, CSV, nº de protocolo | `[REGISTRO]`, `[TOMO]`, `[IDUFIR]`, `[CSV]`… |
| Domicilios, vecindad, situación de la finca | `[DOMICILIO PARTE A]`, `[MUNICIPIO 1]`, `[DIRECCIÓN FINCA]` |
| Sociedades y entidades bancarias (por su forma jurídica: S.A., S.L., S.L.U., Sociedad Limitada…), teléfonos, correos | `[SOCIEDAD 1]`, `[TELÉFONO]`, `[EMAIL]` |

El mismo dato recibe siempre la misma etiqueta en todo el documento, y también se sustituyen las
menciones abreviadas (por ejemplo, "el señor GARCÍA PÉREZ" pasa a ser `PARTE A`).

## Uso (usuarios)

**Descarga directa de la última versión** (estos enlaces apuntan siempre a la más reciente):

- ⬇️ [**AnonimizadorEscrituras.zip**](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.zip) (recomendado)
- ⬇️ [AnonimizadorEscrituras.exe](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.exe)

Novedades de cada versión en [Releases](https://github.com/MiguelPoza73/AnonimizadorOCP/releases).

1. Descarga el `.zip`, descomprímelo (clic derecho → *Extraer todo*) y ejecuta `AnonimizadorEscrituras.exe`.
   No hace falta instalar nada (ni Python ni librerías): todo va dentro del ejecutable. **Para actualizar**,
   descarga la versión nueva y sustituye el `.exe` anterior: los ajustes se conservan.
2. Ábrelo, arrastra la escritura a la ventana (o pulsa *Seleccionar PDF…*).
3. **Revisa** la tabla: desmarca lo que no deba ocultarse, cambia el texto sustituto con doble clic o
   añade términos que falten con *+ Añadir término*.
4. Pulsa *Generar PDF anonimizado*. Por defecto se guarda como `<nombre>_anonimizado.pdf`; el original nunca se modifica.
5. La aplicación **verifica** el PDF generado y avisa si algún dato marcado siguiera presente.
6. En la pantalla final verás **qué hay detrás de cada etiqueta** (quién es `[PERSONA 1]`, qué es `[CP]`…).
   Es una tabla de consulta: el PDF anonimizado es irreversible y no permite recuperar los datos.
   - *Volver a revisar* te devuelve a la tabla de revisión sin crear nada. Solo si cambias algo y pulsas otra
     vez *Generar PDF anonimizado* se crea un PDF nuevo.
   - *Guardar tabla (Excel)…* la guarda en un `.csv` aparte. Contiene los datos reales: no lo envíes junto
     con el PDF anonimizado.

Todo se procesa en el propio equipo: la aplicación no se conecta a internet.

> **Si el navegador o Windows bloquean el programa.** El ejecutable no tiene firma digital y aún lo han
> descargado pocas personas, así que los navegadores y Windows lo tratan con desconfianza. Es un aviso
> genérico, no una detección concreta.
>
> - **Chrome o Edge bloquean la descarga**: abre `chrome://downloads` (en Edge, `edge://downloads`), busca el
>   archivo y pulsa *Conservar* (o *⋮ → Descargar archivo no seguro*). Con el `.zip` esto ocurre mucho menos.
> - **Windows SmartScreen** ("Windows protegió su PC"): pulsa *Más información → Ejecutar de todas formas*.
> - **El antivirus corporativo lo pone en cuarentena**: pide a IT que lo autorice. La solución definitiva es
>   firmar el ejecutable con un certificado de firma de código.

### Limitaciones de la versión 0.2

- Solo se trata el **texto digital**. Las páginas escaneadas se señalan como aviso y deben revisarse a mano
  (el OCR llegará en una versión posterior).
- La detección se basa en las fórmulas habituales de las escrituras. **Revisa siempre la tabla** antes de
  generar: es la garantía final.

## Cómo funciona

El proceso completo ocurre en cinco fases, todas en local:

```
 PDF original
     │
     ▼
 1. EXTRACCIÓN ──────► texto completo + posición exacta (página, x, y, tamaño) de cada carácter
     │
     ▼
 2. DETECCIÓN ───────► reglas por tipo de dato (anclas notariales + patrones + validación)
     │
     ▼
 3. CONSOLIDACIÓN ───► agrupa, etiqueta de forma consistente y propaga a todo el documento
     │
     ▼
 4. REVISIÓN HUMANA ─► el usuario confirma, desmarca, edita o añade términos
     │
     ▼
 5. REDACCIÓN + VERIFICACIÓN ─► borra el texto, escribe la etiqueta, limpia metadatos y comprueba
     │
     ▼
 PDF anonimizado (<nombre>_anonimizado.pdf)
```

### 1. Extracción del texto con coordenadas

Las escrituras suelen estar **justificadas palabra a palabra**: cada palabra es un objeto de texto
independiente dentro del PDF, así que la noción de "línea" que da el propio PDF no es fiable.
`core/documento.py` recoge todos los glifos (caracteres dibujados) de cada página, los agrupa por línea base,
los ordena por posición horizontal y **reconstruye los espacios** a partir de la separación real entre
caracteres. También:

- elimina la "negrita simulada" (el mismo carácter impreso dos veces casi en el mismo sitio);
- descarta los números de página de cabecera y pie, para que una frase que sigue en la página siguiente no
  quede cortada;
- genera una versión "plegada" del texto (minúsculas, sin tildes) con la misma longitud, para buscar sin
  importar mayúsculas ni acentos.

Así cada carácter del texto sabe en qué página y en qué rectángulo está, y cualquier dato detectado se puede
localizar exactamente en el PDF, aunque ocupe varias líneas o páginas.

### 2. Detección

Cada tipo de dato tiene su detector en `core/detectores/`. Aprovechan que el lenguaje notarial es muy
formulario:

- **Notario**: "Ante mí, *NOMBRE*, Notario…", "el Notario Don *NOMBRE*", "como sustituto de su compañero…".
- **Comparecientes**: se localiza el bloque entre `COMPARECEN` e `INTERVIENEN`/`EXPONEN` y se divide en lados
  por "De una parte" / "Y de otra". Cada lado es una letra (`PARTE A`, `PARTE B`…). Quien aparece tras
  "casado con" se trata como cónyuge (`[PERSONA n]`), no como parte. El DNI y el domicilio que siguen a cada
  compareciente se vinculan a él (`[DNI PARTE A]`).
- **Otras personas**: cualquier nombre precedido de Don/Doña/D./Dª/Sr./Sra., los administradores y
  representantes ("su apoderado, *NOMBRE*", "Administrador único: *NOMBRE*") y los colindantes ("linda con la
  de *NOMBRE*"). "*A* y *B*" se separa en dos personas si ambas tienen nombre y apellido.
- **Identificadores** con **validación matemática** para evitar falsos positivos: letra de control del
  DNI/NIE, dígito de control del CIF, módulo 97 del IBAN, dígitos de control del CCC, estructura de 20
  caracteres de la referencia catastral.
- **Fechas** en número y en letra ("veintiocho de noviembre de dos mil veintiséis"). Se ignoran las que
  pertenecen a una norma o sentencia citada en la misma frase (Ley, Real Decreto, BOE, STS…) y las de
  nacimiento.
- **Datos registrales**: Registro de la Propiedad, tomo, libro, folio, finca, inscripción, IDUFIR/CRU,
  CSV/código de verificación, número de protocolo (también de escrituras citadas), hoja del Registro
  Mercantil, número del papel notarial y plaza del notario ("En Alicante, mi residencia").
- **Domicilios**: "con domicilio en…", "vecino de…", "finca sita en…", "ubicación es en…", y cualquier
  "Calle/Avenida/Plaza… *Nombre*, número N", cortando en el punto final real (sin confundirlo con
  abreviaturas como "Avda." o "nº.") o en el siguiente encabezado en mayúsculas.
- **Sociedades**: por su forma jurídica (S.A., S. L., SLU, S.A.U., Sociedad Limitada, Cooperativa de
  Crédito…) y bancos y cajas aunque se citen sin ella. Se conservan Banco de España y similares.
- **Matrículas, permisos de residencia, pasaportes, teléfonos y correos.**
- **Hojas de cotejo** (`core/detectores/formulario.py`): son formularios, así que no se leen como texto
  sino por geometría. Cada casilla (rectángulo blanco o con borde) se empareja con su rótulo, encima o a
  la izquierda, y el rótulo decide: Notaría, Notario, CC, CUV, Nº de protocolo, fechas de autorización y
  adquisición, Vendedor/Comprador/Acreedor/Deudor/Hipotecante/Poderdante/Apoderado/Nombre/Razón social,
  documento, CP, nombre de vía, número, planta, puerta, municipio, provincia, datos registrales… Se
  conservan los rótulos, el tipo de vía, la nacionalidad, los importes y la fecha de nacimiento.

Los huecos de plantilla (`*`, "la calle *") se descartan.

### 3. Consolidación y propagación

`core/analizador.py` une los hallazgos en **entidades** (un mismo dato = una entidad). Después:

- **Propaga**: busca cada valor en todo el documento, también sus variantes abreviadas (apellidos,
  nombre + primer apellido), para que ninguna mención quede sin sustituir. Si dos personas comparten
  apellidos, esa variante se descarta por ambigua.
- **Numera** las etiquetas genéricas por orden de aparición (`[PERSONA 1]`, `[PERSONA 2]`).
- **Resuelve solapes**: si dos datos se pisan, gana el más largo y se amplía para cubrir ambos, de modo que
  nunca queda un fragmento a la vista.

### 4. Revisión

La interfaz muestra la tabla de entidades con su categoría, texto original, sustituto, número de
apariciones y páginas. Nada se modifica hasta que el usuario pulsa *Generar*.

### 5. Redacción y verificación

`core/redactor.py` usa la **redacción nativa de PyMuPDF**: los caracteres se eliminan del flujo de contenido
del PDF (no se dibuja un recuadro encima), así que el dato no se puede recuperar copiando el texto ni con
herramientas de edición. Después:

- escribe la etiqueta en Courier (la tipografía de las escrituras), alineada con la línea base original y
  ajustando el tamaño al hueco disponible;
- vacía metadatos y XMP, y elimina anotaciones, formularios, adjuntos y marcadores;
- guarda con recolección de basura (`garbage=4`), para que no queden objetos antiguos dentro del archivo;
- comprueba que ningún carácter que no debía tocarse se ha movido o borrado.

Por último, `core/verificador.py` **vuelve a leer el PDF generado** y comprueba que ningún dato marcado sigue
presente en el texto ni en los metadatos. Si quedara alguno, la aplicación lo muestra en rojo.

## Herramientas empleadas

| Herramienta | Uso |
|---|---|
| [Python 3.12](https://www.python.org/) | Lenguaje de la aplicación |
| [PyMuPDF](https://pymupdf.readthedocs.io/) (MuPDF) | Lectura del PDF con coordenadas de cada carácter, redacción real del texto, escritura de etiquetas y limpieza de metadatos |
| [PySide6](https://doc.qt.io/qtforpython/) (Qt 6) | Interfaz gráfica: ventana, arrastrar y soltar, tabla de revisión, trabajo en segundo plano (`QThread`) |
| Qt Style Sheets (`tema.qss`) | Estética de la interfaz: paleta azul, tarjetas, chips y botones |
| `re`, `unicodedata` (biblioteca estándar) | Patrones de detección y normalización de mayúsculas y tildes |
| [PyInstaller](https://pyinstaller.org/) | Empaquetado en un único `.exe` que incluye Python y todas las librerías |
| [Pillow](https://python-pillow.org/) | Generación del icono `.ico` multirresolución (solo en desarrollo) |
| [pytest](https://pytest.org/) | Tests unitarios y de extremo a extremo con escrituras ficticias |
| [GitHub Actions](https://docs.github.com/actions) | Integración continua: tests, construcción del `.exe`, prueba de humo y publicación en Releases |

## Desarrollo

```powershell
git clone https://github.com/MiguelPoza73/AnonimizadorOCP.git
cd AnonimizadorOCP
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m anonimizador          # abrir la aplicación
.\.venv\Scripts\python -m pytest                # tests
.\.venv\Scripts\python tests\generar_fixtures.py ejemplo.pdf   # escritura ficticia de prueba
```

Modo sin interfaz (útil para pruebas): `AnonimizadorEscrituras.exe --anonimizar entrada.pdf [salida.pdf]`
(código de salida 0 = correcto, 1 = error, 2 = datos pendientes tras la verificación).

### Estructura

```
src/anonimizador/
  core/documento.py      Texto del PDF con la posición de cada carácter (tolera texto justificado palabra a palabra)
  core/detectores/       Reglas por tipo de dato (personas, fechas, identificadores, registro…)
                         y formulario.py para las hojas de cotejo
  core/analizador.py     Combina detectores, etiqueta de forma consistente y propaga a todo el documento
  core/correspondencias.py  Tabla de consulta etiqueta → dato real y exportación a CSV
  core/redactor.py       Elimina el texto (redacción real de PyMuPDF), escribe etiquetas y limpia metadatos
  core/verificador.py    Comprueba sobre el PDF final que no queda ningún dato
  gui/                   Interfaz PySide6 (tema.qss = estilo visual)
tests/                   Tests y generador de escrituras ficticias
```

### Publicar una versión

1. Actualiza la versión en `src/anonimizador/__init__.py` y `version_info.txt`.
2. `git tag vX.Y.Z && git push origin vX.Y.Z`
3. GitHub Actions ejecuta los tests, construye el `.exe`, lo prueba y lo adjunta al Release.

Para construirlo en local: `.\.venv\Scripts\pyinstaller anonimizador.spec` → `dist\AnonimizadorEscrituras.exe`.

> **Nunca subas escrituras reales al repositorio.** `.gitignore` excluye todos los PDF salvo la plantilla
> vacía de `tests/datos`.

### Licencias

Usa [PyMuPDF](https://pymupdf.readthedocs.io/) (AGPL-3.0) y [PySide6](https://doc.qt.io/qtforpython/) (LGPL-3.0).
Para uso interno no plantea problemas. Distribuir el ejecutable fuera de la empresa con el código cerrado
requeriría una licencia comercial de PyMuPDF.
