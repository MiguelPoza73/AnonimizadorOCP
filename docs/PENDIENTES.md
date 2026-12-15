# Pendientes para próximas versiones

Mejoras apuntadas durante las pruebas. No están desarrolladas todavía.

## Sociedades con el nombre entre comillas

A veces el nombre de la sociedad se escribe entre comillas, con la forma jurídica dentro o fuera:

- `"Nombre de la Sociedad SL"`
- `«Nombre de la Sociedad, S.L.»`
- `“NOMBRE DE LA SOCIEDAD” S.L.`

Hay que comprobar que se tapa entero (incluidas las comillas de apertura y cierre si hace falta, y sin
dejar fuera palabras en minúscula o conectores como "de la"), tanto en escrituras como en informes y en
páginas leídas por OCR, y que todas sus apariciones (con y sin comillas, con y sin forma jurídica)
comparten la misma etiqueta `[SOCIEDAD n]`.

Al desarrollarlo: añadir casos con datos ficticios a las pruebas (`tests/test_detectores.py`,
`tests/test_informe.py`) para que el fallo no vuelva a aparecer.
