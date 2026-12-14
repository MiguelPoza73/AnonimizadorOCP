"""Pantalla de inicio y modo «Restaurar informe»: 1 Cargar › 2 Revisar › 3 Guardar.

Se mezcla en la ventana principal (usa su cabecera, sus pasos, sus ajustes y su pila de páginas).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFileDialog, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ..core.restaurador import (Restauracion, ResultadoRestauracion, analizar_informe, describir_informe,
                                describir_tabla, restaurar, ruta_restaurada_por_defecto)
from .iconos import VERDE, WORD, AZUL, icono_alerta, icono_ok, icono_pdf, icono_tipo
from .widgets import Tarjeta, TarjetaOpcion, ZonaArchivo, en_segundo_plano

AMARILLO = "#FFF1BF"
COLOR_SIN_DATO = "#9A6700"


def _boton(texto: str, primario: bool = False) -> QPushButton:
    b = QPushButton(texto)
    if primario:
        b.setObjectName("primario")
    b.setCursor(Qt.PointingHandCursor)
    return b


class RestaurarMixin:
    """Páginas y acciones del modo Restaurar informe y de la pantalla de inicio."""

    # ============================================================ inicio
    def _pagina_inicio(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(40, 22, 40, 26)
        c.setSpacing(14)
        hola = QLabel("¿Qué quieres hacer?")
        hola.setObjectName("bienvenida")
        c.addWidget(hola)
        fila = QHBoxLayout()
        fila.setSpacing(24)
        anonimizar = TarjetaOpcion(
            "Anonimizar documentos",
            "Quita los datos personales de escrituras, hojas de cotejo e informes antes de compartirlos.",
            ["Uno o varios PDF de la misma operación (también informes)",
             "Cada dato se sustituye por su etiqueta: [PERSONA 1], [DNI 1]…",
             "Guarda la tabla de consulta (.csv) para restaurar después"],
            [("Documento", icono_pdf(78)), ("→", None), ("Anonimizado", icono_tipo("PDF", AZUL, 78, "etiquetas")),
             ("+", None), ("Tabla de consulta", icono_tipo("CSV", VERDE, 78, "tabla"))],
            "Anonimizar PDF  →")
        restaurar_ = TarjetaOpcion(
            "Restaurar informe",
            "Devuelve los datos reales a un informe en Word escrito con las etiquetas del documento anonimizado.",
            ["Informe en Word (.docx) + la tabla de consulta (.csv)",
             "[PERSONA 1] vuelve a ser el nombre real de la persona",
             "Crea una copia: el informe original no se modifica"],
            [("Informe .docx", icono_tipo("DOCX", WORD, 78, "etiquetas")), ("+", None),
             ("Tabla de consulta", icono_tipo("CSV", VERDE, 78, "tabla")), ("→", None),
             ("Restaurado", icono_tipo("DOCX", WORD, 78, "datos"))],
            "Restaurar informe  →")
        anonimizar.pulsada.connect(lambda: self._ir(self.P_CARGAR))
        restaurar_.pulsada.connect(lambda: self._ir(self.P_R_CARGAR))
        fila.addWidget(anonimizar)
        fila.addWidget(restaurar_)
        c.addLayout(fila, 1)
        return w

    # ============================================================ 1 cargar
    def _pagina_r_cargar(self) -> QWidget:
        w = QWidget()
        c = QHBoxLayout(w)
        c.setContentsMargins(32, 22, 32, 22)
        c.setSpacing(18)

        izq = Tarjeta("Archivos para restaurar",
                      "Añade el informe a restaurar y la tabla de consulta que guardaste al anonimizar los "
                      "documentos en los que se basa.")
        izq.capa.addSpacing(4)
        self.z_informe = ZonaArchivo(1, "Informe en .docx",
                                     "Arrastra aquí el informe en Word con las etiquetas ([PERSONA 1], [NOTARIO 1]…).",
                                     (".docx", ".doc"), icono_tipo("DOCX", WORD, 56, "etiquetas"),
                                     "Seleccionar informe…")
        self.z_tabla = ZonaArchivo(2, "Tabla de consulta (.csv)",
                                   "Arrastra aquí la tabla guardada al anonimizar (expediente_correspondencias.csv "
                                   "o la de un solo documento).",
                                   (".csv",), icono_tipo("CSV", VERDE, 56, "tabla"), "Seleccionar tabla…")
        self.z_informe.archivo.connect(self._cargar_informe)
        self.z_tabla.archivo.connect(self._cargar_tabla)
        self.z_informe.boton.clicked.connect(
            lambda: self._elegir_archivo("Seleccionar el informe", "Documentos de Word (*.docx *.doc)",
                                         self._cargar_informe))
        self.z_tabla.boton.clicked.connect(
            lambda: self._elegir_archivo("Seleccionar la tabla de consulta", "Tabla de consulta (*.csv)",
                                         self._cargar_tabla))
        izq.capa.addWidget(self.z_informe)
        izq.capa.addWidget(self.z_tabla)
        izq.capa.addStretch()
        c.addWidget(izq, 3)

        der = Tarjeta("Opciones", "Cómo quedará el informe restaurado.")
        self.chk_resaltar = QCheckBox("Resaltar los datos restaurados")
        self.chk_resaltar.setChecked(self.ajustes.value("resaltar", True, type=bool))
        der.capa.addWidget(self.chk_resaltar)
        explica = QLabel("Cada dato real aparece con un fondo verde suave para comprobar de un vistazo qué ha "
                         "puesto el programa. Las etiquetas que no estén en la tabla se dejan como están, en "
                         "amarillo. Los nombres se escriben con mayúscula inicial.")
        explica.setObjectName("ayuda")
        explica.setWordWrap(True)
        der.capa.addWidget(explica)
        der.capa.addSpacing(8)
        ejemplo = QLabel("<span style='color:#5B6F86'>Antes:</span>&nbsp; Comparece <b>[PERSONA 1]</b>, con "
                         "<b>[DNI PERSONA 1]</b>…<br><span style='color:#5B6F86'>Después:</span> Comparece "
                         "<span style='background:#D3EFDD'>Juan Ejemplo Pruebas</span>, con "
                         "<span style='background:#D3EFDD'>12345678Z</span>…")
        ejemplo.setObjectName("ejemplo")
        ejemplo.setWordWrap(True)
        der.capa.addWidget(ejemplo)
        der.capa.addStretch()
        botones = QHBoxLayout()
        inicio = _boton("←  Inicio")
        inicio.clicked.connect(lambda: self._ir(self.P_INICIO))
        self.b_r_revisar = _boton("Revisar  →", primario=True)
        self.b_r_revisar.clicked.connect(self._analizar_informe)
        botones.addWidget(inicio)
        botones.addStretch()
        botones.addWidget(self.b_r_revisar)
        der.capa.addLayout(botones)
        c.addWidget(der, 2)
        self._actualizar_b_revisar()
        return w

    def _elegir_archivo(self, titulo: str, filtro: str, al_elegir) -> None:
        carpeta = self.ajustes.value("ultima_carpeta_informe", self.ajustes.value("ultima_carpeta", str(Path.home())))
        ruta, _ = QFileDialog.getOpenFileName(self, titulo, carpeta, filtro)
        if ruta:
            al_elegir(Path(ruta))

    def _cargar_informe(self, ruta: Path) -> None:
        try:
            detalle = describir_informe(ruta)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "No se puede usar este informe", str(e))
            return
        self.ajustes.setValue("ultima_carpeta_informe", str(ruta.parent))
        self.z_informe.cargar(ruta, detalle)
        self._actualizar_b_revisar()

    def _cargar_tabla(self, ruta: Path) -> None:
        try:
            detalle = describir_tabla(ruta)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "No se puede usar esta tabla", str(e))
            return
        self.ajustes.setValue("ultima_carpeta_informe", str(ruta.parent))
        self.z_tabla.cargar(ruta, detalle)
        self._actualizar_b_revisar()

    def _actualizar_b_revisar(self) -> None:
        listo = bool(self.z_informe.ruta and self.z_tabla.ruta)
        self.b_r_revisar.setEnabled(listo)
        self.b_r_revisar.setToolTip("" if listo else "Carga el informe y la tabla de consulta")

    def _analizar_informe(self) -> None:
        self.ajustes.setValue("resaltar", self.chk_resaltar.isChecked())
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            rest = analizar_informe(self.z_informe.ruta, self.z_tabla.ruta)
        except (ValueError, OSError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "No se pudo leer el informe", str(e))
            return
        QApplication.restoreOverrideCursor()
        if not rest.filas:
            QMessageBox.information(
                self, "Sin etiquetas",
                "No se ha encontrado en el informe ninguna etiqueta de la tabla de consulta.\n\n"
                "Comprueba que la tabla es la de los documentos en los que se basa el informe.")
            return
        self.rest = rest
        self._rellenar_r_revisar()
        self._ir(self.P_R_REVISAR)

    # ============================================================ 2 revisar
    def _pagina_r_revisar(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(40, 24, 40, 24)
        c.setSpacing(14)
        t = Tarjeta()
        self.lbl_r_archivo = QLabel()
        self.lbl_r_archivo.setObjectName("tituloTarjeta")
        self.lbl_r_archivo.setWordWrap(True)
        self.lbl_r_resumen = QLabel()
        self.lbl_r_resumen.setObjectName("ayuda")
        self.lbl_r_avisos = QLabel()
        self.lbl_r_avisos.setObjectName("aviso")
        self.lbl_r_avisos.setWordWrap(True)
        ayuda = QLabel("Revisa qué dato real sustituirá a cada etiqueta: desmarca las que no quieras restaurar o "
                       "cambia el texto con doble clic (por ejemplo, para escribir «D. Juan Pruebas»).")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        for x in (self.lbl_r_archivo, self.lbl_r_resumen, self.lbl_r_avisos, ayuda):
            t.capa.addWidget(x)

        self.tabla_r = QTableWidget(0, 5)
        self.tabla_r.setHorizontalHeaderLabels(["", "Etiqueta en el informe", "Se sustituye por", "Veces",
                                                "Categoría"])
        self.tabla_r.verticalHeader().hide()
        self.tabla_r.setAlternatingRowColors(True)
        self.tabla_r.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla_r.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.tabla_r.setShowGrid(False)
        self.tabla_r.verticalHeader().setDefaultSectionSize(32)
        h = self.tabla_r.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        self.tabla_r.setColumnWidth(0, 38)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.tabla_r.itemChanged.connect(self._r_item_cambiado)
        t.capa.addWidget(self.tabla_r, 1)
        c.addWidget(t, 1)

        b = QHBoxLayout()
        cambiar = _boton("←  Cambiar archivos")
        cambiar.clicked.connect(lambda: self._ir(self.P_R_CARGAR))
        self.progreso_r = QProgressBar()
        self.progreso_r.setRange(0, 0)
        self.progreso_r.setFixedWidth(200)
        self.progreso_r.hide()
        self.b_r_generar = _boton("Generar informe restaurado  →", primario=True)
        self.b_r_generar.clicked.connect(self._generar_informe)
        b.addWidget(cambiar)
        b.addStretch()
        b.addWidget(self.progreso_r)
        b.addWidget(self.b_r_generar)
        c.addLayout(b)
        return w

    def _rellenar_r_revisar(self) -> None:
        from .ventana_principal import COLORES  # evita la importación circular
        rest: Restauracion = self.rest
        self.lbl_r_archivo.setText(f"{rest.ruta.name}  ·  con {rest.ruta_tabla.name}")
        avisos = rest.avisos
        self.lbl_r_avisos.setText("⚠  " + "\n⚠  ".join(avisos[:8]) + (f"\n…y {len(avisos) - 8} más" if
                                                                        len(avisos) > 8 else ""))
        self.lbl_r_avisos.setVisible(bool(avisos))
        t = self.tabla_r
        t.blockSignals(True)
        t.setRowCount(0)
        for i, f in enumerate(rest.filas):
            t.insertRow(i)
            marca = QTableWidgetItem()
            etiqueta = QTableWidgetItem(f.etiqueta)
            negrita = etiqueta.font()
            negrita.setBold(True)
            etiqueta.setFont(negrita)
            veces = QTableWidgetItem(str(f.veces))
            veces.setTextAlignment(Qt.AlignCenter)
            if f.dato:
                marca.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                marca.setCheckState(Qt.Checked if f.activa else Qt.Unchecked)
                sustituto = QTableWidgetItem(f.sustituto)
                sustituto.setToolTip(f"Doble clic para editar.\nEn la tabla de consulta: {f.dato.original}")
                cat_texto = f.dato.nombre_categoria + (f"  (abreviatura de {f.abreviatura_de})"
                                                       if f.abreviatura_de else "")
                categoria = QTableWidgetItem(cat_texto)
                categoria.setForeground(QBrush(QColor(COLORES.get(f.dato.categoria, "#1E2B3A"))))
                categoria.setFont(negrita)
            else:
                marca.setFlags(Qt.ItemIsEnabled)
                sustituto = QTableWidgetItem("— no está en la tabla de consulta: se deja tal cual —")
                sustituto.setForeground(QBrush(QColor(COLOR_SIN_DATO)))
                sustituto.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                etiqueta.setBackground(QBrush(QColor(AMARILLO)))
                categoria = QTableWidgetItem("")
            for it in (etiqueta, veces, categoria):
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            for col, it in enumerate((marca, etiqueta, sustituto, veces, categoria)):
                t.setItem(i, col, it)
            self._r_tachar(i, f.dato is not None and not f.activa)
        t.blockSignals(False)
        self._r_resumen()

    def _r_tachar(self, fila: int, tachar: bool) -> None:
        for col in (1, 2):
            celda = self.tabla_r.item(fila, col)
            f = celda.font()
            f.setStrikeOut(tachar)
            celda.setFont(f)

    def _r_item_cambiado(self, item: QTableWidgetItem) -> None:
        fila = self.rest.filas[item.row()]
        if item.column() == 0 and fila.dato:
            fila.activa = item.checkState() == Qt.Checked
            self.tabla_r.blockSignals(True)
            self._r_tachar(item.row(), not fila.activa)
            self.tabla_r.blockSignals(False)
        elif item.column() == 2 and fila.dato:
            texto = " ".join(item.text().split())
            if texto:
                fila.sustituto = texto
            self.tabla_r.blockSignals(True)
            item.setText(fila.sustituto)
            self.tabla_r.blockSignals(False)
        self._r_resumen()

    def _r_resumen(self) -> None:
        rest = self.rest
        activas = [f for f in rest.conocidas if f.activa]
        partes = [f"{len(rest.filas)} etiqueta{'s' if len(rest.filas) != 1 else ''} en el informe",
                  f"{len(activas)} se restaurarán ({sum(f.veces for f in activas)} apariciones)"]
        if rest.desconocidas:
            partes.append(f"{len(rest.desconocidas)} sin dato en la tabla")
        self.lbl_r_resumen.setText("  ·  ".join(partes))
        self.b_r_generar.setEnabled(bool(activas))

    def _generar_informe(self) -> None:
        rest: Restauracion = self.rest
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar informe restaurado",
                                              str(ruta_restaurada_por_defecto(rest.ruta)),
                                              "Documentos de Word (*.docx)")
        if not ruta:
            return
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".docx":
            ruta = ruta.with_suffix(".docx")
        resaltar = self.chk_resaltar.isChecked()
        self.b_r_generar.setEnabled(False)
        self.progreso_r.show()
        self._hilo = en_segundo_plano(self, lambda prog: restaurar(rest, ruta, resaltar), lambda _: None,
                                      self._informe_generado, self._fallo_informe)

    def _fallo_informe(self, mensaje: str) -> None:
        self.progreso_r.hide()
        self.b_r_generar.setEnabled(True)
        QMessageBox.warning(self, "No se pudo generar el informe", mensaje)

    # ============================================================ 3 guardar
    def _pagina_r_resultado(self) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(40, 20, 40, 20)
        c.setSpacing(12)
        estado = Tarjeta()
        fila = QHBoxLayout()
        fila.setSpacing(16)
        self.r_icono = QLabel()
        self.r_icono.setAlignment(Qt.AlignTop)
        textos = QVBoxLayout()
        textos.setSpacing(4)
        self.r_titulo = QLabel()
        self.r_titulo.setObjectName("tituloTarjeta")
        self.r_ruta = QLabel()
        self.r_ruta.setObjectName("ayuda")
        self.r_ruta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.r_ruta.setWordWrap(True)
        self.r_estado = QLabel()
        self.r_estado.setWordWrap(True)
        self.r_avisos = QLabel()
        self.r_avisos.setObjectName("aviso")
        self.r_avisos.setWordWrap(True)
        for x in (self.r_titulo, self.r_ruta, self.r_estado, self.r_avisos):
            textos.addWidget(x)
        fila.addWidget(self.r_icono)
        fila.addLayout(textos, 1)
        estado.capa.addLayout(fila)
        c.addWidget(estado)

        tabla = Tarjeta("Qué se ha restaurado",
                        "El informe restaurado contiene los datos reales: trátalo como confidencial, igual que la "
                        "tabla de consulta.")
        self.tabla_r_res = QTableWidget(0, 3)
        self.tabla_r_res.setHorizontalHeaderLabels(["Etiqueta", "Dato real en el informe", "Veces"])
        self.tabla_r_res.verticalHeader().hide()
        self.tabla_r_res.setAlternatingRowColors(True)
        self.tabla_r_res.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla_r_res.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla_r_res.setShowGrid(False)
        self.tabla_r_res.verticalHeader().setDefaultSectionSize(30)
        h = self.tabla_r_res.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        tabla.capa.addWidget(self.tabla_r_res, 1)
        c.addWidget(tabla, 1)

        botones = QHBoxLayout()
        volver = _boton("←  Volver a revisar")
        volver.clicked.connect(lambda: self._ir(self.P_R_REVISAR))
        otro = _boton("Restaurar otro informe")
        otro.clicked.connect(self._otro_informe)
        carpeta = _boton("Abrir carpeta")
        carpeta.clicked.connect(lambda: self._mostrar_en_carpeta(self._r_salida))
        abrir = _boton("Abrir informe", primario=True)
        abrir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._r_salida))))
        botones.addWidget(volver)
        botones.addWidget(otro)
        botones.addStretch()
        botones.addWidget(carpeta)
        botones.addWidget(abrir)
        c.addLayout(botones)
        return w

    def _informe_generado(self, res: ResultadoRestauracion) -> None:
        self.progreso_r.hide()
        self.b_r_generar.setEnabled(True)
        self._r_salida = res.ruta_salida
        self.r_ruta.setText(str(res.ruta_salida))
        if res.correcto:
            self.r_icono.setPixmap(icono_ok(88))
            self.r_titulo.setText("Informe restaurado correctamente")
            self.r_estado.setObjectName("ok")
            self.r_estado.setText(f"✓  Verificación superada: se han sustituido {res.sustituciones} etiquetas por "
                                  "los datos reales y no queda ninguna de las marcadas en el informe.")
        else:
            self.r_icono.setPixmap(icono_alerta(88))
            self.r_titulo.setText("Informe generado con etiquetas pendientes")
            self.r_estado.setObjectName("error")
            self.r_estado.setText("Estas etiquetas siguen en el informe; revísalas a mano:\n• " +
                                  "\n• ".join(res.pendientes))
        for lbl in (self.r_estado,):
            lbl.style().unpolish(lbl)
            lbl.style().polish(lbl)
        avisos = self.rest.avisos
        self.r_avisos.setText("⚠  " + "\n⚠  ".join(avisos[:6]) + (f"\n…y {len(avisos) - 6} más"
                                                                   if len(avisos) > 6 else ""))
        self.r_avisos.setVisible(bool(avisos))
        filas = [f for f in self.rest.conocidas if f.activa]
        self.tabla_r_res.setRowCount(0)
        for i, f in enumerate(filas):
            self.tabla_r_res.insertRow(i)
            et = QTableWidgetItem(f.etiqueta)
            negrita = et.font()
            negrita.setBold(True)
            et.setFont(negrita)
            veces = QTableWidgetItem(str(f.veces))
            veces.setTextAlignment(Qt.AlignCenter)
            for col, it in enumerate((et, QTableWidgetItem(f.sustituto), veces)):
                self.tabla_r_res.setItem(i, col, it)
        self._ir(self.P_R_RESULTADO)
        for lbl in (self.r_estado, self.r_avisos):  # etiquetas con salto de línea y padding (ya visibles)
            lbl.setMinimumHeight(0)
            # heightForWidth no cuenta el relleno (padding) de la hoja de estilos: se suma.
            lbl.setMinimumHeight(max(lbl.sizeHint().height(),
                                     lbl.heightForWidth(lbl.width() or self.paginas.width() - 200) + 22))

    def _otro_informe(self) -> None:
        self.rest = None
        self.z_informe.vaciar()
        self._actualizar_b_revisar()
        self._ir(self.P_R_CARGAR)
