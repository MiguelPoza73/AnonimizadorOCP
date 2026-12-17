# Pendientes para próximas versiones

Cuando pregunta el programa si un dato es igual que otro y el usuario dice que es el mismo, ocupa demasiado espacio en la pantalla haciendo que la tabla de los datos sea muy poco visible complicando el procedimiento, la mejora será añadir ese dato en el mismo panel de los datos unificados manualmente por el usuario que no ocupa tanto espacio y la tabla de los datos es más legible.


## Hecho

### 0.8.0-beta.2

**Sin emoticonos.** Fuera la cadena de «Unificar» y «Unificar datos», el símbolo de aviso de «Avisos» (los
avisos se listan con «•») y el candado del pie («Procesamiento 100 % local…»).

**La etiqueta del dato principal.** Al unificar, el grupo se quedaba con la etiqueta del dato que aparece
primero (por ejemplo, al unir `[DOMICILIO PERSONA 1]`, `[DIRECCIÓN 3]`, `[DOMICILIO 1]` y `[DIRECCIÓN 4]`
con `[DOMICILIO 1]` como principal, salía `[DOMICILIO PERSONA 1]`). Ahora se queda exactamente la del
principal, en cualquier tipo de dato. Pruebas: `test_se_queda_la_etiqueta_del_principal` y
`test_se_queda_la_etiqueta_del_principal_persona`.
