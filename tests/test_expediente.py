"""Expediente: varios documentos de una misma operación con etiquetas comunes."""
import re
from collections import Counter

import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.expediente import (analizar_expediente, anonimizar_expediente, clave_nombre,
                                          exportar_csv_expediente)
from generar_fixtures import crear_escritura, crear_expediente, crear_hoja_cotejo


def _tapado(a):
    return {i for x, y, _ in a.ocurrencias_finales() for i in range(x, y)}


@pytest.fixture(scope="module")
def rutas(tmp_path_factory):
    return crear_expediente(tmp_path_factory.mktemp("exp"))


@pytest.fixture()
def exp(rutas):
    return analizar_expediente(rutas)


def _grupo(exp, valor):
    return next(g for g in exp.grupos if valor in g.valores)


def test_un_solo_documento_es_igual_que_antes(rutas):
    solo = analizar(rutas[0])
    exp = analizar_expediente(rutas[:1])
    assert [(e.valor, e.etiqueta) for e in exp.documentos[0].entidades] == \
           [(e.valor, e.etiqueta) for e in solo.entidades]
    assert [g.etiqueta for g in exp.grupos] == [e.etiqueta for e in solo.entidades]
    assert exp.sugerencias == []


def test_misma_persona_misma_etiqueta_en_todos_los_documentos(exp):
    juan = _grupo(exp, "JUAN EJEMPLO PRUEBAS")
    assert "PRUEBAS EJEMPLO, JUAN" in juan.valores  # apellidos delante en la hoja de cotejo
    assert juan.documentos() == [0, 1] and juan.etiqueta == "[PERSONA 1]"
    maria = _grupo(exp, "MARÍA INVENTADA DE LA SIMULACIÓN")
    assert "MARIA INVENTADA DE LA SIMULACION" in maria.valores  # sin tildes
    notario = _grupo(exp, "ALBERTO FICTICIO NOTARIAL")
    assert "Alberto Ficticio Notarial" in notario.valores and notario.etiqueta == "[NOTARIO 1]"
    # El DNI de la compradora en la hoja lleva su número de persona, como en la escritura.
    assert _grupo(exp, "87654321X").etiqueta == f"[DNI {maria.etiqueta.strip('[]')}]"


def test_etiquetas_unicas_en_todo_el_expediente(exp):
    etiquetas = [g.etiqueta for g in exp.grupos]
    assert not [t for t, n in Counter(etiquetas).items() if n > 1]
    assert all(re.fullmatch(r"\[[^\[\]]+ \d+(?: \(\d+\))?\]", t) for t in etiquetas)
    # La numeración es del expediente: la hoja continúa la de la escritura.
    assert {"[Nº PROTOCOLO 1]", "[Nº PROTOCOLO 2]"} <= set(etiquetas)


def test_ningun_documento_tapa_menos_que_por_separado(rutas, exp):
    for ruta, a in zip(rutas, exp.documentos):
        solo = analizar(ruta)
        assert solo.texto.texto == a.texto.texto
        assert not (_tapado(solo) - _tapado(a)), ruta.name


def test_busqueda_cruzada(tmp_path):
    """Un dato que en la hoja ninguna regla detecta (la casilla de nacionalidad se conserva) se
    encuentra porque está en la escritura."""
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"nacionalidad": "Terrassa"})
    assert "Terrassa" not in {e.valor for e in analizar(hoja).entidades}  # por separado, no se tapa
    exp = analizar_expediente([escritura, hoja])
    assert _grupo(exp, "Terrassa").documentos() == [0, 1]


def test_mismo_lugar_en_categorias_distintas(tmp_path):
    """"Terrassa": municipio en la escritura y notaría en la hoja de cotejo: una sola etiqueta."""
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"notaria": "Terrassa"})
    exp = analizar_expediente([escritura, hoja])
    assert _grupo(exp, "Terrassa").documentos() == [0, 1]


def test_coincidencia_dudosa_se_propone_y_se_puede_unir(tmp_path):
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"comprador": "JUAN PRUEBAS", "nombre": "JUAN PRUEBAS"})
    exp = analizar_expediente([escritura, hoja])
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    assert sug.motivo == "nombre incompleto"
    juan, incompleto = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "JUAN PRUEBAS")
    assert juan.etiqueta != incompleto.etiqueta
    unido = exp.unir(sug.a, sug.b)
    assert {"JUAN EJEMPLO PRUEBAS", "JUAN PRUEBAS"} <= set(unido.valores)
    assert unido.etiqueta == "[PERSONA 1]" and incompleto not in exp.grupos
    assert sug not in exp.sugerencias


def test_descartar_mantiene_separados(tmp_path):
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"comprador": "JUAN PRUEBAS", "nombre": "JUAN PRUEBAS"})
    exp = analizar_expediente([escritura, hoja])
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    exp.descartar(sug)
    assert _grupo(exp, "JUAN PRUEBAS") is not _grupo(exp, "JUAN EJEMPLO PRUEBAS")


def test_nunca_se_une_por_un_solo_apellido():
    assert clave_nombre("GUTIERREZ, Juan-Benito") == clave_nombre("Juan Benito Gutiérrez")
    assert clave_nombre("Juan Gutiérrez") != clave_nombre("Ana Gutiérrez")


def test_terminos_y_ediciones_en_el_expediente(exp):
    g = exp.anadir_termino("Sabadell")
    assert g.documentos() == [0] and g.etiqueta == "[OCULTO 1]"
    juan = _grupo(exp, "JUAN EJEMPLO PRUEBAS")
    assert exp.cambiar_etiqueta(juan, "[NOTARIO 1]") == "[NOTARIO 2]"  # ya la usa otro dato
    assert all(e.etiqueta == "[NOTARIO 2]" for _, e in juan.miembros)


def test_generar_expediente(exp, tmp_path):
    resultados = anonimizar_expediente(exp, tmp_path)
    assert [r.ruta_salida.name for r in resultados] == ["escritura_anonimizado.pdf", "hoja_cotejo_anonimizado.pdf"]
    assert all(r.correcto for r in resultados), [r.pendientes for r in resultados]
    textos = ["".join(p.get_text() for p in pymupdf.open(r.ruta_salida)) for r in resultados]
    assert all("[PERSONA 1]" in t and "[NOTARIO 1]" in t for t in textos)
    # Las abreviaturas son comunes: el mismo dato tiene la misma en todos los documentos.
    abreviaturas = {}
    for _, e in (m for g in exp.grupos for m in g.miembros):
        if e.abreviatura:
            assert abreviaturas.setdefault(e.etiqueta, e.abreviatura) == e.abreviatura
    csv = exportar_csv_expediente(exp, tmp_path / "exp.csv").read_text(encoding="utf-8-sig")
    assert "Documentos;Páginas" in csv and "E1 · HC1" in csv and "E1 = escritura.pdf" in csv and "escritura.pdf" in csv and "hoja_cotejo.pdf" in csv


def test_codigos_cortos_de_documento(rutas, exp):
    """E1, E2… las escrituras y HC1, HC2… las hojas de cotejo; la columna usa los códigos."""
    assert exp.codigos == ["E1", "HC1"]
    assert exp.leyenda == f"E1 = {rutas[0].name} · HC1 = {rutas[1].name}"
    juan = _grupo(exp, "JUAN EJEMPLO PRUEBAS")
    assert re.fullmatch(r"E1: [\d, -]+ · HC1: [\d, -]+", exp.paginas(juan)), exp.paginas(juan)
    assert analizar_expediente([rutas[1], rutas[0], rutas[1]]).codigos == ["HC1", "E1", "HC2"]
