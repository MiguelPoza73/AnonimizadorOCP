# Unificación manual de datos en la pantalla de revisión

Fecha: 2026-12-17 · Versión prevista: 0.8.0 (junto con la versión definitiva se corrige el número de versión,
que en 0.7.0 quedó como «0.7.0-beta.5»).

## Para qué

Antes de anonimizar, quien revisa conoce el caso y ve irregularidades que el programa no detecta: la misma
sociedad escrita de dos formas, una sociedad que el OCR ha puesto en Personas, la misma persona con el
nombre incompleto. Hoy solo puede unir dos datos cuando el programa lo pregunta («¿es el mismo dato?»).
Debe poder hacerlo por su cuenta, desde la tabla de revisión, para que esos datos tengan una sola etiqueta
en todos los documentos y una sola fila en la tabla de consulta.

## Objetivos

- Unir dos o más filas de la tabla en un solo dato, también de tipos distintos (Personas y Sociedades,
  por ejemplo), eligiendo cuál es el principal: su tipo y su etiqueta son los que se quedan.
- Poder deshacer cada unión hecha a mano («Separar»), sin volver a analizar.
- Liberar el panel de los avisos: los avisos pasan a un botón pequeño y ese panel aloja la unificación.
- Las preguntas del programa («¿es el mismo dato?») siguen a la vista, como ahora.

## No objetivos

- No cambia la detección ni la generación de los PDF: la unificación solo agrupa datos ya detectados.
- No se separan las uniones que hace el programa por su cuenta (mismo nombre, mismo documento de
  identidad): «Separar» deshace solo lo unido a mano, incluidas las respuestas «Es el mismo».
- No se cambia el orden ni el sitio de los botones de abajo (Cambiar documentos, Añadir término, Generar).

## Antiobjetivos (sería un fracaso aunque funcionase)

- Que un PDF anonimizado deje ver algo que antes se tapaba, o que la verificación final cambie.
- Que la tabla de consulta (CSV) o la restauración del informe dejen de funcionar con datos unidos.
- Que una unión equivocada obligue a repetir el análisis.

## Restricciones

- Aplicación de escritorio PySide6; todo local.
- Mismo modelo de expediente que hoy: `Expediente.unir` (core/expediente.py) ya une dos grupos con una
  sola etiqueta y renumera; la respuesta «Es el mismo» seguirá pasando por él con el mismo resultado.
- La tabla de consulta ya admite varios textos para una etiqueta («A / B») y la restauración elige el que
  encaja (core/restaurador.py); no hay que cambiar el formato del CSV.
- Pruebas y repositorio solo con datos ficticios.

## Formas consideradas

| | Cómo | A favor | En contra |
|---|---|---|---|
| **A (elegida)** | Seleccionar filas en la tabla (Ctrl+clic, Mayús+clic) y pulsar «Unificar»; elegir el principal en una ventana | Se hace donde ya se trabaja (tabla y buscador); 2 o más a la vez; gesto conocido | Hay que saber que se puede seleccionar varias filas: lo explica el panel |
| B | Panel con dos desplegables (principal / dato a unir) y botón «Unir» | Todo a la vista | Lento con cientos de datos; de dos en dos; obliga a buscar otra vez lo que ya se ve en la tabla |
| C | Arrastrar una fila sobre otra | Rápido con filas cercanas | Nadie lo descubre solo; no sirve con filas lejanas; fácil soltar donde no es |

El usuario eligió **A**, con dos condiciones: los botones de abajo se quedan donde estaban y la nueva
función ocupa el panel donde salían los avisos. Maqueta: https://claude.ai/artifact/RdW8a76YPTirys7n1vuA6t
(versión 2, «Diseño acordado»).

## Cómo se ve y cómo funciona

Pantalla de revisión, de arriba abajo:

