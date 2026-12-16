from .fechas import detectar_fechas
from .ocr_paginas import detectar_ocr, propagar_nombres_ocr, unir_lecturas_ocr
from .formulario import detectar_formulario, es_formulario, extraer_casillas, rangos_protegidos
from .identificadores import (detectar_bancarios, detectar_catastro, detectar_contacto, detectar_documentos,
                              detectar_matriculas)
from .informe import detectar_informe_datos, detectar_informe_nombres, es_informe
from .personas import detectar_domicilios, detectar_notario, detectar_personas
from .registro import detectar_registro, detectar_sociedades

__all__ = [
    "detectar_bancarios", "detectar_catastro", "detectar_contacto", "detectar_documentos",
    "detectar_domicilios", "detectar_fechas", "detectar_ocr", "propagar_nombres_ocr", "unir_lecturas_ocr", "detectar_formulario", "es_formulario", "extraer_casillas",
    "rangos_protegidos", "detectar_matriculas", "detectar_notario", "detectar_personas",
    "detectar_registro", "detectar_sociedades", "detectar_informe_datos", "detectar_informe_nombres",
    "es_informe",
]
