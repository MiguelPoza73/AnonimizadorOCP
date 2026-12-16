# Pendientes para próximas versiones

Mejoras apuntadas durante las pruebas. Cuando se desarrollan, pasan al apartado «Hecho» con la versión.

## Sello circular del notario en las páginas escaneadas

En los anexos escaneados (certificaciones, justificantes) el notario estampa un sello circular con su nombre
y su plaza («NOTARÍA DE D. NOMBRE APELLIDO APELLIDO · CIUDAD») en una esquina de cada hoja. El OCR no lee el
texto en círculo, así que el nombre queda a la vista. El membrete de la primera página ya se tapa (ver
«Hecho»); falta localizar este sello en las páginas OCR (por ejemplo, una zona de la imagen con forma
circular y letras sueltas del OCR alrededor) y taparlo entero como `[SELLO NOTARIO n]`.

## Hecho

### 0.7.0-beta.4

**Sociedades con el nombre entre comillas.** `"Nombre de la Sociedad SL"`, `«Nombre de la Sociedad, S.L.»`,
`“NOMBRE DE LA SOCIEDAD” S.L.`, `““NOMBRE DE LA SOCIEDAD SL”`, `""NOMBRE DE LA SOCIEDAD SL"` y
`“NOMBRE DE LA SOCIEDAD SL”` se tapan enteros (comillas, conectores en minúscula y forma jurídica) en
escrituras, informes y páginas OCR, y comparten `[SOCIEDAD n]` con las apariciones sin comillas o sin forma
jurídica. Pruebas: `test_sociedades_entre_comillas` (`tests/test_detectores.py`) y
`test_sociedad_entre_comillas` (`tests/test_informe.py`).

**Datos de otros tipos etiquetados como Personas en páginas OCR.** Los valores de nombre se limpian antes de
darlos por persona (datos inventados):

| Texto leído por OCR | Ahora |
|---|---|
| `NIF/NIE Derecho Domicilio fiscal ; K 5` | No se etiqueta (rótulos) |
| `NOTARIA 12 DE CIUDAD. os del …`, `… ro. Solo …` (una por página) | `[NOTARÍA n]`, una sola en todas las páginas, sin los restos |
| `IBAN DEL ORDENANTE`, `IBAN DEL BENEFICIARIO` | No se etiquetan; el IBAN que sigue, `[IBAN n]` |
| `EMPRESA FICTICIA S L …`, `Z EMPRESA FICTICIA S L '`, `EMPRESA FICTICIA $ L, …`, `Empresa Ficticia S L Titulares: …` | Una sola `[SOCIEDAD n]`, sin los restos |
| `Es0000000000000000 0000 p` | `[IBAN n]` |

Pruebas: página escaneada ficticia de Catastro y justificante de transferencia
(`crear_justificantes_escaneados` en `tests/generar_fixtures.py`) y sus pruebas en `tests/test_ocr.py`.

**Membrete del notario en la primera página.** El recuadro de la cabecera (nombre del notario, dirección,
teléfono, correo, web), que suele ser una imagen, se lee por OCR y se tapa línea a línea; el nombre lleva la
misma etiqueta que el notario del texto. Si el OCR no sabe leerlo (sello circular), se tapa la imagen
entera como `[SELLO NOTARIO n]`. Pruebas: `test_membrete_del_notario` y `test_sello_ilegible_se_tapa_entero`.
