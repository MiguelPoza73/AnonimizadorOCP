# Pendientes para próximas versiones

Mejoras apuntadas durante las pruebas. Cuando se desarrollan, pasan al apartado «Hecho» con la versión.
En este archivo, solo datos inventados.

_No hay pendientes abiertos._

## Decisiones

- **Importes:** no se anonimizan (ni en el texto ni en lo leído por OCR). No son datos personales y son
  necesarios para el análisis de la operación. Solo se evita que salgan como `[PERSONA n]`.

## Hecho

### 0.8.0-beta.1

**Unificación manual de datos.** En la pantalla de revisión, el usuario selecciona dos o más filas que son el
mismo dato (también de tipos distintos, como una sociedad que el OCR puso en Personas), pulsa *⛓ Unificar* y
elige el dato principal: su tipo y su etiqueta se quedan. Cada unión se puede deshacer con *Separar*, también
las respuestas *Es el mismo*. Diseño: `docs/superpowers/specs/2026-12-17-unificacion-manual-design.md`.

**Avisos en un botón.** Los avisos del análisis están plegados en *⚠ Avisos (n)*; su sitio lo ocupa el panel
*Unificar datos*. Las preguntas del programa («¿es el mismo dato?») siguen a la vista.
