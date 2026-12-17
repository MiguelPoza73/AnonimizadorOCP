# Unificación manual de datos — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** En la pantalla de revisión, el usuario selecciona dos o más filas, pulsa «Unificar», elige el dato principal y quedan como un solo dato (una etiqueta), con «Separar» para deshacerlo; los avisos pasan a un botón dentro del panel donde salían.

**Architecture:** El modelo (`core/expediente.py`) gana `Expediente.unificar(grupos, principal)` y `Expediente.separar(grupo)`, con una copia de los grupos de antes guardada en el grupo unido; `unir(a, b)` (respuesta «Es el mismo») pasa a llamar a `unificar`. La interfaz añade un panel nuevo (`gui/unificar.py`) que sustituye al aviso fijo de `ventana_principal.py` y una ventana para elegir el principal. La detección y el redactor no se tocan.

**Tech Stack:** Python 3.12, PySide6, PyMuPDF, pytest.

**Spec:** `docs/superpowers/specs/2026-12-17-unificacion-manual-design.md`

## Global Constraints

- Los botones de abajo de la pantalla de revisión (Cambiar documentos, Añadir término, Generar) no cambian de sitio ni de orden.
- La unificación ocupa el panel donde salían los avisos; los avisos, en un botón «⚠ Avisos (n) ▾» plegado por defecto, visible solo si hay avisos.
- Unir solo agrupa: no cambia las apariciones de ningún dato ni el redactor; el PDF tapa exactamente lo mismo.
- Tipo y etiqueta del grupo unido: los del principal. Texto original: todos los textos, «A / B / C». Estado marcado: el del principal.
- «Separar» solo para uniones a mano (incluidas las respuestas «Es el mismo»); no para las que hace el programa.
- Principal preseleccionado: el de más apariciones.
- Textos de la interfaz exactos: título «⛓ Unificar datos»; ayuda «Selecciona en la tabla dos o más filas que sean el mismo dato (Ctrl+clic o Mayús+clic) y pulsa Unificar.»; botón «⛓ Unificar (n)»; lista «Unidos a mano»; botón «Separar»; ventana «Unificar n datos en uno»; menú contextual «Unificar seleccionados».
- Versión `0.8.0-beta.1` en `src/anonimizador/__init__.py` y `version_info.txt`.
- Pruebas y repositorio solo con datos ficticios. Commits con las líneas de atribución de la sesión y sin identificadores de modelo.

## Review Focus

- Unir un grupo que ya es una unión a mano con otro, y separar después: debe volver la unión anterior entera (no los datos sueltos) → prueba `test_separar_uniones_encadenadas` (Task 1).
- Unir filas con una etiqueta escrita a mano que no es la principal: se pierde; la del principal escrita a mano se conserva y no se renumera → `test_etiqueta_a_mano_del_principal_se_conserva` (Task 1).
- Una sugerencia del programa que apuntaba a un grupo absorbido debe apuntar al unido y desaparecer si queda entre él y sí mismo → `test_sugerencias_tras_unificar` (Task 1).
- Filas ocultas por el filtro de la tabla no cuentan como seleccionadas para unificar → `test_filas_ocultas_no_se_unifican` (Task 3).
- Desmarcar o editar la etiqueta de la fila unida después de unificar y luego separar: separar restaura el estado de antes de unir (es lo que fija la especificación) → `test_separar_restaura_estado_de_antes` (Task 1).

---

### Task 1: Modelo — unificar y separar

**Files:**
- Modify: `src/anonimizador/core/expediente.py`
- Test: `tests/test_expediente.py`

