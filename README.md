# Anonimizador de Escrituras

Programa para Windows que **borra los datos personales** de escrituras notariales y hojas de cotejo en PDF.

Le das el PDF y te devuelve **una copia anonimizada**: nombres, DNI, domicilios, cuentas, etc. desaparecen
del archivo y en su lugar aparece una etiqueta como `[PERSONA 1]` o `[DNI]`. El PDF original no se modifica.

🔒 **Todo se hace en tu ordenador.** El programa no se conecta a internet y ningún documento sale de tu equipo.

---

## Índice

1. [Descargar el programa](#1-descargar-el-programa)
2. [Abrirlo por primera vez](#2-abrirlo-por-primera-vez)
3. [Anonimizar un documento](#3-anonimizar-un-documento)
   - [Paso 1 · Cargar](#paso-1--cargar)
   - [Paso 2 · Revisar](#paso-2--revisar)
   - [Paso 3 · Guardar](#paso-3--guardar)
4. [Qué datos se borran](#4-qué-datos-se-borran)
5. [Actualizar a una versión nueva](#5-actualizar-a-una-versión-nueva)
6. [Preguntas frecuentes](#6-preguntas-frecuentes)
7. [Limitaciones](#7-limitaciones)

---

## 1. Descargar el programa

No hay que instalar nada: es un único archivo que se abre con doble clic.

1. Pulsa en este enlace para descargar la última versión:

   ### ⬇️ [Descargar AnonimizadorEscrituras.zip](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.zip)

2. Ve a tu carpeta de **Descargas** y busca `AnonimizadorEscrituras.zip`.
3. Haz **clic derecho** sobre él → **Extraer todo…** → **Extraer**.
4. Se abre una carpeta con el archivo **`AnonimizadorEscrituras.exe`**. Ese es el programa.
5. *(Recomendado)* Muévelo a un sitio cómodo (por ejemplo, el Escritorio o tu carpeta de Documentos).

> 💡 **¿El navegador bloquea la descarga?** Pasa a menudo con programas nuevos que no tienen firma digital;
> no significa que tenga virus.
> - **Chrome:** escribe `chrome://downloads` en la barra de direcciones, busca el archivo y pulsa **Conservar**.
> - **Edge:** escribe `edge://downloads`, pasa el ratón por el archivo, pulsa **⋯** → **Conservar** →
>   **Mostrar más** → **Conservar de todas formas**.
>
> Si prefieres el programa suelto, sin `.zip`:
> [AnonimizadorEscrituras.exe](https://github.com/MiguelPoza73/AnonimizadorOCP/releases/latest/download/AnonimizadorEscrituras.exe)
> (los navegadores lo bloquean más a menudo).

---

## 2. Abrirlo por primera vez

1. Haz **doble clic** en `AnonimizadorEscrituras.exe`.
2. La primera vez Windows puede mostrar un aviso azul: **"Windows protegió su PC"**.
   Pulsa **Más información** → **Ejecutar de todas formas**. Solo ocurre la primera vez.
3. El programa tarda unos segundos en abrirse. Verás arriba tres pasos: **1 Cargar › 2 Revisar › 3 Guardar**.

> 💡 Si el antivirus de la empresa lo pone en cuarentena, pide al departamento de informática que lo autorice.

---

## 3. Anonimizar un documento

### Paso 1 · Cargar

1. **Elige qué datos quieres borrar** en el recuadro *Datos a anonimizar* (a la derecha).
   Por defecto están todos marcados ✓, que es lo recomendable. Pulsa sobre una categoría para desmarcarla
   si quieres que ese tipo de dato se quede visible. El programa recuerda tu elección para la próxima vez.
2. **Arrastra el PDF** a la zona grande de la izquierda, o pulsa **Seleccionar PDF…** y búscalo.
3. Espera unos segundos mientras lo analiza.

Sirve tanto para **escrituras** como para **hojas de cotejo**: el programa reconoce qué tipo de documento es.

### Paso 2 · Revisar

Aparece una tabla con **todo lo que el programa ha encontrado**. Nada se ha borrado todavía: este es el
momento de comprobarlo.

| Columna | Qué significa |
|---|---|
| ☑ | Si está marcada, ese dato se borrará. |
| **Categoría** | Tipo de dato (Personas, Domicilios, DNI…). |
| **Texto original** | El dato tal como aparece en el documento. |
| **Se sustituye por** | La etiqueta que lo reemplazará, por ejemplo `[PERSONA 1]`. |
| **Veces** | Cuántas veces aparece en el documento (se borran todas). |
| **Páginas** | En qué páginas aparece. |

Lo que puedes hacer:

- **Quitar la marca ☐** de algo que **no** deba borrarse (por ejemplo, si ha detectado como nombre algo
  que no lo es). Aparecerá tachado.
- **Cambiar una etiqueta:** haz **doble clic** en la columna *Se sustituye por* y escribe la que quieras
  (por ejemplo, `VENDEDOR` en lugar de `PARTE A`).
- **Añadir algo que falte:** pulsa **+ Añadir término**, escribe el texto exactamente como aparece en el
  documento y pulsa *Añadir*. Se borrarán todas sus apariciones.
- **Buscar o filtrar:** usa el desplegable de categorías o la casilla *Buscar en la tabla…*.

> ⚠️ Si aparece un aviso amarillo de **páginas escaneadas**, esas páginas son imágenes y el programa todavía
> no puede leerlas. Tendrás que revisarlas a mano.

Cuando esté todo bien, pulsa **Generar PDF anonimizado →**, elige dónde guardarlo y pulsa *Guardar*.
Por defecto se llama igual que el original terminado en `_anonimizado.pdf`.

### Paso 3 · Guardar

El programa crea el PDF anonimizado y **lo comprueba automáticamente**:

- ✅ **Verde – "Documento anonimizado correctamente"**: ningún dato marcado queda en el PDF.
- ❌ **Rojo – "PDF generado con datos pendientes"**: algún dato sigue en el archivo. Aparece la lista. **No lo
  compartas** sin revisarlo: vuelve a revisar y añádelo, o corrígelo a mano.

Debajo verás la tabla **"Qué hay detrás de cada etiqueta"**: quién es `[PERSONA 1]`, qué es `[CP]`, etc.
Es solo una tabla de consulta. Los datos se han borrado del PDF y **no se pueden recuperar a partir de él**.

Botones de esta pantalla:

| Botón | Qué hace |
|---|---|
| **Abrir PDF** | Abre el documento anonimizado para que lo veas. |
| **Abrir carpeta** | Abre la carpeta donde se ha guardado. |
| **Guardar tabla (Excel)…** | Guarda la tabla de consulta en un archivo que se abre con Excel. |
| **← Volver a revisar** | Vuelve a la tabla del paso 2 **sin crear nada**. Solo si cambias algo y pulsas otra vez *Generar PDF anonimizado* se crea un PDF nuevo. |
| **Anonimizar otro documento** | Vuelve al principio para cargar otro PDF. |

> 🔐 **Importante:** la tabla guardada en Excel contiene los **datos reales**. Guárdala aparte y **nunca la
> envíes junto con el PDF anonimizado**: quien tuviera los dos sabría de quién se habla.

---

## 4. Qué datos se borran

| Dato | Ejemplo de etiqueta |
|---|---|
| Comparecientes (las partes de la escritura) | `PARTE A`, `PARTE B` (`PARTE B1`, `PARTE B2` si hay varios) |
| Otras personas: cónyuges, administradores, apoderados, representantes, anteriores dueños, colindantes | `[PERSONA 1]`, `[PERSONA 2]`… |
| Notario, notaría y su localidad | `[NOTARIO]`, `[NOTARÍA]`, `[RESIDENCIA NOTARIO]` |
| DNI, NIE, NIF, pasaporte, permiso de residencia | `[DNI PARTE A]`, `[NIE 1]`, `[NIF]`, `[PASAPORTE]` |
| Domicilios, direcciones, municipio, código postal | `[DOMICILIO PARTE A]`, `[DIRECCIÓN FINCA]`, `[MUNICIPIO]`, `[CP]` |
| Sociedades y bancos (S.A., S.L., S.L.U., Banco…, Caja…) | `[SOCIEDAD 1]` |
| Cuentas bancarias e IBAN | `[IBAN 1]`, `[CUENTA 1]` |
| Referencia catastral | `[REF. CATASTRAL]` |
| Datos del Registro (registro, tomo, libro, folio, finca, IDUFIR…) y nº de protocolo | `[REGISTRO]`, `[TOMO]`, `[FINCA Nº]`, `[Nº PROTOCOLO]` |
| Códigos de la hoja de cotejo | `[CUV]`, `[CÓDIGO NOTARÍA]` |
| Fechas | `[FECHA]` |
| Matrículas, teléfonos, correos electrónicos | `[MATRÍCULA]`, `[TELÉFONO]`, `[EMAIL]` |

**No se borran** (a propósito): las fechas de nacimiento, las fechas y números de leyes citadas, los
importes, la nacionalidad, el tipo de vía (CALLE, AVENIDA…) y los rótulos de las hojas de cotejo.

Un mismo dato recibe **siempre la misma etiqueta** en todo el documento, incluidas las menciones abreviadas
(por ejemplo, si `PEDRO GÓMEZ RUIZ` es `PARTE A`, "el señor GÓMEZ RUIZ" también pasa a ser `PARTE A`).

---

## 5. Actualizar a una versión nueva

El programa **no se actualiza solo**.

1. Descarga la última versión con el [enlace de descarga](#1-descargar-el-programa) (siempre lleva a la más reciente).
2. Extrae el `.zip` y **sustituye** el `AnonimizadorEscrituras.exe` antiguo por el nuevo (o borra el viejo).
3. Tus preferencias se conservan.

La versión que tienes aparece abajo a la derecha de la ventana. Las novedades de cada versión están en
[Releases](https://github.com/MiguelPoza73/AnonimizadorOCP/releases).

---

## 6. Preguntas frecuentes

**¿Se modifica mi PDF original?**
No. Siempre se crea un archivo nuevo.

**¿Se puede "des-anonimizar" el PDF?**
No. Los datos se eliminan de verdad del archivo, no se tapan con un recuadro: no se pueden recuperar
copiando el texto ni con programas de edición. Si necesitas el documento con los datos, usa el original.

**¿Para qué sirve entonces la tabla de Excel?**
Para consultar qué dato real hay detrás de cada etiqueta sin tener que abrir el original. Es información
confidencial: guárdala aparte.

**He generado el PDF y me he dado cuenta de que falta algo. ¿Empiezo de nuevo?**
No hace falta. Pulsa **← Volver a revisar**, corrige la tabla (o usa *+ Añadir término*) y pulsa otra vez
**Generar PDF anonimizado**. Puedes sobrescribir el anterior o guardarlo con otro nombre.

**Ha borrado algo que no debía.**
Vuelve a revisar, quita la marca ☐ de esa fila y genera el PDF de nuevo.

**Hay una etiqueta que sale como `[*]`.**
La etiqueta no cabía en el hueco (pasa en casillas pequeñas de las hojas de cotejo). El dato está borrado
igualmente; consulta en la tabla cuál era.

**¿Necesita internet?**
No. Todo el proceso es local.

---

## 7. Limitaciones

- **Páginas escaneadas:** solo se trata el texto digital. Si una página es una imagen (un escaneo o una
  fotocopia), el programa avisa y hay que revisarla a mano. El reconocimiento de texto en imágenes (OCR)
  llegará en una versión posterior.
- **Revisa siempre la tabla** antes de generar. El programa reconoce las fórmulas habituales de escrituras y
  hojas de cotejo, pero cada documento es distinto: tu revisión es la garantía final.

---

<sub>Documentación técnica y de desarrollo: [docs/TECNICO.md](docs/TECNICO.md).</sub>
