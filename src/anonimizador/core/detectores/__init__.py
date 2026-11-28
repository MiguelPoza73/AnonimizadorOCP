from .fechas import detectar_fechas
from .identificadores import detectar_bancarios, detectar_catastro, detectar_contacto, detectar_documentos
from .personas import detectar_domicilios, detectar_notario, detectar_personas
from .registro import detectar_registro, detectar_sociedades

__all__ = [
    "detectar_bancarios", "detectar_catastro", "detectar_contacto", "detectar_documentos",
    "detectar_domicilios", "detectar_fechas", "detectar_notario", "detectar_personas",
    "detectar_registro", "detectar_sociedades",
]