**Interfaces:**
- Produces:
  - `@dataclass class UnionManual: partes: list[Grupo]; activas: dict[int, bool]` — `partes`: copias de los grupos tal como estaban (`Grupo(list(g.miembros), g.etiqueta, g.motivo, g.fija, g.union)`), el principal primero; `activas`: `id(entidad) -> activa` antes de unir.
  - Campo nuevo `Grupo.union: UnionManual | None = None`.
  - `Expediente.unificar(self, grupos: list[Grupo], principal: Grupo) -> Grupo` — `principal` debe estar en `grupos` y `len(grupos) >= 2` (si no, `ValueError`). Devuelve el mismo objeto `principal`, ya con todos los miembros (los suyos primero), `union` puesta, `motivo = principal.motivo or "unidos a mano"`, todas las entidades con el `activa` que tenía el principal; quita los demás de `self.grupos`, redirige y depura `self.sugerencias` como hace hoy `unir`, y llama a `renumerar()`.
  - `Expediente.separar(self, grupo: Grupo) -> list[Grupo]` — requiere `grupo.union` (si no, `ValueError`); quita `grupo` de `self.grupos`, vuelve a meter los grupos de `grupo.union.partes` (con sus propias listas de miembros y su `union` interior), restaura `activa` de cada entidad y, en las partes con `fija=True`, su etiqueta; `renumerar()`; devuelve las partes.
  - Propiedad `Expediente.unidos_a_mano -> list[Grupo]`: `[g for g in self.grupos if g.union is not None]`, en el orden de la tabla.
  - `Expediente.unir(a, b)` pasa a ser `return self.unificar([a, b], a)`.
  - `_plantilla(g)`: la preferencia por la plantilla con `{persona}` solo entre los miembros de la misma categoría que `g.miembros[0]` (así manda el principal).

- [ ] **Step 1: Write the failing tests** (en `tests/test_expediente.py`; reutilizan los fixtures `exp`, `_grupo` y el patrón escritura + hoja con «JUAN PRUEBAS» de `test_coincidencia_dudosa_se_propone_y_se_puede_unir`)

```python
def test_unificar_con_principal(tmp_path): ...
    # escritura + hoja con "JUAN PRUEBAS"; juan = _grupo("JUAN EJEMPLO PRUEBAS"), inc = _grupo("JUAN PRUEBAS")
    # u = exp.unificar([inc, juan], principal=juan)
    assert u is juan and inc not in exp.grupos
    assert u.valores[0] == "JUAN EJEMPLO PRUEBAS" and "JUAN PRUEBAS" in u.valores
    assert u.etiqueta == "[PERSONA 1]" and u.veces == veces_juan + veces_inc
    assert u in exp.unidos_a_mano

def test_unificar_tipos_distintos_manda_el_principal(exp):
    # juan (personas, con [DNI PERSONA 1]) unido a sabadell = _grupo("Sabadell") (domicilios), principal sabadell
    assert u.categoria == "domicilios" and u.etiqueta.startswith("[MUNICIPIO")
    dni = next(g for g in exp.grupos if g.categoria == "documentos" and "12345678Z" in g.valores)
    assert re.fullmatch(r"\[DNI \d+\]", dni.etiqueta)          # ya no cuelga de una persona
    # al revés (principal juan): u.categoria == "personas" y u.etiqueta == "[PERSONA 1]"

def test_etiqueta_a_mano_del_principal_se_conserva(exp):
    # exp.cambiar_etiqueta(juan, "[COMPRADOR]") -> "[COMPRADOR 1]"; unificar([juan, otro], juan)
    assert u.etiqueta == "[COMPRADOR 1]" and u.fija
    # si la etiqueta a mano era la del no principal: desaparece de exp.grupos

def test_estado_marcado_lo_pone_el_principal(exp):
    # otro.activa = False; unificar([juan, otro], juan) -> u.activa is True y todas sus entidades activas

def test_separar_restaura_estado_de_antes(exp):
    # foto = [(g.etiqueta, g.categoria, list(g.valores), g.activa) for g in exp.grupos]
    # otro.activa = False; u = unificar([juan, otro], juan); u.activa = False; exp.cambiar_etiqueta(u, "[X]")
    # exp.separar(u)
    assert [(g.etiqueta, g.categoria, list(g.valores), g.activa) for g in exp.grupos] == foto
    assert exp.unidos_a_mano == []

def test_separar_uniones_encadenadas(exp):
    # u1 = unificar([a, b], a); u2 = unificar([u1, c], c); partes = exp.separar(u2)
    assert u1 in partes and u1.union is not None and set(u1.valores) == set(a_valores + b_valores)
    assert u1 in exp.unidos_a_mano

def test_sugerencias_tras_unificar(tmp_path):
    # escritura + hoja con "JUAN PRUEBAS": unificar([sug.b, sug.a], sug.a) quita esa sugerencia;
    # ninguna sugerencia restante tiene s.a is s.b ni apunta a un grupo que ya no está en exp.grupos

def test_es_el_mismo_igual_que_antes(tmp_path):
    # mismo caso que test_coincidencia_dudosa_se_propone_y_se_puede_unir: exp.unir(sug.a, sug.b)
    # da la etiqueta "[PERSONA 1]" y además queda en exp.unidos_a_mano (se puede separar)

def test_unificar_valida_argumentos(exp):
    with pytest.raises(ValueError): exp.unificar([juan], juan)
    with pytest.raises(ValueError): exp.unificar([juan, otro], tercero)
    with pytest.raises(ValueError): exp.separar(juan)        # no es una unión a mano
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_expediente.py -q -k "unificar or separar or sugerencias_tras or es_el_mismo or etiqueta_a_mano or estado_marcado"`
Expected: FAIL (`AttributeError: 'Expediente' object has no attribute 'unificar'`)

