# Pendientes para próximas versiones

Mejoras apuntadas durante las pruebas. No están desarrolladas todavía.

## Sociedades con el nombre entre comillas

A veces el nombre de la sociedad se escribe entre comillas, con la forma jurídica dentro o fuera:

- `"Nombre de la Sociedad SL"`
- `«Nombre de la Sociedad, S.L.»`
- `“NOMBRE DE LA SOCIEDAD” S.L.`
- `““NOMBRE DE LA SOCIEDAD SL”`
- `""NOMBRE DE LA SOCIEDAD SL"`
- `“NOMBRE DE LA SOCIEDAD SL” `

Hay que comprobar que se tapa entero (incluidas las comillas de apertura y cierre si hace falta, y sin
dejar fuera palabras en minúscula o conectores como "de la"), tanto en escrituras como en informes y en
páginas leídas por OCR, y que todas sus apariciones (con y sin comillas, con y sin forma jurídica)
comparten la misma etiqueta `[SOCIEDAD n]`.

Al desarrollarlo: añadir casos con datos ficticios a las pruebas (`tests/test_detectores.py`,
`tests/test_informe.py`) para que el fallo no vuelva a aparecer.

## Datos de otros tipos etiquetados como Personas

En una prueba con un documento escaneado (Catastro, nota registral y justificantes de transferencia
leídos por OCR) salen como `[PERSONA n]` textos que no son personas. Ejemplos (datos inventados con la
misma forma que los reales):

| Texto original (leído por OCR) | Qué es en realidad | Qué debería pasar |
|---|---|---|
| `NIF/NIE Derecho Domicilio fiscal ; K 5` | Rótulos de la tabla del Catastro | No etiquetar |
| `NOTARIA 12 DE CIUDAD. os del …`, `… ro. Solo …`, `… Catastro. …` (una entrada por página) | Sello o pie de la notaría, con restos de la línea | `[NOTARÍA n]`, una sola etiqueta en todas las páginas y sin los restos |
| `IBAN DEL ORDENANTE` (decenas de veces), `IBAN DEL BENEFICIARIO` | Rótulos del justificante de transferencia | No etiquetar (el IBAN que les sigue, como `[IBAN n]`) |
| `EMPRESA FICTICIA S L …`, `Z EMPRESA FICTICIA S L '`, `EMPRESA FICTICIA`, `EMPRESA FICTICIA $ L, …`, `Empresa Ficticia S L Titulares: …` | Una sociedad, con «S L» separado o mal leído (`$ L`) | `[SOCIEDAD n]`, todas las formas con la misma etiqueta y sin los restos |
| `Es0000000000000000 0000 p` | IBAN leído en minúsculas y con espacios | `[IBAN n]` |

Origen probable: las reglas de OCR «Rótulo: valor» y de bloques de titularidad toman como nombre todo lo
que sigue a un rótulo («Titular», «Nombre / Razón social», «Ordenante», «Beneficiario»…) y lo meten en
Personas sin comprobar qué es.

Al desarrollarlo:
- Antes de dar algo por persona, descartar rótulos conocidos (IBAN DEL ORDENANTE/BENEFICIARIO, NIF/NIE,
  Derecho, Domicilio fiscal…), aunque el OCR los lea con errores.
- Reclasificar por su forma: con forma jurídica (S L, S.L., SL, `$ L`…) → Sociedades; con «NOTARIA nº DE
  ciudad» → Notaría; con formato de IBAN o cuenta → Bancarios.
- Recortar los restos del OCR que quedan detrás del dato (`. os del`, `ro. Solo`, `Titulares: …`).
- Unir las lecturas parecidas de un mismo dato en una sola etiqueta.
- Añadir una página escaneada ficticia de este tipo (Catastro + justificante de transferencia) a
  `tests/generar_fixtures.py` y sus pruebas en `tests/test_ocr.py`.


## Lectura OCR de la primera página

En la parte superior derecha de la primera hoja, los notarios suelen poner un recuadro con información suya, nombre del notario, teléfono, email, dirección, necesito que se anonimice esa información también. 