1. Cabecera de la tarjeta (sin cambios): nombre del expediente, resumen, filtro de categoría y buscador.
2. **Panel «⛓ Unificar datos»** (en el sitio del antiguo panel de avisos, siempre visible tras el análisis):
   - A la derecha del título, botón **«⚠ Avisos (n) ▾»**; solo aparece si hay avisos. Al pulsarlo despliega
     la lista completa de avisos (los mismos textos de hoy) y se vuelve a plegar con otro clic.
   - Línea de ayuda: «Selecciona en la tabla dos o más filas que sean el mismo dato (Ctrl+clic o
     Mayús+clic) y pulsa Unificar.»
   - Botón **«⛓ Unificar (n)»**, activo solo con 2 o más filas seleccionadas; n = filas seleccionadas.
   - Lista **«Unidos a mano»**: una línea por cada unión hecha a mano, con la etiqueta resultante, cuántos
     datos reúne y un botón **«Separar»**. Si no hay ninguna, la lista no se muestra.
3. Panel de coincidencias del programa (sin cambios de funcionamiento): «¿son el mismo dato?» con «Es el
   mismo» / «Son distintos». Una respuesta «Es el mismo» cuenta como unión hecha a mano (aparece en la
   lista y se puede separar).
4. Tabla (sin cambios de columnas). Selección de varias filas permitida; las filas ocultas por el filtro
   no se pueden seleccionar.
5. Botones de abajo, en el mismo orden y sitio de hoy.

**Ventana «Unificar n datos en uno»** (al pulsar Unificar): lista de las filas seleccionadas, cada una
con su etiqueta, texto, tipo y número de apariciones, para elegir el **dato principal** con un botón de
opción. Preseleccionado: el que más veces aparece. Botones «Cancelar» y «Unificar».

**Resultado de unificar:**
- Una sola fila. Tipo y etiqueta: los del principal. Texto original: todos los textos, «A / B / C»
  (como hoy cuando el programa une). Veces, documentos y páginas: la suma.
- Si el principal tenía una etiqueta escrita a mano, se conserva; las demás etiquetas desaparecen y el
  resto del expediente se renumera como hoy.
- Si alguna de las filas estaba desmarcada (no se anonimiza) y el principal no, la fila unida queda
  marcada: se anonimiza todo. Lo mismo al revés: manda el principal.
- La fila queda seleccionada y visible para que se vea el resultado.

**Separar:** devuelve las filas exactamente a como estaban antes de esa unión (mismos datos, tipos,
etiquetas escritas a mano y estado marcado o no) y renumera. Si sobre una unión se hizo otra después, se
separa la última primero (el botón «Separar» solo está en las uniones que no forman parte de otra).

## Reglas que importan

- Unir solo agrupa: cada dato conserva sus apariciones, su tipo interno y sus vínculos (DNI de una
  persona, etc.); el PDF tapa exactamente lo mismo que antes de unir, solo cambia la etiqueta que se
  escribe encima.
- Datos que dependían de una persona que pasa a otro tipo (por ejemplo, el DNI de una «persona» que se
  une a una sociedad): pasan a tener etiqueta propia ([DNI n]) en vez de colgar de la persona. Así lo hace
  ya la renumeración cuando una persona no está.
- Se pueden unir filas del mismo documento o de documentos distintos, y en un expediente de un solo
  documento.

## Pruebas (con datos ficticios)

- Modelo: unir con principal elegido (tipo y etiqueta del principal, textos «A / B», veces sumadas);
  unir de tipos distintos; conservar etiqueta escrita a mano; separar devuelve el estado exacto; separar
  la última de dos uniones encadenadas; «Es el mismo» da el mismo resultado que antes.
- Regresión: generar los PDF de un expediente ficticio con y sin una unión y comprobar que lo tapado es
  idéntico (solo cambian las etiquetas) y que la verificación sale limpia; el CSV lleva una fila por dato
  unido y la restauración de un informe con esa etiqueta pone el texto correcto.
- Interfaz (offscreen): el botón Unificar se activa con 2 filas; los avisos se pliegan y despliegan; la
  lista «Unidos a mano» aparece y «Separar» la vacía.
- Los expedientes de prueba reales (1, 2 y 3) se analizan y anonimizan igual que con 0.7.0 cuando no se
  une nada.

## Decisiones del constructor (pequeñas, ya tomadas)

- Principal preseleccionado: el de más apariciones.
- La ayuda del panel menciona Ctrl+clic y Mayús+clic; además, clic derecho en la tabla ofrece
  «Unificar seleccionados» como atajo (no sustituye al botón del panel).
- Los avisos se muestran plegados por defecto; el botón indica cuántos hay.
- README: nueva sección «Unificar datos a mano» en la parte de la pantalla de revisión.