- [ ] **Step 3: Implement `UnionManual`, `Grupo.union`, `Expediente.unificar`, `Expediente.separar`, `Expediente.unidos_a_mano`, `unir` vía `unificar` y el ajuste de `_plantilla` en `src/anonimizador/core/expediente.py`**

`Grupo` debe seguir siendo comparable por identidad en las listas (las pruebas usan `in` y `is`); si `@dataclass` genera `__eq__`, usar `eq=False` en `Grupo` o comparar con `is` en `unificar`/`separar` y en la limpieza de `self.grupos` (`[g for g in self.grupos if not any(g is x for x in quitar)]`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_expediente.py -q`
Expected: PASS (todas, también las existentes)

- [ ] **Step 5: Commit**

```bash
git add src/anonimizador/core/expediente.py tests/test_expediente.py
git commit -m "Expediente: unificar datos eligiendo el principal y separar uniones a mano"
```

### Task 2: Regresión — lo tapado, la tabla de consulta y la restauración no cambian

**Files:**
- Test: `tests/test_expediente.py`, `tests/test_restaurador.py`

**Interfaces:**
- Consumes: `Expediente.unificar`, `Expediente.separar` (Task 1); `anonimizar_expediente`, `exportar_csv_expediente`, `leer_tabla`, `analizar_informe`, `restaurar`, `texto_docx` (existentes).

- [ ] **Step 1: Write the tests**

```python
# tests/test_expediente.py
def test_unificar_no_cambia_lo_tapado(tmp_path):
    # escritura + hoja con "JUAN PRUEBAS"; antes = [_tapado(a) for a in exp.documentos]
    # exp.unificar([juan, inc], juan); despues = [_tapado(a) for a in exp.documentos]
    assert antes == despues
    resultados = anonimizar_expediente(exp, tmp_path / "salida")
    assert all(r.correcto for r in resultados)
    texto_hoja = "".join(p.get_text() for p in pymupdf.open(resultados[1].ruta_salida))
    assert "[PERSONA 1]" in texto_hoja and "JUAN" not in texto_hoja
    csv = exportar_csv_expediente(exp, tmp_path / "t.csv").read_text(encoding="utf-8-sig")
    assert csv.count("[PERSONA 1];") == 1 and "JUAN EJEMPLO PRUEBAS / JUAN PRUEBAS" in csv

# tests/test_restaurador.py
def test_restaura_con_datos_unidos_a_mano(tmp_path):
    # mismo expediente unido; anonimizar_expediente; exportar_csv_expediente; informe docx con "[PERSONA 1] firma."
    # rest = analizar_informe(informe, csv); res = restaurar(rest, ruta_restaurada_por_defecto(informe))
    assert res.correcto and "Juan Ejemplo Pruebas firma." in texto_docx(res.ruta_salida)
```

- [ ] **Step 2: Run them**

Run: `python -m pytest tests/test_expediente.py::test_unificar_no_cambia_lo_tapado tests/test_restaurador.py::test_restaura_con_datos_unidos_a_mano -q`
Expected: PASS (si falla, el fallo está en Task 1: corregir allí, no en la prueba)

- [ ] **Step 3: Commit**

```bash
git add tests/test_expediente.py tests/test_restaurador.py
git commit -m "Pruebas: unificar no cambia lo tapado, la tabla de consulta ni la restauración"
```

### Task 3: Interfaz — panel «Unificar datos», avisos plegados y ventana del principal

**Files:**
- Create: `src/anonimizador/gui/unificar.py`
- Modify: `src/anonimizador/gui/ventana_principal.py` (`_pagina_revisar`, `_analisis_listo`, `_rellenar_tabla`, `_resolver_sugerencia`; quitar el uso de `self.lbl_avisos` suelto)
- Test: `tests/test_gui_unificar.py` (nuevo)

**Interfaces:**
- Consumes: `Expediente.unificar`, `Expediente.separar`, `Expediente.unidos_a_mano`, `Grupo.veces`, `Grupo.etiqueta`, `Grupo.valores`, `Grupo.nombre_categoria` (Task 1).
- Produces (en `gui/unificar.py`):
  - `class PanelUnificar(QFrame)` con `objectName "aviso"` (mismo estilo que el panel de avisos de hoy). Señales `unificar_pulsado = Signal()` y `separar_pulsado = Signal(object)` (emite el `Grupo`). Atributos `btn_avisos: QPushButton` (checkable), `lbl_avisos: QLabel`, `btn_unificar: QPushButton`, `lista_unidos: QVBoxLayout`. Métodos:
    - `poner_avisos(avisos: list[str]) -> None` — `btn_avisos` con texto `f"⚠ Avisos ({len(avisos)}) ▾"`, visible solo si hay avisos, desmarcado; `lbl_avisos` con `"⚠  " + "\n⚠  ".join(avisos)`, visible solo cuando `btn_avisos` está marcado.
    - `poner_seleccion(n: int) -> None` — `btn_unificar.setText(f"⛓ Unificar ({n})")` y activo si `n >= 2`.
    - `poner_unidos(grupos: list[Grupo]) -> None` — título «Unidos a mano» y una fila por grupo: `f"{g.etiqueta} ({len(g.union.partes)} datos): " + " / ".join(g.valores)` (recortado con elipsis a 90 caracteres, completo en el tooltip) y un botón «Separar» que emite `separar_pulsado(g)`; todo oculto si la lista está vacía.
  - `elegir_principal(padre: QWidget, grupos: list[Grupo]) -> Grupo | None` — `QDialog` «Unificar n datos en uno», texto «¿Cuál es el dato principal? Los demás pasarán a ser el mismo dato, con su tipo y su etiqueta.», un `QRadioButton` por grupo con `f"{g.etiqueta}  {g.valor}  ·  {g.nombre_categoria}  ·  {g.veces} {'vez' if g.veces == 1 else 'veces'}"`, preseleccionado el de más `veces` (empate: el primero), botones «Cancelar» / «Unificar». Devuelve el elegido o `None`.
- En `VentanaPrincipal`: `self.panel_unir: PanelUnificar` en el sitio de `self.lbl_avisos` (antes del panel de sugerencias); tabla con `QAbstractItemView.ExtendedSelection`, `itemSelectionChanged → _seleccion_cambiada`, `setContextMenuPolicy(Qt.CustomContextMenu)` con menú «Unificar seleccionados» (activo con ≥2). Métodos nuevos: `_grupos_seleccionados() -> list[Grupo]` (filas seleccionadas y no ocultas, en orden de fila), `_unificar() -> None` (pide `elegir_principal`; si devuelve un grupo, `exp.unificar`, refresca sugerencias, filtro, tabla y `poner_unidos`, y selecciona y muestra la fila del principal), `_separar(g) -> None`. `_resolver_sugerencia` y `_analisis_listo` llaman además a `panel_unir.poner_unidos(self.exp.unidos_a_mano)`; `_analisis_listo` llama a `panel_unir.poner_avisos(exp.avisos)`.

- [ ] **Step 1: Write the failing tests** (`tests/test_gui_unificar.py`; al principio `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` y `pytest.importorskip("PySide6")`; una `QApplication` de módulo; el expediente de escritura + hoja con «JUAN PRUEBAS»; `ventana._analisis_listo(exp)`; `monkeypatch` de `anonimizador.gui.unificar.elegir_principal` en el módulo que lo usa para devolver el grupo «JUAN EJEMPLO PRUEBAS»)

```python
def test_boton_unificar_se_activa_con_dos_filas(ventana): ...
    # seleccionar 1 fila -> not btn_unificar.isEnabled(); seleccionar 2 -> isEnabled() y texto "⛓ Unificar (2)"

def test_unificar_y_separar_desde_la_pantalla(ventana, monkeypatch): ...
    # seleccionar filas de "JUAN EJEMPLO PRUEBAS" y "JUAN PRUEBAS"; ventana._unificar()
    assert ventana.tabla.rowCount() == filas_antes - 1
    assert ventana.panel_unir.lista_unidos.count() == 1
    # pulsar el botón «Separar» de esa fila -> rowCount() == filas_antes y la lista queda vacía

def test_cancelar_no_cambia_nada(ventana, monkeypatch):  # elegir_principal devuelve None -> mismas filas

def test_filas_ocultas_no_se_unifican(ventana):
    # seleccionar 2 filas y ocultar una con el buscador (filtro_txt) -> _grupos_seleccionados() tiene 1

def test_avisos_plegados(ventana):
    # con avisos: btn_avisos visible, lbl_avisos oculto; btn_avisos.click() -> lbl_avisos visible; otro click -> oculto
    # sin avisos (exp de un documento digital): btn_avisos oculto

def test_botones_de_abajo_no_cambian(ventana):
    # en la página de revisión, los textos de los botones de la fila inferior, por orden:
    # ["←  Cambiar documentos", "+  Añadir término", "Generar PDF anonimizados  →"]

def test_elegir_principal_preselecciona_el_que_mas_aparece(qapp):
    # crear el diálogo con 3 grupos (veces 6, 2, 1) sin ejecutarlo (exponer una función interna
    # _crear_dialogo(padre, grupos) -> (QDialog, list[QRadioButton]) que usa elegir_principal) -> el marcado es el de 6
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_gui_unificar.py -q`
Expected: FAIL (`ModuleNotFoundError: anonimizador.gui.unificar`)

- [ ] **Step 3: Implement `gui/unificar.py` and wire it into `ventana_principal.py`**

Estilos: reutilizar los `objectName` existentes (`"aviso"`, `"ayuda"`, `"primario"` para `btn_unificar`); no añadir colores nuevos al `.qss`. La fila de botones inferior de `_pagina_revisar` no se toca.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_unificar.py tests/test_expediente.py -q`
Expected: PASS

- [ ] **Step 5: Look at it** — capturar la pantalla de revisión con el guion offscreen de capturas (expediente ficticio, dos filas seleccionadas, avisos desplegados y una unión hecha) y comprobar a ojo que coincide con la maqueta «Diseño acordado» (panel arriba, botones abajo en su sitio).

- [ ] **Step 6: Commit**

```bash
git add src/anonimizador/gui/unificar.py src/anonimizador/gui/ventana_principal.py tests/test_gui_unificar.py
git commit -m "Revisión: panel Unificar datos, avisos en un botón y ventana para elegir el principal"
```

### Task 4: Documentación, versión y comprobación con los expedientes reales

**Files:**
- Modify: `README.md` (sección nueva «Unificar datos a mano» junto a lo que explica la pantalla de revisión; quitar la descripción de los avisos como franja fija si la hay)
- Modify: `docs/PENDIENTES.md` (los dos pendientes, unificación manual y avisos en un botón, pasan a «Hecho» en 0.8.0-beta.1, con datos inventados)
- Modify: `src/anonimizador/__init__.py`, `version_info.txt` (`0.8.0-beta.1`; en `version_info.txt` también `filevers=(0, 8, 0, 0)` y `prodvers=(0, 8, 0, 0)`)

- [ ] **Step 1: Write the docs and bump the version**

- [ ] **Step 2: Full test suite**

Run: `python -m pytest -q`
Expected: todo PASS

- [ ] **Step 3: Same result on the real test expedientes when nothing is joined**

Run (con las lecturas guardadas del scratchpad): `python <scratchpad>/expedientes/cobertura.py <scratchpad>/expedientes <scratchpad>/expedientes/cob_080.pkl` y comparar con `cob_nuevo.pkl` (0.7.0).
Expected: mismos caracteres tapados en los 5 documentos.

- [ ] **Step 4: Commit, push and CI**

```bash
git add README.md docs/PENDIENTES.md src/anonimizador/__init__.py version_info.txt
git commit -m "Unificación manual de datos (0.8.0-beta.1)"
git push -u origin mejoras
gh api -X POST repos/MiguelPoza73/AnonimizadorOCP/actions/workflows/release.yml/dispatches -f ref=mejoras
```
Expected: el run de `mejoras` termina en `success` (tests, .exe y pruebas de humo).
