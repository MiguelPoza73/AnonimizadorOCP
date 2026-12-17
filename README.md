# Anonimizador de Escrituras Notariales

Aplicación de escritorio para Windows que recibe **uno o varios documentos** en PDF (escrituras notariales,
hojas de cotejo e informes del OCP) y devuelve **los mismos PDF anonimizados**. Los datos sensibles se **eliminan realmente del
archivo** (no se tapan con un recuadro) y en su lugar aparece una etiqueta. Si se cargan varios documentos de
una misma operación, el programa **relaciona los datos entre ellos**: la misma persona, sociedad, documento
de identidad o dirección lleva **la misma etiqueta en todos los documentos**.

Después, un **informe en Word** escrito con esas etiquetas se puede **restaurar** con la misma aplicación:
cambia cada `[PERSONA 1]`, `[NOTARIO 1]`… por el dato real usando la tabla de consulta que se guardó al
anonimizar. Ver [Restaurar un informe](#restaurar-un-informe).

Todo el proceso se hace en el propio equipo: la aplicación no se conecta a internet.

![Cada dato del texto se resalta y se sustituye por su etiqueta: el notario por [NOTARIO 1], las personas por [PERSONA 1] y [PERSONA 2], el DNI, el domicilio, la fecha, la referencia catastral y la cuenta por sus etiquetas. El importe se conserva.](docs/assets/como_funciona.gif)


| Dato | Se sustituye por |
|---|---|
| Personas: comparecientes, cónyuges, administradores, apoderados, representantes, anteriores titulares, colindantes | `[PERSONA 1]`, `[PERSONA 2]`… |
| Notario, notaría y plaza del notario (también el recuadro del notario arriba a la derecha de la primera página) | `[NOTARIO 1]`, `[NOTARÍA 1]`, `[RESIDENCIA NOTARIO 1]` |
| DNI, NIE, NIF, pasaporte, permiso de residencia | `[DNI PERSONA 1]`, `[NIE PERSONA 2]`, `[NIF 1]`, `[PASAPORTE 1]` |
| Domicilios, direcciones, municipio, código postal | `[DOMICILIO PERSONA 1]`, `[DIRECCIÓN FINCA 1]`, `[MUNICIPIO 1]`, `[CP 1]` |
| Sociedades y bancos (S.A., S.L., S.L.U., Sociedad Limitada, Banco…, Caja…), también entre comillas | `[SOCIEDAD 1]` |
| IBAN y cuentas | `[IBAN 1]`, `[CUENTA 1]` |
| Referencia catastral | `[REF. CATASTRAL 1]` |
| Registro, tomo, libro, folio, finca, inscripción, IDUFIR, CSV, nº de protocolo | `[REGISTRO 1]`, `[TOMO 1]`, `[FINCA Nº 1]`, `[Nº PROTOCOLO 1]`… |
| Códigos de la hoja de cotejo | `[CUV 1]`, `[CÓDIGO NOTARÍA 1]` |
| Fechas (en número o en letra) | `[FECHA 1]`, `[FECHA 2]`… |
| Matrículas, teléfonos, correos electrónicos, páginas web | `[MATRÍCULA 1]`, `[TELÉFONO 1]`, `[EMAIL 1]`, `[WEB 1]` |
| Informes: números de expediente, asunto y referencia | `[EXPEDIENTE 1]`, `[Nº ASUNTO 1]`, `[REFERENCIA 1]` |
| Informes: países, regiones y ciudades | `[LUGAR 1]` |
| Copias de documentos de identidad escaneadas | `[COPIA DE DOCUMENTO DE IDENTIDAD 1]` (página entera) |

**Cada dato tiene su propia etiqueta** `[TIPO n]`, numerada por orden de aparición, y ningún otro dato la
comparte: `[FECHA 1]` y `[FECHA 2]` son fechas distintas. El DNI y el domicilio de cada compareciente llevan
su número de persona (`[DNI PERSONA 1]` es el DNI de `[PERSONA 1]`). Cuando la etiqueta no cabe en un hueco
pequeño del PDF (una casilla de la hoja de cotejo, un folio), se escribe una abreviatura también única,
`[*1]`, `[*2]`…, que aparece en la tabla de consulta junto a su etiqueta.

**Se conservan a propósito:** las fechas de nacimiento (salvo en los informes), las fechas y números de leyes y sentencias citadas,
los importes, la nacionalidad, el tipo de vía (CALLE, AVENIDA…) y los rótulos de las hojas de cotejo.

El mismo dato recibe siempre la misma etiqueta en todo el documento, y también se sustituyen las
menciones abreviadas (por ejemplo, "el señor GARCÍA PÉREZ" pasa a ser `[PERSONA 1]`). Con varios
documentos, la etiqueta también es la misma en todos ellos aunque el dato esté escrito de otra forma: si
"Juan Benito Gutiérrez" es `[PERSONA 1]` en la escritura, "BENITO GUTIERREZ, JUAN" también es `[PERSONA 1]`
en la hoja de cotejo. Ver [Varios documentos de la misma operación](#varios-documentos-de-la-misma-operación-expediente).

## Uso

### Descarga

No hay que instalar nada: es un único archivo ejecutable que ya incluye todo lo necesario.

| Archivo | Enlace (siempre apunta a la última versión) |
|---|---|
| **AnonimizadorEscrituras.zip** (recomendado) | [Descargar .zip](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.zip) |
| AnonimizadorEscrituras.exe | [Descargar .exe](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.exe) |

1. Descarga el `.zip` y búscalo en la carpeta **Descargas**.
2. Clic derecho sobre él → **Extraer todo…** → **Extraer**.
3. Haz doble clic en **`AnonimizadorEscrituras.exe`**.

![Descarga desde la página de la versión en GitHub: se descarga el .zip, se abre desde la carpeta de descargas, se pulsa dos veces sobre el programa, se acepta el aviso de Windows (Más información, Ejecutar de todas formas) y se abre el Anonimizador.](docs/assets/demo_0_descargar.gif)

<sub>La primera vez Windows muestra el aviso azul "Windows protegió su PC": pulsa *Más información* → *Ejecutar de todas formas*.</sub>

Las novedades de cada versión están en [Releases](https://github.com/MiguelPoza73/AnonimizadorOCP/releases).

> **Si el navegador o Windows bloquean el programa.** El ejecutable no tiene firma digital y aún lo han
> descargado pocas personas, así que los navegadores y Windows lo tratan con desconfianza. Es un aviso
> genérico, no una detección concreta.
>
> | Aviso | Qué hacer |
> |---|---|
> | Chrome bloquea la descarga | Abre `chrome://downloads`, busca el archivo y pulsa *Conservar*. |
> | Edge bloquea la descarga | Abre `edge://downloads`, pulsa *⋯* → *Conservar* → *Mostrar más* → *Conservar de todas formas*. |
> | "Windows protegió su PC" (SmartScreen) | Pulsa *Más información* → *Ejecutar de todas formas*. Solo la primera vez. |
> | El antivirus de la empresa lo pone en cuarentena | Pide a informática que lo autorice. |
>
> Con el `.zip` los bloqueos ocurren mucho menos que con el `.exe` suelto.

### Flujo de trabajo

El trabajo completo tiene tres pasos: **anonimizar** los documentos de la operación, **redactar el
informe** a partir de los PDF anonimizados y **restaurar** ese informe con los datos reales. La
aplicación hace el primero y el tercero; el informe se escribe fuera de ella (en Word, a mano o con otra
herramienta), usando solo las etiquetas.

```mermaid
flowchart LR
    A["Documentos de la operación<br/>(PDF: escrituras, hojas de cotejo,<br/>informes del OCP)"] --> B["<b>1 · Anonimizar</b><br/>en la aplicación"]
    B --> C["PDF anonimizados<br/>con [PERSONA 1], [NOTARIO 1]…"]
    B --> D["Tabla de consulta (.csv)<br/>qué hay detrás de cada etiqueta"]
    C --> E["<b>2 · Redactar el informe</b><br/>en Word, fuera de la aplicación,<br/>usando las etiquetas"]
    E --> F["Informe (.docx)<br/>con etiquetas"]
    F --> G["<b>3 · Restaurar</b><br/>en la aplicación"]
    D --> G
    G --> H["Informe restaurado (.docx)<br/>con los datos reales"]
    classDef confidencial fill:#FDECEA,stroke:#C0392B,color:#7B241C
    classDef seguro fill:#E7F5EC,stroke:#2E7D4F,color:#1D4D31
    class D,H,A confidencial
    class C,F seguro
```

<sub>En rojo, lo que contiene datos reales: guárdalo aparte y no lo envíes junto con los PDF anonimizados.
En verde, lo que se puede compartir.</sub>

Al abrir la aplicación se elige qué hacer: **Anonimizar PDF** o **Restaurar informe**. Cada opción tiene
tres pantallas: **1 Cargar › 2 Revisar › 3 Guardar**.

#### Anonimizar, paso a paso

```mermaid
flowchart TD
    I(["Inicio · <b>Anonimizar PDF</b>"]) --> A
    A["<b>1 · Cargar</b><br/>marcar las categorías de datos (por defecto, todas)<br/>y <i>Leer páginas escaneadas (OCR)</i>;<br/>arrastrar uno o varios PDF o <i>Seleccionar PDF…</i>"]
    A --> B["Análisis automático<br/>detección de datos · OCR de las páginas escaneadas<br/>con varios documentos: códigos E1, HC1, I1<br/>y misma etiqueta para el mismo dato en todos"]
    B --> C["<b>2 · Revisar</b><br/>tabla con todo lo detectado<br/>(nada se ha borrado todavía)"]
    C --> R1["Desmarcar lo que no deba ocultarse<br/>Doble clic: cambiar la etiqueta<br/><i>+ Añadir término</i>: ocultar algo que falte"]
    C --> R2["<i>Posibles coincidencias</i><br/>¿son el mismo dato?<br/><i>Es el mismo</i> / <i>Son distintos</i>"]
    C --> R3["<i>Unificar datos</i><br/>seleccionar dos o más filas (Ctrl+clic)<br/>→ <i>Unificar</i> → elegir el dato principal<br/><i>Separar</i> deshace la unión"]
    R1 --> C
    R2 --> C
    R3 --> C
    C -->|"<i>← Cambiar documentos</i>"| A
    C -->|"<i>Generar PDF anonimizado(s)</i>"| G["Elegir dónde guardar<br/>(un archivo, o una carpeta con varios documentos)"]
    G --> D["Borrado de los datos en el PDF<br/>y verificación: se vuelve a leer cada PDF"]
    D --> E{"¿Queda algún<br/>dato marcado?"}
    E -->|No| F["<b>3 · Guardar</b> (verde)<br/>documentos anonimizados correctamente"]
    E -->|Sí| X["<b>3 · Guardar</b> (rojo)<br/>lista de datos pendientes:<br/>no compartas el PDF sin revisarlo"]
    F --> T["Tabla de consulta en pantalla<br/>etiqueta → dato real"]
    X --> T
    T -->|"<i>Guardar tabla (Excel)…</i>"| CSV["Archivo .csv<br/>guardar aparte: lo necesitarás para restaurar"]
    T -->|"<i>Abrir PDF</i> / <i>Abrir carpeta</i>"| PDF["PDF anonimizados"]
    T -->|"<i>← Volver a revisar</i><br/>(no crea nada)"| C
    T -->|"<i>Anonimizar otros documentos</i>"| A
    classDef pantalla fill:#E3EEFA,stroke:#2F6DB5,color:#1F3B5C
    classDef confidencial fill:#FDECEA,stroke:#C0392B,color:#7B241C
    class A,C,F,X pantalla
    class CSV confidencial
```

1. **Cargar.** Marca las categorías de datos que quieres borrar (por defecto, todas) y arrastra **uno o varios
   PDF** a la ventana o pulsa *Seleccionar PDF…* (admite selección múltiple). Sirve para escrituras y para
   hojas de cotejo. Si cargas varios documentos de la misma operación, se anonimizan juntos y se relacionan
   sus datos. Con *Leer páginas
   escaneadas (OCR)* marcado, las páginas que son imágenes también se leen y se anonimizan.

   ![Pantalla Cargar: se marcan las categorías de datos y se arrastra la escritura de demostración a la ventana; el programa la analiza.](docs/assets/demo_1_cargar.gif)

2. **Revisar.** La tabla muestra cada dato detectado: categoría, texto original, etiqueta que lo sustituirá,
   cuántas veces aparece y en qué páginas (con varios documentos, también en cuáles: `E1 · HC1`). Nada se
   ha borrado todavía.
   - Quita la marca de lo que **no** deba ocultarse.
   - Doble clic en *Se sustituye por* para cambiar la etiqueta.
   - *+ Añadir término* para ocultar algo que falte (se borran todas sus apariciones).
   - **Unificar datos** (panel encima de la tabla): si dos o más filas son el mismo dato y el programa no
     lo ha visto (la misma sociedad escrita de dos formas, una sociedad que el OCR puso en Personas),
     selecciónalas con Ctrl+clic o Mayús+clic y pulsa *Unificar* (o clic derecho → *Unificar
     seleccionados*). Eliges el **dato principal**: su tipo y su etiqueta son los que se quedan, y las filas
     pasan a ser una sola, con una sola etiqueta en todos los documentos. Cada unión aparece en *Unidos a
     mano* con un botón *Separar* que la deshace. Unificar solo agrupa: el PDF tapa exactamente lo mismo.
   - Los avisos del análisis (páginas leídas por OCR, páginas sin texto) están plegados en el botón
     *Avisos* de ese panel.

   ![Pantalla Revisar: se recorre la tabla de datos detectados, se desmarcan algunos y se filtra por categoría.](docs/assets/demo_2_revisar.gif)

3. **Generar.** Pulsa *Generar PDF anonimizado* y elige dónde guardarlo (por defecto,
   `<nombre>_anonimizado.pdf`). Con varios documentos se elige una carpeta y se crea un
   `<nombre>_anonimizado.pdf` por cada uno. Los originales nunca se modifican.
4. **Verificación.** La aplicación vuelve a leer cada PDF generado. En verde, ningún dato marcado queda en el
   archivo; en rojo, muestra los que siguen presentes: no lo compartas sin revisarlo.
5. **Tabla de consulta.** La pantalla final muestra qué dato real hay detrás de cada etiqueta (quién es
   `[PERSONA 1]`, qué es `[CP 2]` o `[*3]`…). Con varios documentos es una sola tabla para todos. Es solo
   informativa: el PDF anonimizado es irreversible.
   - *Volver a revisar* te devuelve a la tabla del paso 2 **sin crear nada**. Solo si cambias algo y pulsas
     otra vez *Generar PDF anonimizado* se crea un PDF nuevo.
   - *Guardar tabla (Excel)…* la guarda en un `.csv` aparte.

   ![Pantalla Guardar: verificación superada, tabla de consulta, guardado de la tabla para Excel y apertura del PDF anonimizado.](docs/assets/demo_3_guardar.gif)


> **Importante.** La tabla de consulta contiene los datos reales. Guárdala aparte y no la envíes junto con
> el PDF anonimizado: quien tuviera los dos sabría de quién se habla.

El resultado, junto a la tabla de consulta: cada etiqueta del PDF anonimizado se puede buscar en la tabla
para saber qué dato hay detrás.

![La aplicación con la tabla de consulta a la izquierda y el PDF anonimizado a la derecha; al buscar una etiqueta en la tabla aparece el dato real que sustituye.](docs/assets/demo_4_comparar.gif)

<sub>Grabaciones con documentos de demostración inventados.</sub>

### Varios documentos de la misma operación (expediente)

Si una operación tiene varios documentos (por ejemplo, la escritura y su hoja de cotejo), **selecciónalos o
arrástralos todos a la vez**. Se anonimizan juntos y el mismo dato lleva la misma etiqueta en todos:
si Juan Benito Gutiérrez es `[PERSONA 1]` en la escritura, también es `[PERSONA 1]` en la hoja de cotejo,
aunque en ella aparezca como "BENITO GUTIERREZ, JUAN". Las etiquetas no se repiten en todo el expediente.

- **Códigos de documento.** Cada documento recibe un código corto: `E1`, `E2`… las escrituras, `HC1`,
  `HC2`… las hojas de cotejo e `I1`, `I2`… los informes. Encima de la tabla se muestra a qué archivo corresponde cada código.
- **Revisar.** La tabla es una sola para todo el expediente. La columna *Documentos* indica en cuáles
  aparece cada dato (`E1 · HC1`, en negrita si está en más de uno) y *Páginas*, dónde (`E1: 1-3 · HC1: 1`).
  El filtro *En varios documentos* muestra solo los datos repetidos entre documentos.
- **Posibles coincidencias.** Cuando dos datos se parecen pero no es seguro que sean el mismo (un nombre
  incompleto, o una letra mal leída por el OCR), aparecen arriba de la tabla con dos botones:
  *Es el mismo* (pasan a compartir etiqueta) o *Son distintos* (se mantienen separados). El programa nunca
  une dos personas solo por compartir un apellido. Una respuesta *Es el mismo* cuenta como unión a mano y
  se puede deshacer con *Separar*.
- **Generar.** Se elige una carpeta y en ella se crea un `<nombre>_anonimizado.pdf` por documento. Cada
  uno se verifica por separado.
- **Tabla de consulta.** Una sola para todo el expediente (`expediente_correspondencias.csv`), con los
  documentos y páginas de cada dato.

Con un solo documento todo funciona exactamente igual que antes.

### Informes del OCP (comunicación de operativa)

Los informes finales («Comunicación de operativa») se anonimizan igual que las escrituras: basta con
cargarlos. El programa los reconoce solo y aplica reglas propias, porque en ellos los nombres no van
precedidos de «Don» ni de fórmulas notariales:

- **Tablas.** Intervinientes, personas relacionadas («- Representante: NOMBRE»), relación de documentos
  («Informe de actividad para NOMBRE»), expedientes relacionados («Relacionado a través de NOMBRE, con
  NIF») y personas por las que ha preguntado el SEPBLAC. Si un nombre no cabe en su celda y sigue en la
  línea de abajo (o dos más abajo), se reconoce por la columna y se tapa entero.
- **Notarios.** La lista inicial, «del Notario…», «D/.Dña…» y el nombre del archivo «Notario_…», aunque
  esté partido o recortado.
- **Texto corrido.** Personas que empiezan por un nombre de pila («Leopoldo…», «Ignacio…»), sus formas
  cortas («Alejandro Betancourt», el primer apellido suelto) y sociedades por su forma (Corp, Ltd, Bank,
  Group, Investments…). Todas las formas de una misma persona o sociedad comparten etiqueta.
- **Expedientes y referencias:** `[EXPEDIENTE 1]` (12 cifras o D + 11 cifras), `[Nº ASUNTO 1]`,
  `[REFERENCIA 1]`, número de protocolo, pasaportes sueltos y páginas web.
- **Lugares:** `[LUGAR 1]` para países, comunidades y ciudades (Luxemburgo, Barbados, Comunidad de
  Madrid…) y lo que sigue a «residentes en», «constituida en», «domiciliada en»… España no se tapa. Si no
  quieres tapar los lugares, desmarca la categoría *Lugares*.
- **Dirección bajo la firma** y **fechas de nacimiento** (en los informes sí se tapan).
- **Se conservan** los rótulos de las tablas (Representante, Titular Real, Socios…), las leyes y órdenes
  citadas, y las instituciones (SEPBLAC, Banco de España, Policía Nacional, Consejo General del Notariado).

Revisa siempre la tabla antes de generar: en el texto libre puede quedar algún nombre poco habitual que
no siga ninguna de estas pautas; se añade con *Añadir término*.

### Restaurar un informe

Un informe en Word (`.docx`) escrito con las etiquetas de los PDF anonimizados se puede restaurar: cada
etiqueta vuelve a ser el dato real. En la pantalla de inicio, pulsa **Restaurar informe**.

```mermaid
flowchart TD
    I(["Inicio · <b>Restaurar informe</b>"]) --> A
    A["<b>1 · Cargar</b><br/>arrastrar el informe (.docx)<br/>y la tabla de consulta (.csv) guardada al anonimizar<br/>opción <i>Resaltar los datos restaurados</i>"]
    A -->|"<i>Revisar →</i>"| B["Lectura del informe<br/>busca cada etiqueta: texto, tablas, encabezados,<br/>pies y notas; también [Persona 1], [NOTARIA 1], [*3]"]
    B --> C["<b>2 · Revisar</b><br/>cada etiqueta encontrada, el dato real<br/>que la sustituirá y cuántas veces aparece"]
    C --> R1["Desmarcar lo que no deba restaurarse<br/>Doble clic: cambiar el texto"]
    C --> R2["Etiquetas que no están en la tabla<br/>se dejarán tal cual, en amarillo<br/>Etiquetas sin corchetes («la persona 2»): solo aviso"]
    R1 --> C
    R2 --> C
    C -->|"<i>← Cambiar archivos</i>"| A
    C -->|"<i>Generar informe restaurado →</i>"| G["Elegir dónde guardar<br/>(por defecto, <i>nombre</i>_restaurado.docx;<br/>el original no se modifica)"]
    G --> D["Sustitución con el formato del informe<br/>(nombres con mayúscula inicial)<br/>y verificación: se vuelve a leer la copia"]
    D --> E{"¿Queda alguna<br/>etiqueta marcada?"}
    E -->|No| F["<b>3 · Guardar</b> (verde)<br/>informe restaurado correctamente"]
    E -->|Sí| X["<b>3 · Guardar</b> (rojo)<br/>etiquetas pendientes: revísalas a mano"]
    F --> O["Pantalla de resultado"]
    X --> O
    O -->|"<i>Abrir informe</i> / <i>Abrir carpeta</i>"| H["Informe restaurado (.docx)<br/>confidencial: contiene los datos reales"]
    O -->|"<i>← Volver a revisar</i>"| C
    O -->|"<i>Restaurar otro informe</i>"| A
    classDef pantalla fill:#E3EEFA,stroke:#2F6DB5,color:#1F3B5C
    classDef confidencial fill:#FDECEA,stroke:#C0392B,color:#7B241C
    class A,C,F,X pantalla
    class H confidencial
```

1. **Cargar.** Arrastra el informe (`.docx`) y la tabla de consulta (`.csv`) que guardaste al anonimizar
   los documentos en los que se basa (la de un solo documento o la del expediente). Opción *Resaltar los
   datos restaurados*: cada dato real aparece con un fondo verde suave para comprobarlo de un vistazo.
2. **Revisar.** La tabla muestra cada etiqueta encontrada en el informe, el dato real que la sustituirá y
   cuántas veces aparece. Puedes desmarcar las que no quieras restaurar o cambiar el texto con doble clic.
3. **Guardar.** Se crea una copia `<nombre>_restaurado.docx`; el informe original no se modifica. La
   aplicación vuelve a leer la copia y comprueba que no queda ninguna etiqueta marcada.

Cómo se escribe cada dato:
- **Se mantiene el formato** del informe: si la etiqueta estaba en negrita, el nombre también. Se
  restauran el texto, las tablas, los encabezados, los pies de página y las notas al pie.
- **Nombres y lugares con mayúscula inicial**: "VADIM SKOSYRSKIY LAPTEV" se escribe "Vadim Skosyrskiy
  Laptev"; "GASDA INVERSIONES, S.L.", "Gasda Inversiones, S.L.". Los DNI, IBAN, fechas y números quedan
  tal cual. Si un dato aparecía de varias formas, se usa la más completa.
- **Etiquetas escritas de otra forma** (`[Persona 1]`, `[ PERSONA 1 ]`, `[NOTARIA 1]` sin tilde): se
  reconocen igual. También las abreviaturas `[*3]`.
- **Etiquetas que no están en la tabla** (por ejemplo, una `[PERSONA 9]` mal escrita o una tabla de
  otro documento): se dejan tal cual, resaltadas en amarillo, y se avisa.
- **Etiquetas sin corchetes** ("la persona 2"): no se sustituyen, porque podrían ser texto normal; se
  avisa para revisarlas.

Solo se admite `.docx`. Un `.doc` antiguo hay que abrirlo en Word y guardarlo como `.docx`.

> **Importante.** El informe restaurado contiene los datos reales: trátalo como confidencial, igual que la
> tabla de consulta.



![Animación: un texto notarial inventado pasa por cinco pasos. Patrones reconoce el DNI; fórmulas notariales reconoce el nombre y el municipio; validación confirma la letra del DNI; el contexto (Don, DNI, vecino de) confirma cada dato; y la sustitución produce la salida con [PERSONA 1], [DNI 1] y [MUNICIPIO 1].](docs/assets/como_lo_detecta.gif)

El proceso completo ocurre en cinco fases, todas en el propio equipo: extracción del texto, detección,
consolidación, revisión humana y redacción con verificación. Se explican a continuación.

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

**Páginas escaneadas (OCR).** Si una página no tiene texto digital, `core/ocr.py` la lee con **Tesseract**,
el motor de OCR que lleva integrado PyMuPDF, a 300 ppp y con el modelo de español
(`assets/tessdata/spa.traineddata`). El OCR devuelve cada carácter con su rectángulo, así que esas páginas
entran en el mismo flujo que las digitales: se detectan los datos con las mismas reglas y se propagan entre
páginas (un nombre del texto digital se busca también en los anexos escaneados). Las páginas con texto
digital se leen exactamente igual con el OCR activado o desactivado, y hay una prueba que lo garantiza.

Las páginas escaneadas suelen ser anexos (copias de documentos de identidad, notas registrales,
certificaciones catastrales, consultas, cheques) y el OCR comete errores, así que tienen reglas propias
(`core/detectores/ocr_paginas.py`):

| Situación | Qué se hace |
|---|---|
| Copia de DNI, NIE, permiso de residencia o pasaporte (zona `<<<` o rótulos como *PERMISO DE RESIDENCIA*, *PASSPORT*) | Se tapa la página entera, foto incluida: `[COPIA DE DOCUMENTO DE IDENTIDAD]` |
| Fichas *Rótulo: valor* (`Titular:`, `Documento:`, `Notario:`, `Localización:`, `Fdo:`…) | Se reconoce el rótulo aunque el OCR lo lea mal ("Hotárió" = Notario) y se tapa el valor |
| Valores de nombre mezclados con otras cosas (justificantes de transferencia, certificaciones) | Antes de dar el valor por persona: los rótulos («IBAN DEL ORDENANTE», «NIF/NIE Derecho Domicilio fiscal», «Datos generales»), los valores vacíos («NOTPROVIDED») y los importes no se etiquetan, ni los rótulos que no llevan nombre («Referencia del ordenante», «Total gastos ordenante»); un banco con su oficina es `[SOCIEDAD n]`; lo que sigue al nombre («, con N.I.E. …», «(Apoderado)») se corta; el IBAN que sigue al nombre es `[IBAN n]` (también en minúsculas o con letras por cifras: «Es00…», «ESO0…»); con forma jurídica, aunque el OCR la lea «S L», «$ L» o pegada, es `[SOCIEDAD n]`; «NOTARIA 12 DE CIUDAD» es `[NOTARÍA n]` (con rótulo o sin él, partido en dos líneas o con las cifras dentro de la palabra); y se quitan los restos del OCR de los extremos y lo que sigue a otro rótulo de la misma línea («… Titulares: …», que se trata aparte) |
| Bloques de titularidad del Catastro o del Registro | En las líneas que siguen a *Titularidad* se tapan los nombres (`[PERSONA n]`, uniendo las lecturas parecidas del OCR) y los domicilios con código postal; los rótulos de la tabla y la basura del OCR se dejan |
| Nombres ya conocidos escritos de otra forma ("FROLOV Vitaly", "KARDO, HEDATI") | Se busca cada nombre y apellido por separado, en cualquier orden y con uno o dos caracteres mal leídos |
| Hojas escaneadas en horizontal (cheques) | Si al derecho apenas salen palabras reales, se lee la página girada y la etiqueta se escribe en la dirección del texto |
| Números de cuenta mal leídos | Cualquier secuencia de 10 cifras o más se tapa |
| Un mismo dato leído de varias formas («BANCO EJEMPLO» y «BARCO EJEMPLO», «NOTARIA 12 DE CIUDAD» y «NOTARIA 72 DECIUDAD», un IBAN con una cifra mal) | Las lecturas que solo están en páginas OCR se unen a la sociedad, notaría o cuenta más parecida: una sola etiqueta. Un nombre leído igual que una sociedad conocida (sin la forma) pasa a ser esa sociedad. Las personas no se unen entre sí por parecido (dos hermanos pueden llamarse casi igual) |
| Recuadro del notario arriba a la derecha de la primera página (en texto o como imagen) | Si es una imagen se lee por OCR. El nombre se une al notario del texto (`[NOTARIO 1]`) y la dirección, el teléfono, el correo y la web se tapan línea a línea; «NOTARIO» y «COPIA SIMPLE» se quedan. Los sellos (a la izquierda o en el centro, y los de cada página) no se tocan |
| Filas de titulares del Catastro aunque el OCR no lea el encabezado *Titularidad* | Una línea con un nombre en mayúsculas seguido de un documento es una fila: nombre (`[PERSONA n]`, o `[SOCIEDAD n]` con forma jurídica), documento aunque esté mal leído y domicilio (también en la línea siguiente). Los organismos públicos (ayuntamientos, diputaciones) no son personas |

Lo leído por OCR solo se busca en el resto del documento si es un nombre bien formado; lo demás se tapa
únicamente donde aparece, para no arrastrar errores de lectura. Al verificar, las páginas escaneadas se
vuelven a leer y, si aparece un dato marcado que la primera lectura no vio, se borra en una segunda pasada.

### 2. Detección

Cada tipo de dato tiene su detector en `core/detectores/`. Aprovechan que el lenguaje notarial es muy
formulario:

- **Notario**: "Ante mí, *NOMBRE*, Notario…", "el Notario Don *NOMBRE*", "como sustituto de su compañero…".
- **Comparecientes**: se localiza el bloque entre `COMPARECEN` e `INTERVIENEN`/`EXPONEN` y se divide en lados
  por "De una parte" / "Y de otra". Todas las personas son `[PERSONA n]` y el DNI y el domicilio que siguen
  a cada compareciente se vinculan a él (`[DNI PERSONA 1]`, `[DOMICILIO PERSONA 1]`). Quien aparece tras
  "casado con" se trata como cónyuge: no se le atribuyen esos datos.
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
  abreviaturas como "Avda." o "nº.") o en el siguiente encabezado en mayúsculas. También donde empieza
  otra cosa: "y D.N.I.", ", con CIF", ", en adelante", ", responde…", una línea de guiones o los rótulos que
  el OCR pega detrás (Tel., Titularidad, Clase:…). Lo que va delante de la dirección ("social en", "a estos
  efectos en", "en España a efectos de notificaciones:") no se tapa, y "domicilio social al actual en virtud
  de escritura…" no es una dirección.
- **Sociedades**: por su forma jurídica (S.A., S. L., SLU, S.A.U., Sociedad Limitada, Cooperativa de
  Crédito…) y bancos y cajas aunque se citen sin ella. Se conservan Banco de España y similares. Si el
  nombre va entre comillas (`"Nombre de la Sociedad SL"`, `«Nombre, S.L.»`, `“NOMBRE” S.L.`, `““NOMBRE SL”`),
  todo lo de dentro es la denominación, conectores en minúscula incluidos, y se tapa con las comillas; con
  y sin comillas, con y sin forma jurídica, comparte etiqueta. También formas extranjeras (LIMITED, LTD,
  LLC, INC, PLC, GMBH, AG, B.V.…).
- **Matrículas, permisos de residencia, pasaportes, teléfonos y correos.**
- **Hojas de cotejo** (`core/detectores/formulario.py`): son formularios, así que no se leen como texto
  sino por geometría. Cada casilla (rectángulo blanco o con borde) se empareja con su rótulo, encima o a
  la izquierda, y el rótulo decide: Notaría, Notario, CC, CUV, Nº de protocolo, fechas de autorización y
  adquisición, Vendedor/Comprador/Acreedor/Deudor/Hipotecante/Poderdante/Apoderado/Nombre/Razón social,
  documento, CP, nombre de vía, número, planta, puerta, municipio, provincia, datos registrales… Se
  conservan los rótulos, el tipo de vía, la nacionalidad, los importes y la fecha de nacimiento.
- **Informes del OCP** (`core/detectores/informe.py`): se reconocen por «Comunicación de operativa». Las
  tablas no tienen bordes, así que las columnas se deducen de la posición (x) de cada trozo de texto: un
  nombre que sigue en la línea de abajo de su misma celda (alineada a la izquierda o centrada) se une al
  de arriba, salvo que esa línea sea otra fila (lleva un tipo de interviniente) o, en las tablas, la
  palabra hubiera cabido arriba. Los nombres sin «Don» se reconocen por su posición, por ir en
  mayúsculas, por empezar por un nombre de pila (`detectores/listas.py`) o por la forma de la sociedad.

Los huecos de plantilla (`*`, "la calle *") se descartan.

#### Cómo se lee una hoja de cotejo

En una hoja de cotejo los datos no van en frases sino en casillas. Al leer el texto por líneas, las columnas
se mezclan ("Notario D/Dª: Miguel Roca Barrufet CUV: 9707325" sale en una sola línea), así que se trabaja con
la geometría de la página:

```mermaid
flowchart LR
    subgraph pagina["Página"]
        R1["Rótulo<br/>«Notario D/Dª:»"] --- C1["Casilla<br/>Miguel Roca Barrufet"]
        R2["Rótulo<br/>«NOMBRE DE VÍA»"] --- C2["Casilla<br/>SERRANO"]
        R3["Rótulo<br/>«Nacionalidad»"] --- C3["Casilla<br/>España"]
    end
    C1 --> E1["[NOTARIO 1]"]
    C2 --> E2["[VÍA 1]"]
    C3 --> E3["se conserva"]
```

1. Se localizan las **casillas**: rectángulos blancos, o con borde, que contienen texto.
2. A cada casilla se le busca su **rótulo**: el texto que tiene justo encima o a su izquierda. Si a la
   izquierda hay otra casilla (por ejemplo, el número de orden "3" antes de "DIVARIAN PROPIEDAD, S.A"), se
   hereda el rótulo de esa.
3. **El rótulo decide**: según una lista de reglas, el contenido se anonimiza con una etiqueta concreta o se
   conserva. Si el valor lleva forma jurídica es una sociedad; si no, una persona.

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
apariciones y páginas. Nada se modifica hasta que el usuario pulsa *Generar*. Tras generar, la tabla de
consulta (`core/correspondencias.py`) muestra la relación etiqueta → dato real y puede exportarse a CSV.

Con varios documentos (`core/expediente.py`), cada uno se analiza por separado y después: se busca cada
dato de un documento en los demás (búsqueda cruzada), se vinculan los que son el mismo (mismo nombre con
los apellidos en cualquier orden, mismo documento de identidad, misma sociedad, mismo lugar) y se numeran
las etiquetas en común. Los parecidos dudosos se proponen al usuario en lugar de unirse solos.

La unificación manual (`Expediente.unificar` / `Expediente.separar`, panel en `gui/unificar.py`) solo
reagrupa entidades ya detectadas: el grupo toma el tipo y la etiqueta del principal y guarda cómo estaban
los grupos para poder separarlos. Ninguna entidad cambia sus apariciones, así que el redactor tapa lo mismo;
la tabla de consulta lleva una fila por dato unido, con sus textos «A / B».

### 5. Redacción y verificación

`core/redactor.py` usa la **redacción nativa de PyMuPDF**: los caracteres se eliminan del flujo de contenido
del PDF (no se dibuja un recuadro encima), así que el dato no se puede recuperar copiando el texto ni con
herramientas de edición. En las páginas escaneadas el dato está en la imagen: se **borran sus píxeles**
(se sustituyen por blanco en la propia imagen), no se tapan. Después:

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
| [PyMuPDF](https://pymupdf.readthedocs.io/) (MuPDF) | Lectura del PDF con coordenadas de cada carácter, redacción real del texto y de los píxeles de las imágenes, escritura de etiquetas y limpieza de metadatos |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) (integrado en PyMuPDF) | OCR de las páginas escaneadas, con el [modelo de español](https://github.com/tesseract-ocr/tessdata) |
| [PySide6](https://doc.qt.io/qtforpython/) (Qt 6) | Interfaz gráfica: ventana, arrastrar y soltar, tabla de revisión, trabajo en segundo plano (`QThread`) |
| [lxml](https://lxml.de/) | Lectura y escritura del XML de los informes de Word (`.docx`) al restaurarlos, conservando su formato |
| [python-docx](https://python-docx.readthedocs.io/) | Informes de Word ficticios para los tests (solo en desarrollo) |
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

**Comprobar que un cambio no empeora la detección.** `tests/test_referencia.py` compara lo que se detecta
en los documentos de prueba ficticios con la referencia guardada en `tests/referencia/`. Si un cambio es una
mejora intencionada, se revisa la diferencia y se actualiza con `ACTUALIZAR_REFERENCIA=1 python -m pytest
tests/test_referencia.py`. Para documentos reales (que nunca se suben al repositorio) está
`tools/regresion.py`: guarda una instantánea con la versión de partida y otra con la nueva, y lista qué
datos se dejan de detectar, cuáles son nuevos y cuáles cambian de etiqueta.

Modo sin interfaz (útil para pruebas): `AnonimizadorEscrituras.exe --anonimizar entrada.pdf [salida.pdf]`
o, para un expediente, `AnonimizadorEscrituras.exe --expediente a.pdf b.pdf --carpeta salida`
y, para restaurar un informe, `AnonimizadorEscrituras.exe --restaurar informe.docx tabla.csv [salida.docx]`
(código de salida 0 = correcto, 1 = error, 2 = datos pendientes tras la verificación).

### Estructura

```
src/anonimizador/
  core/documento.py      Texto del PDF con la posición de cada carácter (tolera texto justificado palabra a palabra)
  core/detectores/       Reglas por tipo de dato (personas, fechas, identificadores, registro…)
                         formulario.py para las hojas de cotejo e informe.py para los informes del OCP
  core/analizador.py     Combina detectores, etiqueta de forma consistente y propaga a todo el documento
  core/correspondencias.py  Tabla de consulta etiqueta → dato real y exportación a CSV
  core/expediente.py     Varios documentos: búsqueda cruzada, vínculos entre documentos y numeración común
  core/restaurador.py    Restaurar un informe de Word: etiquetas → datos reales con la tabla de consulta
  core/redactor.py       Elimina el texto (redacción real de PyMuPDF), escribe etiquetas y limpia metadatos
  core/verificador.py    Comprueba sobre el PDF final que no queda ningún dato
  gui/                   Interfaz PySide6 (tema.qss = estilo visual)
tests/                   Tests, referencias y generador de documentos ficticios
tools/regresion.py       Comparación de la detección entre versiones con documentos reales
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
El motor Tesseract y su modelo de español tienen licencia Apache 2.0; lxml, licencia BSD.
Para uso interno no plantea problemas. Distribuir el ejecutable fuera de la empresa con el código cerrado
requeriría una licencia comercial de PyMuPDF.
