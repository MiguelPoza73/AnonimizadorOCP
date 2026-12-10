"""Etiquetas únicas: cada dato tiene su propia etiqueta [TIPO n] y ningún otro dato la comparte.

Es lo que permite, más adelante, devolver a los datos reales un informe redactado a partir
del PDF anonimizado sin ninguna ambigüedad.
"""
import re
from collections import Counter

import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.correspondencias import correspondencias, exportar_csv
from anonimizador.core.redactor import anonimizar
from generar_fixtures import crear_escritura, crear_hoja_cotejo

FORMATO = re.compile(r"\[[^\[\]]+ \d+(?: \(\d+\))?\]")


@pytest.fixture(scope="module")
def escritura(tmp_path_factory):
    return analizar(crear_escritura(tmp_path_factory.mktemp("et") / "escritura.pdf"))


@pytest.mark.parametrize("crear", [crear_escritura, crear_hoja_cotejo], ids=["escritura", "hoja_cotejo"])
def test_etiquetas_unicas_y_numeradas(crear, tmp_path):
    a = analizar(crear(tmp_path / "doc.pdf"))
    etiquetas = [e.etiqueta for e in a.entidades]
    assert all(FORMATO.fullmatch(t) for t in etiquetas), etiquetas
    repetidas = [t for t, n in Counter(etiquetas).items() if n > 1]
    assert not repetidas, repetidas


def test_comparecientes_son_personas_y_sus_datos_se_vinculan(escritura):
    etiqueta = {e.valor: e.etiqueta for e in escritura.entidades}
    assert etiqueta["JUAN EJEMPLO PRUEBAS"] == "[PERSONA 1]"
    assert etiqueta["MARÍA INVENTADA DE LA SIMULACIÓN"] == "[PERSONA 3]"
    # El DNI y el domicilio de cada compareciente llevan su número de persona.
    assert etiqueta["12345678Z"] == "[DNI PERSONA 1]"
    assert etiqueta["87654321X"] == "[DNI PERSONA 3]"
    assert etiqueta["calle de los Ensayos número 12, piso 3º, puerta 2ª"] == "[DOMICILIO PERSONA 1]"
    assert not any("PARTE" in e.etiqueta for e in escritura.entidades)


def test_terminos_manuales_y_ediciones_no_repiten_etiquetas(escritura):
    a = escritura
    uno = a.anadir_termino("Terrassa")
    dos = a.anadir_termino("Sabadell")
    assert (uno.etiqueta, dos.etiqueta) == ("[OCULTO 1]", "[OCULTO 2]")
    # Una etiqueta que ya usa otro dato se numera; una nueva se respeta.
    assert a.etiqueta_libre("[PERSONA 1]") == "[PERSONA 5]"
    assert a.etiqueta_libre("VENDEDOR") == "[VENDEDOR 1]"
    persona = next(e for e in a.entidades if e.etiqueta == "[PERSONA 1]")
    assert a.etiqueta_libre("[PERSONA 1]", excepto=persona) == "[PERSONA 1]"  # su propia etiqueta


def test_abreviaturas_unicas_en_el_pdf_y_en_la_tabla(tmp_path):
    """En las casillas pequeñas de la hoja de cotejo la etiqueta no cabe: se escribe una
    abreviatura [*n] única por dato, que aparece en la tabla de consulta y en el CSV."""
    a = analizar(crear_hoja_cotejo(tmp_path / "hoja.pdf"))
    r = anonimizar(a, tmp_path / "salida.pdf")
    assert r.correcto, r.pendientes
    texto = "".join(p.get_text() for p in pymupdf.open(r.ruta_salida))
    assert "[*]" not in texto
    filas = [c for c in correspondencias(a) if c.abreviatura]
    assert filas, "la hoja sintética tiene casillas pequeñas"
    assert len({c.abreviatura for c in filas}) == len(filas)  # una por dato
    for c in filas:
        assert c.abreviatura in texto or c.abreviatura.strip("[]") in texto
    csv = exportar_csv(a, tmp_path / "t.csv").read_text(encoding="utf-8-sig")
    assert "Abreviatura en el PDF" in csv
    assert f";{filas[0].abreviatura}" in csv
