# Pendientes para próximas versiones

Añadir funcionalidad, antes de anonimizar, que el propio usuario pueda seleccionar si una persona es la misma que otra desde el panel, lo mismo con sociedades u otros datos. Ahora mismo el programa pregunta y el usuario decide si son el mismo o no. Pero debería existir una opción en la que el usuario determine autonomamente una vez ve los datos que se van a anonimizar si quiere unificar a dos personas sociedades, etc. Ya que el usuario detecta una irregularidad que el programa no.

Oculta los mensajes de alerta en un botón apartado y que no ocupe mucho espacio, ya que el usuario no los lee, solo mantén las preguntas para saber si un dato que detecta el programa es el mismo que el otro que detecta. Y en el apartado que queda restante de los mensajes de alerta, introduce la funcionalidad de unificación manual de datos que mencionabamos en el apartado anterior.

## Decisiones

- **Importes:** no se anonimizan (ni en el texto ni en lo leído por OCR). No son datos personales y son
  necesarios para el análisis de la operación. Solo se evita que salgan como `[PERSONA n]`.

## Hecho

### 0.7.0-beta.5 (pruebas con los expedientes 1, 2 y 3)

**Sello del notario.** Ya no hay etiqueta de sello. Solo se trata el recuadro del notario arriba a la derecha
de la primera página, tanto si es una imagen (se lee por OCR) como si es texto: nombre, dirección, teléfono,
correo y web, línea a línea. Los sellos de la izquierda, del centro y de cada página no se tocan.

**Sociedades entre comillas con forma extranjera.** `""EMPRESA EJEMPLO INTERNATIONAL LIMITED"`,
`"EMPRESA EJEMPLO INTERNATIONAL LIMITED"`, `“…”`, `““…”`: se reconocen LIMITED, LTD, LLC, INC, PLC, GMBH,
AG, B.V.… y la misma etiqueta cubre la mención sin forma («EMPRESA EJEMPLO INTERNATIONAL», también cortada
por el OCR).

**Otros datos etiquetados como personas (expediente 2, páginas OCR).** Datos inventados:

| Leído por OCR | Ahora |
|---|---|
| `BANCO EJEMPLO , OFICINA CENTRO` | `[SOCIEDAD n]`, la misma que el banco en el texto |
| `13,00 EUR` (tras «Total gastos ordenante») | Sin etiqueta: el rótulo no lleva nombre y los importes no son datos personales |
| `Solicitante: NOTARIA` / `Finalidad: 12DECIUDAD`, `NOTAR12IADECIUDAD`, `NOT1A2 DRE ICIUDAD` | `[NOTARÍA n]`, una sola |
| `Datos Generales`, `Datos adicionales`, `ADEUDAMOS EN CODIGO CUENTA`, `NOTPROVIDED` | Sin etiqueta (rótulos y valores vacíos) |
| `NOMBRE APELLIDO, con N.I.E. …, titular con carácter…`, `APELLIDO, NOMBRE (Apoderado)` | Solo el nombre |
| `[PROVINCIA]` y nombres de calle («AV NOMBRE APELLIDO 26») en la tabla del Catastro | Sin etiqueta de persona |

Además, los titulares del Catastro se leen aunque el OCR no lea el encabezado *Titularidad*: nombre,
documento (aunque esté mal leído) y domicilio. Los organismos públicos no son personas.

**Direcciones de las fincas (OCR).** La dirección del Catastro acaba en la provincia entre corchetes y en
los rótulos que el OCR pega detrás (Titularidad, Clase:, Valor catastral…).

**Domicilios que recogen de más (expedientes 1 y 3).** El domicilio acaba en «y D.N.I.», «, con CIF», «, en
adelante», «, responde personalmente…», una línea de guiones o la línea siguiente si es otro «Rótulo:».
No se tapa lo que va delante de la dirección («social en», «a estos efectos en»). Se ha corregido también
un fallo por el que, si dos direcciones se solapaban, se perdía el trozo que solo cubría una de ellas.

Pruebas: `tests/test_detectores.py` (comillas con LIMITED, final e inicio del domicilio, verbos tras el
nombre) y `tests/test_ocr.py` (membrete en texto, sello de la izquierda, banco y rótulos del justificante,
notaría partida, fila de titulares sin encabezado), con datos ficticios.

### 0.7.0-beta.4

Sociedades con el nombre entre comillas, datos de otros tipos que salían como personas en el OCR (rótulos,
notaría, sociedad con «S L» mal leído, IBAN en minúsculas) y recuadro del notario de la primera página.
