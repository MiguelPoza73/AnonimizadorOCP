"""Pantalla de revisión: unificar datos a mano, separar y avisos plegados (sin pantalla)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QItemSelectionModel  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from anonimizador.core.expediente import analizar_expediente  # noqa: E402
from generar_fixtures import crear_escritura, crear_hoja_cotejo  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def rutas(tmp_path_factory):
    d = tmp_path_factory.mktemp("gui")
    return [crear_escritura(d / "e.pdf"),
            crear_hoja_cotejo(d / "h.pdf", {"comprador": "JUAN PRUEBAS", "nombre": "JUAN PRUEBAS"})]


@pytest.fixture()
def ventana(qapp, rutas):
    from anonimizador.gui.ventana_principal import VentanaPrincipal
    v = VentanaPrincipal()
    v._analisis_listo(analizar_expediente(rutas))
    yield v
    v.close()


def _fila(v, valor):
    return next(i for i, g in enumerate(v.exp.grupos) if valor in g.valores)


def _seleccionar(v, *filas):
    v.tabla.clearSelection()
    modelo = v.tabla.selectionModel()
    for f in filas:
        modelo.select(v.tabla.model().index(f, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)


def _elegir(monkeypatch, valor):
    import anonimizador.gui.ventana_principal as vp
    monkeypatch.setattr(vp, "elegir_principal", lambda padre, grupos: next(g for g in grupos if valor in g.valores))


def test_boton_unificar_se_activa_con_dos_filas(ventana):
    _seleccionar(ventana, 0)
    assert not ventana.panel_unir.btn_unificar.isEnabled()
    _seleccionar(ventana, 0, 1)
    assert ventana.panel_unir.btn_unificar.isEnabled() and ventana.panel_unir.btn_unificar.text() == "Unificar (2)"


def test_unificar_y_separar_desde_la_pantalla(ventana, monkeypatch):
    _elegir(monkeypatch, "JUAN EJEMPLO PRUEBAS")
    filas = ventana.tabla.rowCount()
    _seleccionar(ventana, _fila(ventana, "JUAN EJEMPLO PRUEBAS"), _fila(ventana, "JUAN PRUEBAS"))
    ventana._unificar()
    assert ventana.tabla.rowCount() == filas - 1
    assert ventana.panel_unir.lista_unidos.count() == 1
    separar = [b for b in ventana.panel_unir.findChildren(QPushButton) if b.text() == "Separar"]
    assert len(separar) == 1
    separar[0].click()
    assert ventana.tabla.rowCount() == filas and ventana.panel_unir.lista_unidos.count() == 0


def test_cancelar_no_cambia_nada(ventana, monkeypatch):
    import anonimizador.gui.ventana_principal as vp
    monkeypatch.setattr(vp, "elegir_principal", lambda padre, grupos: None)
    filas = ventana.tabla.rowCount()
    _seleccionar(ventana, 0, 1)
    ventana._unificar()
    assert ventana.tabla.rowCount() == filas and ventana.exp.unidos_a_mano == []


def test_filas_ocultas_no_se_unifican(ventana):
    juan, otro = _fila(ventana, "JUAN EJEMPLO PRUEBAS"), _fila(ventana, "LUCÍA FALSA MODELO")
    _seleccionar(ventana, juan, otro)
    ventana.filtro_txt.setText("LUCÍA")
    assert [g.valores[0] for g in ventana._grupos_seleccionados()] == ["LUCÍA FALSA MODELO"]


def test_avisos_plegados(ventana):
    panel = ventana.panel_unir
    panel.poner_avisos(["Página 3 escaneada.", "Página 4 sin texto."])
    assert not panel.btn_avisos.isHidden() and panel.btn_avisos.text() == "Avisos (2) ▾"
    assert panel.lbl_avisos.isHidden()
    panel.btn_avisos.click()
    assert not panel.lbl_avisos.isHidden() and "Página 4 sin texto." in panel.lbl_avisos.text()
    panel.btn_avisos.click()
    assert panel.lbl_avisos.isHidden()
    panel.poner_avisos([])
    assert panel.btn_avisos.isHidden() and panel.lbl_avisos.isHidden()


def test_botones_de_abajo_no_cambian(ventana):
    pagina = ventana.paginas.widget(ventana.P_REVISAR)
    textos = [b.text() for b in pagina.findChildren(QPushButton) if not ventana.panel_unir.isAncestorOf(b)
              and not ventana.panel_sug.isAncestorOf(b)]
    assert textos == ["←  Cambiar documentos", "+  Añadir término", "Generar PDF anonimizados  →"]


def test_elegir_principal_preselecciona_el_que_mas_aparece(ventana):
    from anonimizador.gui.unificar import _crear_dialogo
    grupos = sorted(ventana.exp.grupos[:3], key=lambda g: g.veces)  # el que más aparece, el último
    dialogo, opciones = _crear_dialogo(ventana, grupos)
    marcado = next(i for i, o in enumerate(opciones) if o.isChecked())
    assert grupos[marcado].veces == max(g.veces for g in grupos)
    assert dialogo.windowTitle() == f"Unificar {len(grupos)} datos en uno"


def test_contador_se_actualiza_al_filtrar(ventana):
    juan, otro = _fila(ventana, "JUAN EJEMPLO PRUEBAS"), _fila(ventana, "LUCÍA FALSA MODELO")
    _seleccionar(ventana, juan, otro)
    ventana.filtro_txt.setText("LUCÍA")
    assert not ventana.panel_unir.btn_unificar.isEnabled()
    assert ventana.panel_unir.btn_unificar.text() == "Unificar (1)"


def test_fila_unida_queda_visible(ventana, monkeypatch):
    _elegir(monkeypatch, "Sabadell")
    juan, sabadell = _fila(ventana, "JUAN EJEMPLO PRUEBAS"), _fila(ventana, "Sabadell")
    _seleccionar(ventana, juan, sabadell)
    ventana.filtro_cat.setCurrentIndex(ventana.filtro_cat.findData("personas"))  # oculta "Sabadell"…
    ventana.filtro_cat.blockSignals(True)
    _seleccionar(ventana, juan, sabadell)
    unidos = [ventana.exp.grupos[juan], ventana.exp.grupos[sabadell]]
    monkeypatch.setattr(ventana, "_grupos_seleccionados", lambda: unidos)
    ventana.filtro_cat.blockSignals(False)
    ventana._unificar()
    fila = next(i for i, g in enumerate(ventana.exp.grupos) if g.union is not None)
    assert not ventana.tabla.isRowHidden(fila)


def test_sin_emoticonos(ventana):
    """Sin la cadena de «Unificar», el aviso de «Avisos» ni el candado del pie."""
    from PySide6.QtWidgets import QLabel
    textos = [w.text() for w in ventana.findChildren(QPushButton) + ventana.findChildren(QLabel)]
    ventana.panel_unir.poner_avisos(["Página 3 escaneada."])
    textos += [ventana.panel_unir.btn_avisos.text(), ventana.panel_unir.lbl_avisos.text()]
    for simbolo in ("⛓", "⚠", "🔒"):
        assert not any(simbolo in t for t in textos), simbolo
    assert any("Procesamiento 100 % local" in t for t in textos)
