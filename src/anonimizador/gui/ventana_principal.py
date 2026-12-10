"""Ventana principal: 1 Cargar › 2 Revisar › 3 Guardar."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import __version__
from ..core.analizador import TODAS, Analisis, analizar
from ..core.ocr import ocr_disponible
from ..core.correspondencias import (correspondencias, exportar_csv, rango_paginas,
                                     ruta_correspondencias_por_defecto)
from ..core.entidades import CATEGORIAS
from ..core.redactor import Resultado, anonimizar, ruta_salida_por_defecto
from .iconos import icono_alerta, icono_app, icono_ok, qicon_app
from .widgets import Pasos, Tarjeta, ZonaSoltar, en_segundo_plano

# Color de texto por categoría en la tabla.
COLORES = {
    "personas": "#1F4F86", "notario": "#6A3D9A", "fechas": "#8A5A00", "documentos": "#A23B3B",
    "bancarios": "#1F6B3A", "catastro": "#0F6E74", "registro": "#4B5D73", "domicilios": "#9C4A1A",
    "sociedades": "#5A4A8A", "contacto": "#2F6DB5", "matriculas": "#6B5B2E", "manual": "#1E2B3A",
}


class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Anonimizador de Escrituras")
        self.setWindowIcon(qicon_app())
        self.setMinimumSize(880, 580)
        # Portátiles con escalado al 125-150 %: la ventana debe caber en pantalla.
        pantalla = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1140, int(pantalla.width() * 0.92)), min(780, int(pantalla.height() * 0.9)))
        self.ajustes = QSettings("AnonimizadorEscrituras", "Anonimizador")
        self.analisis: Analisis | None = None
        self._hilo = None

        raiz = QWidget()
        raiz.setObjectName("fondo")
        capa = QVBoxLayout(raiz)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(0)
        capa.addWidget(self._cabecera())

        self.paginas = QStackedWidget()
        self.paginas.addWidget(self._pagina_cargar())
        self.paginas.addWidget(self._pagina_revisar())
        self.paginas.addWidget(self._pagina_resultado())
        capa.addWidget(self.paginas, 1)
        capa.addWidget(self._pie())
        self.setCentralWidget(raiz)

    # ================================================================ estructura
    def _cabecera(self) -> QWidget:
        cab = QFrame()
        cab.setObjectName("cabecera")
        cab.setFixedHeight(84)
        c = QHBoxLayout(cab)
        c.setContentsMargins(24, 10, 24, 10)
        logo = QLabel()
        logo.setPixmap(icono_app(52))
        textos = QVBoxLayout()
        textos.setSpacing(0)
        t = QLabel("Anonimizador de Escrituras")
        t.setObjectName("titulo")
        s = QLabel("Protección de datos personales en escrituras notariales")
        s.setObjectName("subtitulo")
        textos.addStretch()
        textos.addWidget(t)
        textos.addWidget(s)
        textos.addStretch()
        self.pasos = Pasos(["Cargar", "Revisar", "Guardar"])
        c.addWidget(logo)
        c.addSpacing(10)
        c.addLayout(textos)
        c.addStretch()
        c.addWidget(self.pasos)
        return cab

    def _pie(self) -> QWidget:
        pie = QFrame()
        pie.setObjectName("pie")
        pie.setFixedHeight(30)
        c = QHBoxLayout(pie)
        c.setContentsMargins(24, 0, 24, 0)
        c.addWidget(QLabel("🔒  Procesamiento 100 % local: ningún dato sale de este equipo"))
        c.addStretch()
        c.addWidget(QLabel(f"Versión {__version__}"))
        return pie

    # ---------------------------------------------------------------- página 1
    def _pagina_cargar(self) -> QWidget:
        w = QWidget()
        c = QHBoxLayout(w)
        c.setContentsMargins(32, 22, 32, 22)
        c.setSpacing(18)

        tarjeta = Tarjeta("Documento a anonimizar",
                          "Escrituras y hojas de cotejo en PDF. Las páginas escaneadas se leen por OCR "
                          "(reconocimiento de texto en la imagen), en el propio equipo.")
        self.zona = ZonaSoltar()
        self.zona.boton.clicked.connect(self._elegir_pdf)
        self.zona.archivo.connect(self._analizar)
        tarjeta.capa.addWidget(self.zona, 1)
        c.addWidget(tarjeta, 1)

        cats = Tarjeta("Datos a anonimizar", "Desmarca las categorías que quieras conservar visibles.")
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(8)
        rejilla.setVerticalSpacing(7)
        guardadas = self.ajustes.value("categorias", TODAS)
        guardadas = set(guardadas if isinstance(guardadas, list) else [guardadas])
        # Las categorías que no existían al guardar los ajustes salen marcadas.
        # (la v0.1 no guardaba esta lista: entonces solo "matriculas" es nueva).
        vistas = self.ajustes.value("categorias_vistas", [c for c in TODAS if c != "matriculas"])
        vistas = set(vistas if isinstance(vistas, list) else [vistas])
        self.chips: dict[str, QPushButton] = {}
        for i, clave in enumerate(TODAS):
            nombre, desc = CATEGORIAS[clave]
            b = QPushButton(f"✓  {nombre}")
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(clave in guardadas or clave not in vistas)
            b.setToolTip(desc)
            b.setCursor(Qt.PointingHandCursor)
            b.toggled.connect(lambda on, b=b, n=nombre: b.setText(f"✓  {n}" if on else n))
            b.toggled.emit(b.isChecked())
            rejilla.addWidget(b, i // 2, i % 2)
            self.chips[clave] = b
        cats.capa.addLayout(rejilla)
        cats.capa.addStretch()
        enlaces = QHBoxLayout()
        for texto, valor in (("Marcar todas", True), ("Desmarcar todas", False)):
            e = QPushButton(texto)
            e.setObjectName("enlace")
            e.setCursor(Qt.PointingHandCursor)
            e.clicked.connect(lambda _=False, v=valor: [b.setChecked(v) for b in self.chips.values()])
            enlaces.addWidget(e)
        enlaces.addStretch()
        cats.capa.addLayout(enlaces)
        self.chk_ocr = QCheckBox("Leer páginas escaneadas (OCR)")
        self.chk_ocr.setToolTip("Reconoce el texto de las páginas que son imágenes (escaneos, fotocopias) para "
                                "anonimizarlas también. Tarda unos segundos por página. Si lo desactivas, esas "
                                "páginas solo se señalan para revisarlas a mano.")
        self.chk_ocr.setChecked(self.ajustes.value("ocr", True, type=bool))
        self.chk_ocr.setEnabled(ocr_disponible())
        if not ocr_disponible():
            self.chk_ocr.setChecked(False)
            self.chk_ocr.setToolTip("No se encuentra el modelo de idioma del OCR.")
        cats.capa.addSpacing(6)
        cats.capa.addWidget(self.chk_ocr)
        c.addWidget(cats, 1)
        return w

    # ---------------------------------------------------------------- página 2
    def _pagina_revisar(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(40, 24, 40, 24)
        c.setSpacing(14)

        tarjeta = Tarjeta()
        cab = QHBoxLayout()
        info = QVBoxLayout()
        info.setSpacing(2)
        self.lbl_archivo = QLabel()
        self.lbl_archivo.setObjectName("tituloTarjeta")
        self.lbl_resumen = QLabel()
        self.lbl_resumen.setObjectName("ayuda")
        self.lbl_resumen.setWordWrap(True)
        info.addWidget(self.lbl_archivo)
        info.addWidget(self.lbl_resumen)
        cab.addLayout(info, 1)
        self.filtro_cat = QComboBox()
        self.filtro_cat.setFixedWidth(165)
        self.filtro_cat.currentIndexChanged.connect(self._filtrar)
        self.filtro_txt = QLineEdit()
        self.filtro_txt.setPlaceholderText("Buscar en la tabla…")
        self.filtro_txt.setClearButtonEnabled(True)
        self.filtro_txt.setFixedWidth(170)
        self.filtro_txt.textChanged.connect(self._filtrar)
        cab.addWidget(self.filtro_cat)
        cab.addWidget(self.filtro_txt)
        tarjeta.capa.addLayout(cab)

        self.lbl_avisos = QLabel()
        self.lbl_avisos.setObjectName("aviso")
        self.lbl_avisos.setWordWrap(True)
        self.lbl_avisos.hide()
        tarjeta.capa.addWidget(self.lbl_avisos)

        ayuda = QLabel("Revisa lo detectado: desmarca lo que no deba ocultarse, edita el texto sustituto con "
                       "doble clic o añade términos que falten. Todas las apariciones de cada dato se sustituyen.")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        tarjeta.capa.addWidget(ayuda)

        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["", "Categoría", "Texto original", "Se sustituye por",
                                              "Veces", "Páginas"])
        self.tabla.verticalHeader().hide()
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.tabla.setShowGrid(False)
        self.tabla.verticalHeader().setDefaultSectionSize(34)
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        self.tabla.setColumnWidth(0, 38)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.tabla.itemChanged.connect(self._item_cambiado)
        tarjeta.capa.addWidget(self.tabla, 1)
        c.addWidget(tarjeta, 1)

        botones = QHBoxLayout()
        volver = QPushButton("←  Cambiar archivo")
        volver.clicked.connect(self._reiniciar)
        anadir = QPushButton("+  Añadir término")
        anadir.clicked.connect(self._anadir_termino)
        self.progreso_gen = QProgressBar()
        self.progreso_gen.setFixedWidth(200)
        self.progreso_gen.hide()
        self.btn_generar = QPushButton("Generar PDF anonimizado  →")
        self.btn_generar.setObjectName("primario")
        self.btn_generar.setCursor(Qt.PointingHandCursor)
        self.btn_generar.clicked.connect(self._generar)
        botones.addWidget(volver)
        botones.addWidget(anadir)
        botones.addStretch()
        botones.addWidget(self.progreso_gen)
        botones.addWidget(self.btn_generar)
        c.addLayout(botones)
        return w

    # ---------------------------------------------------------------- página 3
    def _pagina_resultado(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(40, 20, 40, 20)
        c.setSpacing(12)

        # Estado del PDF generado.
        estado = Tarjeta()
        fila = QHBoxLayout()
        fila.setSpacing(16)
        self.res_icono = QLabel()
        self.res_icono.setAlignment(Qt.AlignTop)
        textos = QVBoxLayout()
        textos.setSpacing(4)
        self.res_titulo = QLabel()
        self.res_titulo.setObjectName("tituloTarjeta")
        self.res_ruta = QLabel()
        self.res_ruta.setObjectName("ayuda")
        self.res_ruta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.res_ruta.setWordWrap(True)
        self.res_estado = QLabel()
        self.res_estado.setWordWrap(True)
        self.res_avisos = QLabel()
        self.res_avisos.setObjectName("aviso")
        self.res_avisos.setWordWrap(True)
        for x in (self.res_titulo, self.res_ruta, self.res_estado, self.res_avisos):
            textos.addWidget(x)
        fila.addWidget(self.res_icono)
        fila.addLayout(textos, 1)
        estado.capa.addLayout(fila)
        c.addWidget(estado)

        # Correspondencias: qué hay detrás de cada etiqueta.
        corr = Tarjeta()
        cab = QHBoxLayout()
        info = QVBoxLayout()
        info.setSpacing(2)
        t = QLabel("Qué hay detrás de cada etiqueta")
        t.setObjectName("tituloTarjeta")
        ayuda = QLabel("Tabla de consulta: quién es [PERSONA 1], qué es [CP 2] o [*3]… Es solo informativa: el PDF "
                       "anonimizado no contiene estos datos y no se pueden recuperar a partir de él.")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        info.addWidget(t)
        info.addWidget(ayuda)
        cab.addLayout(info, 1)
        self.res_filtro = QLineEdit()
        self.res_filtro.setPlaceholderText("Buscar etiqueta o dato…")
        self.res_filtro.setClearButtonEnabled(True)
        self.res_filtro.setFixedWidth(200)
        self.res_filtro.textChanged.connect(self._filtrar_correspondencias)
        cab.addWidget(self.res_filtro, 0, Qt.AlignBottom)
        corr.capa.addLayout(cab)

        self.tabla_corr = QTableWidget(0, 6)
        self.tabla_corr.setHorizontalHeaderLabels(["Etiqueta", "Texto original", "Categoría", "Veces", "Páginas",
                                                   "En el PDF"])
        self.tabla_corr.horizontalHeaderItem(5).setToolTip(
            "Abreviatura escrita en el PDF donde la etiqueta no cabía en el hueco ([*1], [*2]…)")
        self.tabla_corr.verticalHeader().hide()
        self.tabla_corr.setAlternatingRowColors(True)
        self.tabla_corr.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla_corr.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla_corr.setShowGrid(False)
        self.tabla_corr.verticalHeader().setDefaultSectionSize(30)
        h = self.tabla_corr.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for col in (2, 3, 4, 5):
            h.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        corr.capa.addWidget(self.tabla_corr, 1)
        c.addWidget(corr, 1)

        botones = QHBoxLayout()
        b_revisar = QPushButton("←  Volver a revisar")
        b_revisar.setToolTip("Vuelve a la tabla de revisión. No crea ningún PDF: solo se genera uno nuevo "
                             "si cambias algo y pulsas otra vez «Generar PDF anonimizado».")
        b_revisar.clicked.connect(lambda: self._ir(1))
        b_otra = QPushButton("Anonimizar otro documento")
        b_otra.clicked.connect(self._reiniciar)
        b_csv = QPushButton("Guardar tabla (Excel)…")
        b_csv.setToolTip("Guarda esta tabla de consulta en un archivo aparte que se abre con Excel")
        b_csv.clicked.connect(self._guardar_correspondencias)
        b_carpeta = QPushButton("Abrir carpeta")
        b_carpeta.clicked.connect(self._abrir_carpeta)
        b_abrir = QPushButton("Abrir PDF")
        b_abrir.setObjectName("primario")
        b_abrir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._salida))))
        for b in (b_revisar, b_otra):
            b.setCursor(Qt.PointingHandCursor)
            botones.addWidget(b)
        botones.addStretch()
        for b in (b_csv, b_carpeta, b_abrir):
            b.setCursor(Qt.PointingHandCursor)
            botones.addWidget(b)
        c.addLayout(botones)
        return w

    # ================================================================ acciones
    def _ir(self, indice: int) -> None:
        self.paginas.setCurrentIndex(indice)
        self.pasos.activar(indice)

    def _elegir_pdf(self) -> None:
        carpeta = self.ajustes.value("ultima_carpeta", str(Path.home()))
        ruta, _ = QFileDialog.getOpenFileName(self, "Seleccionar escritura", carpeta, "Documentos PDF (*.pdf)")
        if ruta:
            self._analizar(Path(ruta))

    def _categorias(self) -> set[str]:
        return {c for c, b in self.chips.items() if b.isChecked()}

    def _analizar(self, ruta: Path) -> None:
        categorias = self._categorias()
        if not categorias:
            QMessageBox.information(self, "Sin categorías", "Marca al menos una categoría de datos a anonimizar.")
            return
        self.ajustes.setValue("ultima_carpeta", str(ruta.parent))
        self.ajustes.setValue("categorias", sorted(categorias))
        self.ajustes.setValue("categorias_vistas", list(TODAS))
        ocr = self.chk_ocr.isChecked()
        self.ajustes.setValue("ocr", ocr)
        self.zona.ocupado(True, f"Analizando «{ruta.name}»…")
        self._hilo = en_segundo_plano(
            self, lambda prog: analizar(ruta, categorias, prog, ocr=ocr),
            self.zona.progreso.setValue, self._analisis_listo, self._fallo_analisis)

    def _fallo_analisis(self, mensaje: str) -> None:
        self.zona.ocupado(False)
        QMessageBox.warning(self, "No se pudo analizar el PDF", mensaje)

    def _analisis_listo(self, analisis: Analisis) -> None:
        self.zona.ocupado(False)
        self.analisis = analisis
        self.lbl_archivo.setText(analisis.ruta.name)
        if analisis.avisos:
            self.lbl_avisos.setText("⚠  " + "\n⚠  ".join(analisis.avisos))
            self.lbl_avisos.show()
        else:
            self.lbl_avisos.hide()
        self.filtro_cat.blockSignals(True)
        self.filtro_cat.clear()
        self.filtro_cat.addItem("Todas las categorías", None)
        for clave in dict.fromkeys(e.categoria for e in analisis.entidades):
            self.filtro_cat.addItem(CATEGORIAS[clave][0], clave)
        self.filtro_cat.blockSignals(False)
        self.filtro_txt.clear()
        self._rellenar_tabla()
        self._ir(1)

    def _rellenar_tabla(self) -> None:
        a = self.analisis
        self.tabla.blockSignals(True)
        self.tabla.setRowCount(0)
        for fila, ent in enumerate(a.entidades):
            self.tabla.insertRow(fila)
            marca = QTableWidgetItem()
            marca.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            marca.setCheckState(Qt.Checked if ent.activa else Qt.Unchecked)
            marca.setData(Qt.UserRole, fila)
            cat = QTableWidgetItem(ent.nombre_categoria)
            cat.setForeground(QBrush(QColor(COLORES.get(ent.categoria, "#1E2B3A"))))
            f = cat.font()
            f.setBold(True)
            cat.setFont(f)
            original = QTableWidgetItem(ent.valor)
            original.setToolTip(ent.valor)
            sustituto = QTableWidgetItem(ent.etiqueta)
            sustituto.setToolTip("Doble clic para editar")
            paginas = sorted({p for a_, b_ in ent.ocurrencias for p in a.texto.paginas(a_, b_)})
            veces = QTableWidgetItem(str(len(ent.ocurrencias)))
            veces.setTextAlignment(Qt.AlignCenter)
            pags = QTableWidgetItem(rango_paginas(paginas))
            for it in (cat, original, veces, pags):
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            for col, it in enumerate((marca, cat, original, sustituto, veces, pags)):
                self.tabla.setItem(fila, col, it)
        self.tabla.blockSignals(False)
        self._actualizar_resumen()
        self._filtrar()

    def _item_cambiado(self, item: QTableWidgetItem) -> None:
        if not self.analisis:
            return
        ent = self.analisis.entidades[item.row()]
        if item.column() == 0:
            ent.activa = item.checkState() == Qt.Checked
            for col in range(1, 6):
                celda = self.tabla.item(item.row(), col)
                if celda:
                    f = celda.font()
                    f.setStrikeOut(not ent.activa)
                    celda.setFont(f)
            self._actualizar_resumen()
        elif item.column() == 3:
            texto = item.text().strip()
            if texto:
                # Cada dato tiene su propia etiqueta [X n]: si ya la usa otro dato, se numera.
                ent.etiqueta = self.analisis.etiqueta_libre(texto, excepto=ent)
            self.tabla.blockSignals(True)
            item.setText(ent.etiqueta)
            self.tabla.blockSignals(False)

    def _actualizar_resumen(self) -> None:
        a = self.analisis
        activas = sum(e.activa for e in a.entidades)
        apariciones = sum(len(e.ocurrencias) for e in a.entidades if e.activa)
        self.lbl_resumen.setText(f"{a.num_paginas} páginas  ·  {len(a.entidades)} datos detectados  ·  "
                                 f"{activas} se anonimizarán ({apariciones} apariciones)")
        self.btn_generar.setEnabled(activas > 0)

    def _filtrar(self) -> None:
        if not self.analisis:
            return
        cat = self.filtro_cat.currentData()
        txt = self.filtro_txt.text().strip().lower()
        for fila, ent in enumerate(self.analisis.entidades):
            visible = (cat is None or ent.categoria == cat) and \
                      (not txt or txt in ent.valor.lower() or txt in ent.etiqueta.lower())
            self.tabla.setRowHidden(fila, not visible)

    def _anadir_termino(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Añadir término a anonimizar")
        dlg.setMinimumWidth(460)
        form = QFormLayout(dlg)
        form.setContentsMargins(20, 18, 20, 16)
        termino = QLineEdit()
        termino.setPlaceholderText("Texto exacto tal como aparece (p. ej. un apellido)")
        etiqueta = QLineEdit("[OCULTO]")
        form.addRow("Texto a ocultar:", termino)
        form.addRow("Sustituir por:", etiqueta)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setText("Añadir")
        botones.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botones.accepted.connect(dlg.accept)
        botones.rejected.connect(dlg.reject)
        form.addRow(botones)
        if dlg.exec() != QDialog.Accepted or not termino.text().strip():
            return
        ent = self.analisis.anadir_termino(termino.text(), etiqueta.text().strip() or "[OCULTO]")
        if ent is None:
            QMessageBox.information(self, "Sin coincidencias",
                                    f"No se ha encontrado «{termino.text().strip()}» en el documento.")
            return
        if self.filtro_cat.findData("manual") < 0:
            self.filtro_cat.addItem(CATEGORIAS["manual"][0], "manual")
        self._rellenar_tabla()
        self.tabla.scrollToTop()

    def _generar(self) -> None:
        a = self.analisis
        propuesta = ruta_salida_por_defecto(a.ruta)
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar escritura anonimizada", str(propuesta),
                                              "Documentos PDF (*.pdf)")
        if not ruta:
            return
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".pdf":
            ruta = ruta.with_suffix(".pdf")
        self.btn_generar.setEnabled(False)
        self.progreso_gen.setValue(0)
        self.progreso_gen.show()
        self._hilo = en_segundo_plano(
            self, lambda prog: anonimizar(a, ruta, prog),
            self.progreso_gen.setValue, self._generado, self._fallo_generar)

    def _fallo_generar(self, mensaje: str) -> None:
        self.progreso_gen.hide()
        self.btn_generar.setEnabled(True)
        QMessageBox.warning(self, "No se pudo generar el PDF", mensaje)

    def _generado(self, r: Resultado) -> None:
        self.progreso_gen.hide()
        self.btn_generar.setEnabled(True)
        self._salida = r.ruta_salida
        self.res_ruta.setText(str(r.ruta_salida))
        if r.correcto:
            self.res_icono.setPixmap(icono_ok(88))
            self.res_titulo.setText("Documento anonimizado correctamente")
            self.res_estado.setObjectName("ok")
            self.res_estado.setText(f"✓  Verificación superada: se han sustituido {r.sustituciones} apariciones "
                                    "y ningún dato marcado queda en el texto ni en los metadatos del PDF.")
        else:
            self.res_icono.setPixmap(icono_alerta(88))
            self.res_titulo.setText("PDF generado con datos pendientes")
            self.res_estado.setObjectName("error")
            self.res_estado.setText("La verificación ha encontrado datos que siguen en el PDF. No lo compartas "
                                    "sin revisarlo:\n• " + "\n• ".join(r.pendientes[:12]))
        self.res_estado.style().unpolish(self.res_estado)
        self.res_estado.style().polish(self.res_estado)
        self.res_avisos.setText("⚠  " + "\n⚠  ".join(r.avisos))
        self.res_avisos.setVisible(bool(r.avisos))
        for lbl in (self.res_estado, self.res_avisos):  # etiquetas con salto de línea y padding
            ancho = self.paginas.width() - 200
            lbl.setMinimumHeight(lbl.heightForWidth(ancho) + 8)
        self._rellenar_correspondencias()
        self._ir(2)

    def _rellenar_correspondencias(self) -> None:
        self.tabla_corr.setRowCount(0)
        for fila, c in enumerate(correspondencias(self.analisis)):
            self.tabla_corr.insertRow(fila)
            etiqueta = QTableWidgetItem(c.etiqueta)
            f = etiqueta.font()
            f.setBold(True)
            etiqueta.setFont(f)
            original = QTableWidgetItem(c.original)
            original.setToolTip(c.original)
            cat = QTableWidgetItem(c.categoria)
            clave = next((k for k, v in CATEGORIAS.items() if v[0] == c.categoria), "")
            cat.setForeground(QBrush(QColor(COLORES.get(clave, "#1E2B3A"))))
            veces = QTableWidgetItem(str(c.veces))
            veces.setTextAlignment(Qt.AlignCenter)
            for col, it in enumerate((etiqueta, original, cat, veces, QTableWidgetItem(c.paginas),
                                      QTableWidgetItem(c.abreviatura))):
                self.tabla_corr.setItem(fila, col, it)
        self.res_filtro.clear()

    def _filtrar_correspondencias(self) -> None:
        txt = self.res_filtro.text().strip().lower()
        for fila in range(self.tabla_corr.rowCount()):
            celdas = (self.tabla_corr.item(fila, col).text().lower() for col in (0, 1, 2, 5))
            self.tabla_corr.setRowHidden(fila, bool(txt) and not any(txt in c for c in celdas))

    def _guardar_correspondencias(self) -> None:
        propuesta = ruta_correspondencias_por_defecto(self._salida)
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar tabla de consulta", str(propuesta),
                                              "Tabla para Excel (*.csv)")
        if not ruta:
            return
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".csv":
            ruta = ruta.with_suffix(".csv")
        try:
            exportar_csv(self.analisis, ruta)
        except OSError as e:
            QMessageBox.warning(self, "No se pudo guardar", f"No se pudo guardar la tabla:\n{e}")
            return
        QMessageBox.information(
            self, "Tabla guardada",
            f"Guardada en:\n{ruta}\n\nEsta tabla contiene los datos reales que se han ocultado. No la envíes "
            "junto con el PDF anonimizado: quien tuviera los dos sabría de quién se habla.")

    def _abrir_carpeta(self) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self._salida)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._salida.parent)))

    def _reiniciar(self) -> None:
        self.analisis = None
        self.tabla.setRowCount(0)
        self._ir(0)

