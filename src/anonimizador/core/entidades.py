"""Modelo de datos: hallazgos de los detectores y entidades consolidadas."""
from __future__ import annotations

from dataclasses import dataclass, field

# clave -> (nombre visible, descripción)
CATEGORIAS: dict[str, tuple[str, str]] = {
    "personas": ("Personas", "Comparecientes (PARTE A, B…), administradores, representantes y otras personas"),
    "notario": ("Notario", "Nombre del notario autorizante o sustituto"),
    "fechas": ("Fechas", "Fechas en número o en letra (no las de leyes citadas ni las de nacimiento)"),
    "documentos": ("DNI / NIE / NIF", "Documentos de identidad y fiscales"),
    "bancarios": ("IBAN / Cuentas", "IBAN y códigos cuenta cliente"),
    "catastro": ("Ref. catastral", "Referencias catastrales"),
    "matriculas": ("Matrículas", "Matrículas de vehículos"),
    "registro": ("Datos registrales", "Registro, tomo, libro, folio, finca, IDUFIR, CSV, protocolo"),
    "domicilios": ("Domicilios", "Domicilios, vecindad y situación de la finca"),
    "sociedades": ("Sociedades", "Denominación de sociedades intervinientes"),
    "contacto": ("Contacto", "Teléfonos y correos electrónicos"),
    "manual": ("Manual", "Términos añadidos a mano"),
}

# Si dos hallazgos se solapan con la misma longitud, gana el de menor índice.
PRIORIDAD = ["manual", "notario", "personas", "documentos", "bancarios", "catastro", "matriculas",
             "registro", "sociedades", "fechas", "contacto", "domicilios"]


@dataclass
class Hallazgo:
    categoria: str
    ini: int
    fin: int
    etiqueta: str  # puede contener "{n}" para numerar automáticamente
    clave: str | None = None  # agrupa hallazgos de la misma entidad
    variantes: list[str] = field(default_factory=list)  # textos extra a buscar
    valor: str | None = None  # texto completo si el dato ocupa varios trozos (casilla de dos líneas)
    pagina_completa: int | None = None  # se tapa la página entera (número desde 0)
    propagar: bool = True  # buscar el valor en todo el documento (no con lecturas dudosas del OCR)


@dataclass
class Entidad:
    categoria: str
    valor: str  # texto original tal como aparece la primera vez
    etiqueta: str
    ocurrencias: list[tuple[int, int]] = field(default_factory=list)
    variantes: list[str] = field(default_factory=list)
    activa: bool = True
    manual: bool = False
    pagina_completa: int | None = None  # copia de documento de identidad: se tapa la página entera
    propagar: bool = True

    @property
    def nombre_categoria(self) -> str:
        return CATEGORIAS.get(self.categoria, (self.categoria, ""))[0]
