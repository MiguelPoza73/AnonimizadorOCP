"""Ventana principal. Inicio: anonimizar PDF o restaurar un informe; cada modo tiene sus pasos
1 Cargar › 2 Revisar › 3 Guardar."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import __version__
from ..core.analizador import TODAS
from ..core.correspondencias import exportar_csv, ruta_correspondencias_por_defecto
from ..core.entidades import CATEGORIAS
from ..core.expediente import (Expediente, Sugerencia, analizar_expediente, anonimizar_expediente,
                               correspondencias_expediente, exportar_csv_expediente, rutas_salida)
from ..core.ocr import ocr_disponible
from ..core.redactor import Resultado, anonimizar, ruta_salida_por_defecto
from .iconos import icono_alerta, icono_app, icono_ok, qicon_app
from .restaurar import RestaurarMixin
from .unificar import PanelUnificar, elegir_principal
from .widgets import Pasos, Tarjeta, ZonaSoltar, en_segundo_plano

# Color de texto por categoría en la tabla.
COLORES = {
    "personas": "#1F4F86", "notario": "#6A3D9A", "fechas": "#8A5A00", "documentos": "#A23B3B",
    "bancarios": "#1F6B3A", "catastro": "#0F6E74", "registro": "#4B5D73", "domicilios": "#9C4A1A",
    "sociedades": "#5A4A8A", "contacto": "#2F6DB5", "matriculas": "#6B5B2E", "manual": "#1E2B3A",
}


_VARIOS = "__varios__"  # filtro: datos que aparecen en más de un documento


class VentanaPrincipal(RestaurarMixin, QMainWindow):
    # Páginas: anonimizar (0-2), inicio (3) y restaurar informe (4-6).
    P_CARGAR, P_REVISAR, P_RESULTADO, P_INICIO, P_R_CARGAR, P_R_REVISAR, P_R_RESULTADO = range(7)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Anonimizador de Escrituras")
        self.setWindowIcon(qicon_app())
        self.setMinimumSize(880, 580)
        # Portátiles con escalado al 125-150 %: la ventana debe caber en pantalla.
        pantalla = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1140, int(pantalla.width() * 0.92)), min(780, int(pantalla.height() * 0.9)))
        self.ajustes = QSettings("AnonimizadorEscrituras", "Anonimizador")
        self.exp: Expediente | None = None
        self.rest = None  # informe a restaurar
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
        self.paginas.addWidget(self._pagina_inicio())
        self.paginas.addWidget(self._pagina_r_cargar())
        self.paginas.addWidget(self._pagina_r_revisar())
        self.paginas.addWidget(self._pagina_r_resultado())
        capa.addWidget(self.paginas, 1)
        capa.addWidget(self._pie())
        self.setCentralWidget(raiz)
        self._ir(self.P_INICIO)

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
        s = QLabel("Protección de datos personales en documentos notariales e informes")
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
        vertical = QVBoxLayout(w)
        vertical.setContentsMargins(32, 22, 32, 18)
        vertical.setSpacing(14)
        c = QHBoxLayout()
        c.setSpacing(18)
        vertical.addLayout(c, 1)
        abajo = QHBoxLayout()
        inicio = QPushButton("←  Inicio")
        inicio.setCursor(Qt.PointingHandCursor)
        inicio.clicked.connect(lambda: self._ir(self.P_INICIO))
        abajo.addWidget(inicio)
        abajo.addStretch()
        vertical.addLayout(abajo)

        tarjeta = Tarjeta("Documentos a anonimizar",
                          "Escrituras, hojas de cotejo e informes en PDF, uno o varios de la misma operación. Las páginas "
                          "escaneadas se leen por OCR (reconocimiento de texto en la imagen), en el propio equipo.")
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
        self.filtro_cat.setFixedWidth(190)
        self.filtro_cat.currentIndexChanged.connect(self._filtrar)
        self.filtro_txt = QLineEdit()
        self.filtro_txt.setPlaceholderText("Buscar en la tabla…")
        self.filtro_txt.setClearButtonEnabled(True)
        self.filtro_txt.setFixedWidth(170)
        self.filtro_txt.textChanged.connect(self._filtrar)
        cab.addWidget(self.filtro_cat)
        cab.addWidget(self.filtro_txt)
        tarjeta.capa.addLayout(cab)

        # Unificar datos a mano; los avisos del análisis, plegados en un botón de este panel.
        self.panel_unir = PanelUnificar()
        self.panel_unir.unificar_pulsado.connect(self._unificar)
        self.panel_unir.separar_pulsado.connect(self._separar)
        tarjeta.capa.addWidget(self.panel_unir)

        # Coincidencias dudosas entre documentos: decide la persona.
        self.panel_sug = QFrame()
        self.panel_sug.setObjectName("aviso")
        capa_sug = QVBoxLayout(self.panel_sug)
        capa_sug.setContentsMargins(10, 8, 10, 8)
        capa_sug.setSpacing(4)
        self.lbl_sug = QLabel()
        self.lbl_sug.setWordWrap(True)
        capa_sug.addWidget(self.lbl_sug)
        self.lista_sug = QVBoxLayout()
        self.lista_sug.setSpacing(4)
        contenedor = QWidget()
        contenedor.setLayout(self.lista_sug)
        desplazable = QScrollArea()
        desplazable.setWidget(contenedor)
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QFrame.NoFrame)
        desplazable.setMaximumHeight(120)
        capa_sug.addWidget(desplazable)
        self.panel_sug.hide()
        tarjeta.capa.addWidget(self.panel_sug)

        ayuda = QLabel("Revisa lo detectado: desmarca lo que no deba ocultarse, edita el texto sustituto con "
                       "doble clic o añade términos que falten. Todas las apariciones de cada dato se sustituyen.")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        tarjeta.capa.addWidget(ayuda)

        self.tabla = QTableWidget(0, 7)
        self.tabla.setHorizontalHeaderLabels(["", "Categoría", "Texto original", "Se sustituye por",
                                              "Veces", "Documentos", "Páginas"])
        self.tabla.verticalHeader().hide()
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tabla.itemSelectionChanged.connect(self._seleccion_cambiada)
        self.tabla.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabla.customContextMenuRequested.connect(self._menu_tabla)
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
        h.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.tabla.itemChanged.connect(self._item_cambiado)
        tarjeta.capa.addWidget(self.tabla, 1)
        c.addWidget(tarjeta, 1)

        botones = QHBoxLayout()
        volver = QPushButton("←  Cambiar documentos")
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

        self.tabla_corr = QTableWidget(0, 7)
        self.tabla_corr.setHorizontalHeaderLabels(["Etiqueta", "Texto original", "Categoría", "Veces", "Documentos",
                                                   "Páginas", "En el PDF"])
        self.tabla_corr.horizontalHeaderItem(6).setToolTip(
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
        for col in (2, 3, 4, 5, 6):
            h.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        corr.capa.addWidget(self.tabla_corr, 1)
        c.addWidget(corr, 1)

        botones = QHBoxLayout()
        b_revisar = QPushButton("←  Volver a revisar")
        b_revisar.setToolTip("Vuelve a la tabla de revisión. No crea ningún PDF: solo se genera uno nuevo "
                             "si cambias algo y pulsas otra vez «Generar PDF anonimizado».")
        b_revisar.clicked.connect(lambda: self._ir(1))
        b_otra = QPushButton("Anonimizar otros documentos")
        b_otra.clicked.connect(self._reiniciar)
        b_csv = QPushButton("Guardar tabla (Excel)…")
        b_csv.setToolTip("Guarda esta tabla de consulta en un archivo aparte que se abre con Excel")
        b_csv.clicked.connect(self._guardar_correspondencias)
        b_carpeta = QPushButton("Abrir carpeta")
        b_carpeta.clicked.connect(self._abrir_carpeta)
        self.b_abrir = b_abrir = QPushButton("Abrir PDF")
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
        self.pasos.setVisible(indice != self.P_INICIO)
        paso = {self.P_R_CARGAR: 0, self.P_R_REVISAR: 1, self.P_R_RESULTADO: 2}.get(indice, indice)
        if indice != self.P_INICIO:
            self.pasos.activar(paso)

    def _elegir_pdf(self) -> None:
        carpeta = self.ajustes.value("ultima_carpeta", str(Path.home()))
        rutas, _ = QFileDialog.getOpenFileNames(self, "Seleccionar uno o varios PDF", carpeta,
                                                "Documentos PDF (*.pdf)")
        if rutas:
            self._analizar([Path(r) for r in rutas])

    def _categorias(self) -> set[str]:
        return {c for c, b in self.chips.items() if b.isChecked()}

    def _analizar(self, rutas: list[Path]) -> None:
        categorias = self._categorias()
        if not categorias:
            QMessageBox.information(self, "Sin categorías", "Marca al menos una categoría de datos a anonimizar.")
            return
        rutas = list(dict.fromkeys(rutas))  # sin repetidos
        self.ajustes.setValue("ultima_carpeta", str(rutas[0].parent))
        self.ajustes.setValue("categorias", sorted(categorias))
        self.ajustes.setValue("categorias_vistas", list(TODAS))
        ocr = self.chk_ocr.isChecked()
        self.ajustes.setValue("ocr", ocr)
        mensaje = f"Analizando «{rutas[0].name}»…" if len(rutas) == 1 else f"Analizando {len(rutas)} documentos…"
        self.zona.ocupado(True, mensaje)
        self._hilo = en_segundo_plano(
            self, lambda prog: analizar_expediente(rutas, categorias, prog, ocr=ocr),
            self.zona.progreso.setValue, self._analisis_listo, self._fallo_analisis)

    def _fallo_analisis(self, mensaje: str) -> None:
        self.zona.ocupado(False)
        QMessageBox.warning(self, "No se pudo analizar el PDF", mensaje)

    @property
    def _varios(self) -> bool:
        return self.exp is not None and len(self.exp.documentos) > 1

    def _analisis_listo(self, exp: Expediente) -> None:
        self.zona.ocupado(False)
        self.exp = exp
        if self._varios:
            self.lbl_archivo.setText(f"Expediente de {len(exp.documentos)} documentos\n" + exp.leyenda)
        else:
            self.lbl_archivo.setText(exp.nombres[0])
        self.lbl_archivo.setWordWrap(True)
        self.panel_unir.poner_avisos(exp.avisos)
        self.panel_unir.poner_unidos(exp.unidos_a_mano)
        self._rellenar_filtro()
        self.filtro_txt.clear()
        self._rellenar_sugerencias()
        self._rellenar_tabla()
        self.tabla.setColumnHidden(5, not self._varios)
        self._ancho_documentos(self.tabla, 6)
        self._ir(1)

    def _ancho_documentos(self, tabla: QTableWidget, col: int) -> None:
        """La columna de páginas se ajusta a su contenido con un máximo (el texto
        completo, en la descripción emergente) y se puede ensanchar a mano."""
        h = tabla.horizontalHeader()
        h.setSectionResizeMode(col, QHeaderView.Interactive)
        tabla.setTextElideMode(Qt.ElideRight)
        tabla.resizeColumnToContents(col)
        tabla.setColumnWidth(col, min(max(tabla.columnWidth(col), 110), 260))

    def _rellenar_filtro(self) -> None:
        self.filtro_cat.blockSignals(True)
        actual = self.filtro_cat.currentData()
        self.filtro_cat.clear()
        self.filtro_cat.addItem("Todas las categorías", None)
        if self._varios:
            self.filtro_cat.addItem("En varios documentos", _VARIOS)
        for clave in dict.fromkeys(g.categoria for g in self.exp.grupos):
            self.filtro_cat.addItem(CATEGORIAS[clave][0], clave)
        if actual is not None and self.filtro_cat.findData(actual) >= 0:
            self.filtro_cat.setCurrentIndex(self.filtro_cat.findData(actual))
        self.filtro_cat.blockSignals(False)

    # -------------------------------------------------- coincidencias dudosas
    def _rellenar_sugerencias(self) -> None:
        while self.lista_sug.count():
            item = self.lista_sug.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        sugerencias = self.exp.sugerencias
        self.panel_sug.setVisible(bool(sugerencias))
        if not sugerencias:
            return
        self.lbl_sug.setText(f"<b>Posibles coincidencias entre documentos ({len(sugerencias)})</b> — ¿son el mismo "
                             "dato? Si lo son, tendrán una sola etiqueta en todos los documentos.")
        for sug in sugerencias:
            fila = QWidget()
            capa = QHBoxLayout(fila)
            capa.setContentsMargins(0, 0, 0, 0)
            texto = QLabel(f"{sug.a.etiqueta} «{sug.a.valor}» ({self._docs(sug.a)})  y  "
                           f"{sug.b.etiqueta} «{sug.b.valor}» ({self._docs(sug.b)}) — {sug.motivo}")
            texto.setWordWrap(True)
            si = QPushButton("Es el mismo")
            no = QPushButton("Son distintos")
            for boton in (si, no):
                boton.setCursor(Qt.PointingHandCursor)
            si.clicked.connect(lambda _=False, s_=sug: self._resolver_sugerencia(s_, True))
            no.clicked.connect(lambda _=False, s_=sug: self._resolver_sugerencia(s_, False))
            capa.addWidget(texto, 1)
            capa.addWidget(si)
            capa.addWidget(no)
            self.lista_sug.addWidget(fila)

    def _docs(self, grupo) -> str:
        return ", ".join(self.exp.codigos[d] for d in grupo.documentos())

    def _resolver_sugerencia(self, sug: Sugerencia, mismo: bool) -> None:
        if mismo:
            self.exp.unir(sug.a, sug.b)
        else:
            self.exp.descartar(sug)
        self._rellenar_sugerencias()
        self._rellenar_filtro()
        self._rellenar_tabla()
        self.panel_unir.poner_unidos(self.exp.unidos_a_mano)

    # ------------------------------------------------------ unificación manual
    def _grupos_seleccionados(self) -> list:
        """Grupos de las filas seleccionadas y visibles (el filtro de la tabla no las oculta), en orden."""
        filas = sorted({i.row() for i in self.tabla.selectedIndexes()})
        return [self.exp.grupos[f] for f in filas if not self.tabla.isRowHidden(f)]

    def _seleccion_cambiada(self) -> None:
        if self.exp:
            self.panel_unir.poner_seleccion(len(self._grupos_seleccionados()))

    def _menu_tabla(self, pos) -> None:
        menu = QMenu(self)
        accion = menu.addAction("Unificar seleccionados")
        accion.setEnabled(len(self._grupos_seleccionados()) >= 2)
        accion.triggered.connect(self._unificar)
        menu.exec(self.tabla.viewport().mapToGlobal(pos))

    def _refrescar_tras_unir(self) -> None:
        self._rellenar_sugerencias()
        self._rellenar_filtro()
        self._rellenar_tabla()
        self.panel_unir.poner_unidos(self.exp.unidos_a_mano)
        self._seleccion_cambiada()

    def _unificar(self) -> None:
        grupos = self._grupos_seleccionados()
        if len(grupos) < 2:
            return
        principal = elegir_principal(self, grupos)
        if principal is None:
            return
        unido = self.exp.unificar(grupos, principal)
        self._refrescar_tras_unir()
        fila = next(i for i, g in enumerate(self.exp.grupos) if g is unido)
        if self.tabla.isRowHidden(fila):  # el principal no pasa el filtro: se quita para ver el resultado
            self.filtro_cat.setCurrentIndex(0)
            self.filtro_txt.clear()
        self.tabla.selectRow(fila)
        self.tabla.scrollToItem(self.tabla.item(fila, 2))

    def _separar(self, grupo) -> None:
        self.exp.separar(grupo)
        self._refrescar_tras_unir()

    # ------------------------------------------------------------- tabla
    def _rellenar_tabla(self) -> None:
        exp = self.exp
        self.tabla.blockSignals(True)
        self.tabla.setRowCount(0)
        for fila, g in enumerate(exp.grupos):
            self.tabla.insertRow(fila)
            marca = QTableWidgetItem()
            marca.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            marca.setCheckState(Qt.Checked if g.activa else Qt.Unchecked)
            cat = QTableWidgetItem(g.nombre_categoria)
            cat.setForeground(QBrush(QColor(COLORES.get(g.categoria, "#1E2B3A"))))
            f = cat.font()
            f.setBold(True)
            cat.setFont(f)
            original = QTableWidgetItem(g.valor)
            original.setToolTip(g.valor + (f"\n\nMismo dato en varios documentos: {g.motivo}" if g.motivo else ""))
            sustituto = QTableWidgetItem(g.etiqueta)
            sustituto.setToolTip("Doble clic para editar")
            veces = QTableWidgetItem(str(g.veces))
            veces.setTextAlignment(Qt.AlignCenter)
            docs = QTableWidgetItem(exp.en_documentos(g))
            if len(g.documentos()) > 1:
                f = docs.font()
                f.setBold(True)
                docs.setFont(f)
            pags = QTableWidgetItem(exp.paginas(g))
            pags.setToolTip(exp.paginas(g))
            for it in (cat, original, veces, docs, pags):
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            for col, it in enumerate((marca, cat, original, sustituto, veces, docs, pags)):
                self.tabla.setItem(fila, col, it)
            if not g.activa:
                self._tachar(fila, True)
        self.tabla.blockSignals(False)
        self._actualizar_resumen()
        self._filtrar()

    def _tachar(self, fila: int, tachar: bool) -> None:
        for col in range(1, 7):
            celda = self.tabla.item(fila, col)
            if celda:
                f = celda.font()
                f.setStrikeOut(tachar)
                celda.setFont(f)

    def _item_cambiado(self, item: QTableWidgetItem) -> None:
        if not self.exp:
            return
        g = self.exp.grupos[item.row()]
        if item.column() == 0:
            g.activa = item.checkState() == Qt.Checked
            self.tabla.blockSignals(True)
            self._tachar(item.row(), not g.activa)
            self.tabla.blockSignals(False)
            self._actualizar_resumen()
        elif item.column() == 3:
            texto = item.text().strip()
            if texto and texto != g.etiqueta:
                # Cada dato tiene su propia etiqueta [X n]: si ya la usa otro dato, se numera.
                self.exp.cambiar_etiqueta(g, texto)
            self.tabla.blockSignals(True)
            item.setText(g.etiqueta)
            self.tabla.blockSignals(False)

    def _actualizar_resumen(self) -> None:
        exp = self.exp
        activas = [g for g in exp.grupos if g.activa]
        apariciones = sum(g.veces for g in activas)
        varios = f"{len(exp.documentos)} documentos  ·  " if self._varios else ""
        comunes = sum(1 for g in exp.grupos if len(g.documentos()) > 1)
        en_comun = f"  ·  {comunes} en varios documentos" if self._varios else ""
        self.lbl_resumen.setText(f"{varios}{exp.num_paginas} páginas  ·  {len(exp.grupos)} datos detectados"
                                 f"{en_comun}  ·  {len(activas)} se anonimizarán ({apariciones} apariciones)")
        self.btn_generar.setEnabled(bool(activas))
        self.btn_generar.setText("Generar PDF anonimizados  →" if self._varios else "Generar PDF anonimizado  →")

    def _filtrar(self) -> None:
        if not self.exp:
            return
        cat = self.filtro_cat.currentData()
        txt = self.filtro_txt.text().strip().lower()
        for fila, g in enumerate(self.exp.grupos):
            visible = (cat is None or g.categoria == cat or (cat == _VARIOS and len(g.documentos()) > 1)) and \
                      (not txt or txt in g.valor.lower() or txt in g.etiqueta.lower())
            self.tabla.setRowHidden(fila, not visible)
        self._seleccion_cambiada()  # las filas que el filtro oculta ya no cuentan para unificar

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
        grupo = self.exp.anadir_termino(termino.text(), etiqueta.text().strip() or "[OCULTO]")
        if grupo is None:
            donde = "en ningún documento" if self._varios else "en el documento"
            QMessageBox.information(self, "Sin coincidencias", f"No se ha encontrado «{termino.text().strip()}» {donde}.")
            return
        self._rellenar_filtro()
        self._rellenar_tabla()
        self.tabla.scrollToTop()

    # ------------------------------------------------------------ generar
    def _generar(self) -> None:
        exp = self.exp
        if not self._varios:
            a = exp.documentos[0]
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar documento anonimizado",
                                                  str(ruta_salida_por_defecto(a.ruta)), "Documentos PDF (*.pdf)")
            if not ruta:
                return
            ruta = Path(ruta)
            if ruta.suffix.lower() != ".pdf":
                ruta = ruta.with_suffix(".pdf")
            tarea = lambda prog: [anonimizar(a, ruta, prog)]  # noqa: E731
        else:
            carpeta = QFileDialog.getExistingDirectory(
                self, "Carpeta donde guardar los PDF anonimizados", str(exp.documentos[0].ruta.parent))
            if not carpeta:
                return
            salidas = rutas_salida(exp, carpeta)
            if any(s.resolve() == a.ruta.resolve() for s, a in zip(salidas, exp.documentos)):
                QMessageBox.warning(self, "Carpeta no válida", "Los PDF anonimizados no pueden sustituir a los originales.")
                return
            existentes = [s.name for s in salidas if s.exists()]
            if existentes and QMessageBox.question(
                    self, "Sustituir archivos",
                    "Ya existen en esa carpeta:\n• " + "\n• ".join(existentes) + "\n\n¿Quieres sustituirlos?"
            ) != QMessageBox.Yes:
                return
            tarea = lambda prog: anonimizar_expediente(exp, carpeta, prog)  # noqa: E731
        self.btn_generar.setEnabled(False)
        self.progreso_gen.setValue(0)
        self.progreso_gen.show()
        self._hilo = en_segundo_plano(self, tarea, self.progreso_gen.setValue, self._generado, self._fallo_generar)

    def _fallo_generar(self, mensaje: str) -> None:
        self.progreso_gen.hide()
        self.btn_generar.setEnabled(True)
        QMessageBox.warning(self, "No se pudo generar el PDF", mensaje)

    def _generado(self, resultados: list[Resultado]) -> None:
        self.progreso_gen.hide()
        self.btn_generar.setEnabled(True)
        self._salidas = [r.ruta_salida for r in resultados]
        self._salida = self._salidas[0]
        varios = len(resultados) > 1
        if varios:
            self.res_ruta.setText(f"{self._salida.parent}\n" + "\n".join(
                f"• {c}: {s.name}" for c, s in zip(self.exp.codigos, self._salidas)))
        else:
            self.res_ruta.setText(str(self._salida))
        correcto = all(r.correcto for r in resultados)
        sustituciones = sum(r.sustituciones for r in resultados)
        if correcto:
            self.res_icono.setPixmap(icono_ok(88))
            self.res_titulo.setText(f"{len(resultados)} documentos anonimizados correctamente" if varios
                                    else "Documento anonimizado correctamente")
            self.res_estado.setObjectName("ok")
            self.res_estado.setText(f"✓  Verificación superada: se han sustituido {sustituciones} apariciones "
                                    "y ningún dato marcado queda en el texto ni en los metadatos "
                                    f"{'de los PDF' if varios else 'del PDF'}.")
        else:
            self.res_icono.setPixmap(icono_alerta(88))
            self.res_titulo.setText("PDF generado con datos pendientes")
            self.res_estado.setObjectName("error")
            pendientes = [(f"{c} ({r.ruta_salida.name}): " if varios else "") + p
                          for c, r in zip(self.exp.codigos, resultados) for p in r.pendientes]
            self.res_estado.setText("La verificación ha encontrado datos que siguen en el PDF. No lo compartas "
                                    "sin revisarlo:\n• " + "\n• ".join(pendientes[:12]))
        self.res_estado.style().unpolish(self.res_estado)
        self.res_estado.style().polish(self.res_estado)
        avisos = [(f"{c} ({r.ruta_salida.name}): " if varios else "") + a
                  for c, r in zip(self.exp.codigos, resultados) for a in r.avisos]
        self.res_avisos.setText("⚠  " + "\n⚠  ".join(avisos))
        self.res_avisos.setVisible(bool(avisos))
        for lbl in (self.res_estado, self.res_avisos):  # etiquetas con salto de línea y padding
            ancho = self.paginas.width() - 200
            lbl.setMinimumHeight(lbl.heightForWidth(ancho) + 8)
        self.b_abrir.setVisible(not varios)  # con varios, «Abrir carpeta»
        self._rellenar_correspondencias()
        self.tabla_corr.setColumnHidden(4, not varios)
        self._ancho_documentos(self.tabla_corr, 5)
        self._ir(2)

    def _rellenar_correspondencias(self) -> None:
        self.tabla_corr.setRowCount(0)
        for fila, c in enumerate(correspondencias_expediente(self.exp)):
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
            docs = QTableWidgetItem(c.documentos)
            if "·" in c.documentos:
                f = docs.font()
                f.setBold(True)
                docs.setFont(f)
            pags = QTableWidgetItem(c.paginas)
            pags.setToolTip(c.paginas)
            for col, it in enumerate((etiqueta, original, cat, veces, docs, pags, QTableWidgetItem(c.abreviatura))):
                self.tabla_corr.setItem(fila, col, it)
        self.res_filtro.clear()

    def _filtrar_correspondencias(self) -> None:
        txt = self.res_filtro.text().strip().lower()
        for fila in range(self.tabla_corr.rowCount()):
            celdas = (self.tabla_corr.item(fila, col).text().lower() for col in (0, 1, 2, 6))
            self.tabla_corr.setRowHidden(fila, bool(txt) and not any(txt in c for c in celdas))

    def _guardar_correspondencias(self) -> None:
        if self._varios:
            propuesta = self._salida.parent / "expediente_correspondencias.csv"
        else:
            propuesta = ruta_correspondencias_por_defecto(self._salida)
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar tabla de consulta", str(propuesta),
                                              "Tabla para Excel (*.csv)")
        if not ruta:
            return
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".csv":
            ruta = ruta.with_suffix(".csv")
        try:
            if self._varios:
                exportar_csv_expediente(self.exp, ruta)
            else:
                exportar_csv(self.exp.documentos[0], ruta)
        except OSError as e:
            QMessageBox.warning(self, "No se pudo guardar", f"No se pudo guardar la tabla:\n{e}")
            return
        QMessageBox.information(
            self, "Tabla guardada",
            f"Guardada en:\n{ruta}\n\nEsta tabla contiene los datos reales que se han ocultado. No la envíes "
            "junto con los PDF anonimizados: quien tuviera ambos sabría de quién se habla.")

    def _abrir_carpeta(self) -> None:
        self._mostrar_en_carpeta(self._salida)

    def _mostrar_en_carpeta(self, ruta: Path) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(ruta)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta.parent)))

    def _reiniciar(self) -> None:
        self.exp = None
        self.tabla.setRowCount(0)
        self._ir(0)
