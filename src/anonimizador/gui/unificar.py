"""Pantalla de revisión: panel «Unificar datos» (en el sitio de los avisos) y ventana para elegir el
dato principal al unir varias filas en una."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QPushButton, QRadioButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ..core.expediente import Grupo

AYUDA = ("Selecciona en la tabla dos o más filas que sean el mismo dato (Ctrl+clic o Mayús+clic) y pulsa "
         "Unificar.")


def _desplazable(contenido: QWidget, alto_maximo: int) -> QScrollArea:
    """Zona con barra de desplazamiento para que el panel no le quite la altura a la tabla."""
    zona = QScrollArea()
    zona.setWidget(contenido)
    zona.setWidgetResizable(True)
    zona.setFrameShape(QFrame.NoFrame)
    zona.setMaximumHeight(alto_maximo)
    zona.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
    return zona


class PanelUnificar(QFrame):
    """Unificar filas a mano, deshacer lo unido y, plegados en un botón, los avisos del análisis."""

    unificar_pulsado = Signal()
    separar_pulsado = Signal(object)  # el Grupo a separar

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("aviso")
        capa = QVBoxLayout(self)
        capa.setContentsMargins(10, 8, 10, 8)
        capa.setSpacing(4)

        cabecera = QHBoxLayout()
        titulo = QLabel("<b>⛓ Unificar datos</b>")
        self.btn_avisos = QPushButton()
        self.btn_avisos.setCheckable(True)
        self.btn_avisos.setCursor(Qt.PointingHandCursor)
        self.btn_avisos.toggled.connect(self._plegar_avisos)
        self.btn_avisos.hide()
        cabecera.addWidget(titulo)
        cabecera.addStretch()
        cabecera.addWidget(self.btn_avisos)
        capa.addLayout(cabecera)

        self.lbl_avisos = QLabel()
        self.lbl_avisos.setWordWrap(True)
        self.lbl_avisos.hide()
        self.zona_avisos = _desplazable(self.lbl_avisos, 90)
        self.zona_avisos.hide()
        capa.addWidget(self.zona_avisos)

        fila = QHBoxLayout()
        ayuda = QLabel(AYUDA)
        ayuda.setWordWrap(True)
        self.btn_unificar = QPushButton()
        self.btn_unificar.setObjectName("primario")
        self.btn_unificar.setCursor(Qt.PointingHandCursor)
        self.btn_unificar.clicked.connect(self.unificar_pulsado)
        fila.addWidget(ayuda, 1)
        fila.addWidget(self.btn_unificar)
        capa.addLayout(fila)

        self.lbl_unidos = QLabel("<b>Unidos a mano</b>")
        self.lbl_unidos.hide()
        capa.addWidget(self.lbl_unidos)
        self.lista_unidos = QVBoxLayout()
        self.lista_unidos.setSpacing(2)
        self.lista_unidos.setContentsMargins(0, 0, 0, 0)
        contenedor = QWidget()
        contenedor.setLayout(self.lista_unidos)
        self.zona_unidos = _desplazable(contenedor, 76)
        capa.addWidget(self.zona_unidos)
        self.poner_seleccion(0)

    def _plegar_avisos(self, abierto: bool) -> None:
        self.lbl_avisos.setVisible(abierto)
        self.zona_avisos.setVisible(abierto)

    def poner_avisos(self, avisos: list[str]) -> None:
        self.btn_avisos.blockSignals(True)
        self.btn_avisos.setChecked(False)
        self.btn_avisos.blockSignals(False)
        self.btn_avisos.setText(f"⚠ Avisos ({len(avisos)}) ▾")
        self.btn_avisos.setVisible(bool(avisos))
        self.lbl_avisos.setText("⚠  " + "\n⚠  ".join(avisos) if avisos else "")
        self._plegar_avisos(False)

    def poner_seleccion(self, n: int) -> None:
        self.btn_unificar.setText(f"⛓ Unificar ({n})")
        self.btn_unificar.setEnabled(n >= 2)

    def poner_unidos(self, grupos: list[Grupo]) -> None:
        while self.lista_unidos.count():
            item = self.lista_unidos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.lbl_unidos.setVisible(bool(grupos))
        self.zona_unidos.setVisible(bool(grupos))
        for g in grupos:
            fila = QWidget()
            capa = QHBoxLayout(fila)
            capa.setContentsMargins(0, 0, 0, 0)
            completo = f"{g.etiqueta} ({len(g.union.partes)} datos): " + " / ".join(g.valores)
            texto = QLabel(completo if len(completo) <= 90 else completo[:89] + "…")
            texto.setToolTip(completo)
            separar = QPushButton("Separar")
            separar.setCursor(Qt.PointingHandCursor)
            separar.clicked.connect(lambda _=False, g_=g: self.separar_pulsado.emit(g_))
            capa.addWidget(texto, 1)
            capa.addWidget(separar)
            self.lista_unidos.addWidget(fila)


def _crear_dialogo(padre: QWidget, grupos: list[Grupo]) -> tuple[QDialog, list[QRadioButton]]:
    dlg = QDialog(padre)
    dlg.setWindowTitle(f"Unificar {len(grupos)} datos en uno")
    dlg.setMinimumWidth(480)
    capa = QVBoxLayout(dlg)
    capa.setContentsMargins(20, 18, 20, 16)
    explicacion = QLabel("¿Cuál es el dato principal? Los demás pasarán a ser el mismo dato, con su tipo y su "
                         "etiqueta.")
    explicacion.setWordWrap(True)
    capa.addWidget(explicacion)
    opciones = []
    for g in grupos:
        veces = "vez" if g.veces == 1 else "veces"
        opcion = QRadioButton(f"{g.etiqueta}  {g.valor}  ·  {g.nombre_categoria}  ·  {g.veces} {veces}")
        opciones.append(opcion)
        capa.addWidget(opcion)
    mas = max(range(len(grupos)), key=lambda i: (grupos[i].veces, -i))  # empate: el primero
    opciones[mas].setChecked(True)
    botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    botones.button(QDialogButtonBox.Ok).setText("Unificar")
    botones.button(QDialogButtonBox.Cancel).setText("Cancelar")
    botones.accepted.connect(dlg.accept)
    botones.rejected.connect(dlg.reject)
    capa.addWidget(botones)
    return dlg, opciones


def elegir_principal(padre: QWidget, grupos: list[Grupo]) -> Grupo | None:
    """Pregunta cuál de los grupos es el principal. None si se cancela."""
    dlg, opciones = _crear_dialogo(padre, grupos)
    if dlg.exec() != QDialog.Accepted:
        return None
    return next(g for g, o in zip(grupos, opciones) if o.isChecked())
