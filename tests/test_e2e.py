import re

import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.documento import TextoDocumento, plegar
from anonimizador.core.redactor import anonimizar

from generar_fixtures import DATOS


@pytest.fixture(scope="module")
def resultado(escritura_ficticia, tmp_path_factory):
    analisis = analizar(escritura_ficticia)
    salida = tmp_path_factory.mktemp("salida") / "anonimizado.pdf"
    return analisis, anonimizar(analisis, salida)


def _texto(ruta) -> str:
    with pymupdf.open(ruta) as doc:
        return TextoDocumento.desde_pdf(doc).texto


def test_verificacion_correcta(resultado):
    _, r = resultado
    assert r.correcto, r.pendientes
    assert r.avisos == []
    assert r.sustituciones > 40


@pytest.mark.parametrize("clave", sorted(DATOS))
def test_ningun_dato_ficticio_sobrevive(resultado, clave):
    _, r = resultado
    salida = re.sub(r"\s+", " ", plegar(_texto(r.ruta_salida)))
    valor = re.sub(r"\s+", " ", plegar(DATOS[clave]))
    assert valor not in salida


def test_etiquetas_y_estructura(resultado, escritura_ficticia):
    _, r = resultado
    texto = _texto(r.ruta_salida)
    for etiqueta in ("[PERSONA 1]", "[PERSONA 3]", "[NOTARIO 1]", "[FECHA 1]", "[IBAN 1]", "[REF. CATASTRAL 1]",
                     "[DNI PERSONA 1]", "[DOMICILIO PERSONA 3]"):
        assert etiqueta in texto
    # El resto del texto se conserva.
    for frase in ("COMPARECEN:", "mayor de edad", "Notario del Ilustre", "INTERVIENEN:"):
        assert frase in texto
    with pymupdf.open(r.ruta_salida) as a, pymupdf.open(escritura_ficticia) as b:
        assert a.page_count == b.page_count
        assert not any(a.metadata.get(k) for k in ("title", "author", "producer", "creator"))


def test_desmarcar_entidad_la_conserva(escritura_ficticia, tmp_path):
    analisis = analizar(escritura_ficticia)
    for e in analisis.entidades:
        if e.categoria == "fechas":
            e.activa = False
    r = anonimizar(analisis, tmp_path / "parcial.pdf")
    assert r.correcto
    assert "15/03/2010" in _texto(r.ruta_salida)


def test_termino_manual(escritura_ficticia, tmp_path):
    analisis = analizar(escritura_ficticia)
    assert analisis.anadir_termino("ingeniera", "[PROFESIÓN]") is not None
    r = anonimizar(analisis, tmp_path / "manual.pdf")
    texto = _texto(r.ruta_salida)
    assert "ingeniera" not in texto and "[PROFESI" in texto


def test_no_sobrescribe_original(escritura_ficticia):
    analisis = analizar(escritura_ficticia)
    with pytest.raises(ValueError):
        anonimizar(analisis, escritura_ficticia)
