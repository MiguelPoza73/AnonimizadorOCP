"""Componentes reutilizables de la interfaz."""
from __future__ import annotations

import traceback
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from .iconos import icono_flecha, icono_pdf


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


class TarjetaOpcion(QFrame):
    """Opción grande de la pantalla de inicio: dibujo del proceso, título, explicación y botón.
    Toda la tarjeta se puede pulsar."""

    pulsada = Signal()

    def __init__(self, titulo: str, texto: str, puntos: list[str], ilustracion: list[tuple[str, object]],
                 boton: str, parent=None):
        super().__init__(parent)
        self.setObjectName("opcion")
        self.setCursor(Qt.PointingHandCursor)
        c = QVBoxLayout(self)
        c.setContentsMargins(28, 24, 28, 26)
        c.setSpacing(12)
        il = QFrame()
        il.setObjectName("ilustracion")
        il.setMinimumHeight(140)
        fila = QHBoxLayout(il)
        fila.setAlignment(Qt.AlignCenter)
        fila.setSpacing(6)
        for pie, dibujo in ilustracion:  # (pie, QPixmap) o ("+", None) o ("→", None)
            if dibujo is None:
                signo = QLabel()
                if pie == "→":
                    signo.setPixmap(icono_flecha())
                else:
                    signo.setText(pie)
                    signo.setObjectName("ilustracionSigno")
                fila.addWidget(signo)
                continue
            caja = QVBoxLayout()
            caja.setSpacing(2)
            img = QLabel()
            img.setPixmap(dibujo)
            img.setAlignment(Qt.AlignCenter)
            texto_pie = QLabel(pie)
            texto_pie.setObjectName("ilustracionPie")
            texto_pie.setAlignment(Qt.AlignCenter)
            caja.addWidget(img)
            caja.addWidget(texto_pie)
            fila.addLayout(caja)
        c.addWidget(il)
        t = QLabel(titulo)
        t.setObjectName("opcionTitulo")
        c.addWidget(t)
        d = QLabel(texto)
        d.setObjectName("opcionTexto")
        d.setWordWrap(True)
        c.addWidget(d)
        for punto in puntos:
            l = QLabel("•  " + punto)
            l.setObjectName("opcionPunto")
            l.setWordWrap(True)
            c.addWidget(l)
        c.addStretch()
        self.boton = QPushButton(boton)
        self.boton.setObjectName("primario")
        self.boton.setStyleSheet("font-size: 11pt; padding: 11px 26px;")
        self.boton.setCursor(Qt.PointingHandCursor)
        self.boton.clicked.connect(self.pulsada)
        c.addWidget(self.boton, alignment=Qt.AlignLeft)

    def _hover(self, activo: bool) -> None:
        self.setProperty("hover", activo)
        refrescar_estilo(self)

    def enterEvent(self, e):  # noqa: N802
        self._hover(True)
        super().enterEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        self._hover(False)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):  # noqa: N802
        if e.button() == Qt.LeftButton:
            self.pulsada.emit()
        super().mouseReleaseEvent(e)


class ZonaArchivo(QFrame):
    """Zona para soltar o elegir un archivo de un tipo (el informe .docx o la tabla .csv).
    Vacía: borde discontinuo con botón; cargada: verde con el nombre y «Cambiar…»."""

    archivo = Signal(Path)

    def __init__(self, numero: int, titulo: str, texto: str, extensiones: tuple[str, ...], icono, boton: str,
                 parent=None):
        super().__init__(parent)
        self.setObjectName("zonaArchivo")
        self.setAcceptDrops(True)
        self.extensiones = extensiones
        self.titulo_base = f"{numero}  {titulo}"
        self.texto_base = texto
        c = QHBoxLayout(self)
        c.setContentsMargins(16, 14, 16, 14)
        c.setSpacing(14)
        img = QLabel()
        img.setPixmap(icono)
        c.addWidget(img)
        t = QVBoxLayout()
        t.setSpacing(2)
        self.lbl_titulo = QLabel()
        self.lbl_titulo.setObjectName("zonaArchivoTitulo")
        self.lbl_nombre = QLabel()
        self.lbl_nombre.setObjectName("zonaArchivoNombre")
        self.lbl_texto = QLabel()
        self.lbl_texto.setObjectName("ayuda")
        self.lbl_texto.setWordWrap(True)
        for x in (self.lbl_titulo, self.lbl_nombre, self.lbl_texto):
            t.addWidget(x)
        c.addLayout(t, 1)
        self.boton = QPushButton(boton)
        self.boton.setCursor(Qt.PointingHandCursor)
        self.texto_boton = boton
        c.addWidget(self.boton)
        self.vaciar()

    def vaciar(self) -> None:
        self.ruta: Path | None = None
        self.lbl_titulo.setText(self.titulo_base)
        self.lbl_nombre.hide()
        self.lbl_texto.setText(self.texto_base)
        self.boton.setText(self.texto_boton)
        self.boton.setObjectName("primario")
        self._estado(cargado=False)

    def cargar(self, ruta: Path, detalle: str) -> None:
        self.ruta = ruta
        self.lbl_titulo.setText(self.titulo_base + "  ✓")
        self.lbl_nombre.setText(ruta.name)
        self.lbl_nombre.show()
        self.lbl_texto.setText(detalle)
        self.boton.setText("Cambiar…")
        self.boton.setObjectName("")
        self._estado(cargado=True)

    def _estado(self, cargado: bool | None = None, activo: bool | None = None) -> None:
        if cargado is not None:
            self.setProperty("cargado", cargado)
        if activo is not None:
            self.setProperty("activo", activo)
        for w in (self, self.lbl_titulo, self.boton):
            refrescar_estilo(w)

    def _de(self, evento) -> Path | None:
        urls = evento.mimeData().urls() if evento.mimeData().hasUrls() else []
        rutas = [Path(u.toLocalFile()) for u in urls]
        return next((r for r in rutas if r.suffix.lower() in self.extensiones), None)

    def dragEnterEvent(self, e):  # noqa: N802
        if self._de(e):
            e.acceptProposedAction()
            self._estado(activo=True)

    def dragLeaveEvent(self, e):  # noqa: N802
        self._estado(activo=False)

    def dropEvent(self, e):  # noqa: N802
        self._estado(activo=False)
        ruta = self._de(e)
        if ruta:
            self.archivo.emit(ruta)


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
            self.fallo.emit(f"Se ha producido un error inesperado al procesar el documento.\n\nDetalle: {e}")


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
