# Pendientes para próximas versiones

Mejoras apuntadas durante las pruebas. Cuando se desarrollan, pasan al apartado «Hecho» con la versión.
En este archivo, solo datos inventados.

_No hay pendientes abiertos._

## Hecho

### 0.8.0-beta.2

**Sin emoticonos.** Fuera la cadena de «Unificar» y «Unificar datos», el símbolo de aviso de «Avisos» (los
avisos se listan con «•») y el candado del pie («Procesamiento 100 % local…»).

**La etiqueta del dato principal.** Al unificar, el grupo se quedaba con la etiqueta del dato que aparece
primero (por ejemplo, al unir `[DOMICILIO PERSONA 1]`, `[DIRECCIÓN 3]`, `[DOMICILIO 1]` y `[DIRECCIÓN 4]`
con `[DOMICILIO 1]` como principal, salía `[DOMICILIO PERSONA 1]`). Ahora se queda exactamente la del
principal, en cualquier tipo de dato. Pruebas: `test_se_queda_la_etiqueta_del_principal` y
`test_se_queda_la_etiqueta_del_principal_persona`.
