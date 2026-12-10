"""Componentes reutilizables de la interfaz."""
from __future__ import annotations

import traceback
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from .iconos import icono_pdf


def refrescar_estilo(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


class Tarjeta(QFrame):
    def __init__(self, titulo: str | None = None, ayuda: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("tarjeta")
        sombra = QGraphicsDropShadowEffect(self)
        sombra.setBlurRadius(18)
        sombra.setOffset(0, 2)
        sombra.setColor(Qt.GlobalColor.lightGray)
        self.setGraphicsEffect(sombra)
        self.capa = QVBoxLayout(self)
        self.capa.setContentsMargins(22, 18, 22, 20)
        self.capa.setSpacing(10)
        if titulo:
            t = QLabel(titulo)
            t.setObjectName("tituloTarjeta")
            self.capa.addWidget(t)
        if ayuda:
            a = QLabel(ayuda)
            a.setObjectName("ayuda")
            a.setWordWrap(True)
            self.capa.addWidget(a)


class Pasos(QWidget):
    """Indicador de pasos de la cabecera: 1 Cargar › 2 Revisar › 3 Guardar."""

    def __init__(self, nombres: list[str], parent=None):
        super().__init__(parent)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(4)
        self.etiquetas: list[QLabel] = []
        for i, nombre in enumerate(nombres):
            if i:
                f = QLabel("›")
                f.setObjectName("flecha")
                capa.addWidget(f)
            l = QLabel(f"{i + 1}  {nombre}")
            l.setObjectName("paso")
            l.setFixedHeight(28)
            capa.addWidget(l)
            self.etiquetas.append(l)
        self.activar(0)

    def activar(self, indice: int) -> None:
        for i, l in enumerate(self.etiquetas):
            l.setProperty("activo", i == indice)
            l.setProperty("hecho", i < indice)
            refrescar_estilo(l)


class ZonaSoltar(QFrame):
    archivo = Signal(list)  # list[Path]: uno o varios PDF del mismo expediente

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("zona")
        self.setAcceptDrops(True)
        self.setMinimumHeight(240)
        capa = QVBoxLayout(self)
        capa.setAlignment(Qt.AlignCenter)
        capa.setSpacing(8)

        icono = QLabel()
        icono.setPixmap(icono_pdf(72))
        icono.setAlignment(Qt.AlignCenter)
        titulo = QLabel("Arrastra aquí uno o varios PDF")
        titulo.setObjectName("zonaTitulo")
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setWordWrap(True)
        texto = QLabel("o selecciónalos desde tu equipo. Varios documentos de la misma operación\n"
                       "se anonimizan juntos: la misma persona tendrá la misma etiqueta en todos.")
        texto.setObjectName("zonaTexto")
        texto.setAlignment(Qt.AlignCenter)
        self.boton = QPushButton("Seleccionar PDF…")
        self.boton.setObjectName("primario")
        self.boton.setCursor(Qt.PointingHandCursor)

        self.progreso = QProgressBar()
        self.progreso.setFixedWidth(320)
        self.progreso.setRange(0, 100)
        self.progreso.hide()
        self.estado = QLabel("")
        self.estado.setObjectName("zonaTexto")
        self.estado.setAlignment(Qt.AlignCenter)
        self.estado.hide()

        for w in (icono, titulo, texto):
            capa.addWidget(w)
        capa.addSpacing(6)
        capa.addWidget(self.boton, alignment=Qt.AlignCenter)
        capa.addWidget(self.estado)
        capa.addWidget(self.progreso, alignment=Qt.AlignCenter)

    def ocupado(self, activo: bool, mensaje: str = "") -> None:
        self.boton.setEnabled(not activo)
        self.setAcceptDrops(not activo)
        self.progreso.setVisible(activo)
        self.estado.setVisible(activo)
        self.estado.setText(mensaje)
        self.progreso.setValue(0)

    def _resaltar(self, activo: bool) -> None:
        self.setProperty("activo", activo)
        refrescar_estilo(self)

    @staticmethod
    def _pdf_de(evento) -> list[Path]:
        urls = evento.mimeData().urls() if evento.mimeData().hasUrls() else []
        return [Path(u.toLocalFile()) for u in urls if Path(u.toLocalFile()).suffix.lower() == ".pdf"]

    def dragEnterEvent(self, e):  # noqa: N802
        if self._pdf_de(e):
            e.acceptProposedAction()
            self._resaltar(True)

    def dragLeaveEvent(self, e):  # noqa: N802
        self._resaltar(False)

    def dropEvent(self, e):  # noqa: N802
        self._resaltar(False)
        rutas = self._pdf_de(e)
        if rutas:
            self.archivo.emit(rutas)


class _Ejecutor(QObject):
    progreso = Signal(int)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, funcion: Callable):
        super().__init__()
        self.funcion = funcion

    def ejecutar(self) -> None:
        try:
            self.terminado.emit(self.funcion(self.progreso.emit))
        except ValueError as e:
            self.fallo.emit(str(e))
        except PermissionError:
            self.fallo.emit("No se puede escribir el archivo. ¿Está abierto en otro programa? "
                            "Ciérralo o elige otra ubicación.")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.fallo.emit(f"Se ha producido un error inesperado al procesar el PDF.\n\nDetalle: {e}")


def en_segundo_plano(padre: QObject, funcion: Callable, al_progreso, al_terminar, al_fallar) -> QThread:
    """Ejecuta `funcion(progreso)` en un hilo para que la ventana no se congele."""
    hilo = QThread(padre)
    ejecutor = _Ejecutor(funcion)
    ejecutor.moveToThread(hilo)
    hilo.started.connect(ejecutor.ejecutar)
    ejecutor.progreso.connect(al_progreso)
    ejecutor.terminado.connect(al_terminar)
    ejecutor.fallo.connect(al_fallar)
    for s in (ejecutor.terminado, ejecutor.fallo):
        s.connect(hilo.quit)
    hilo.finished.connect(ejecutor.deleteLater)
    hilo.finished.connect(hilo.deleteLater)
    hilo._ejecutor = ejecutor  # mantener referencia viva
    hilo.start()
    return hilo
