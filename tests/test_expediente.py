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


# ------------------------------------------------------------- unificación manual
def _escritura_y_hoja(tmp_path):
    """Escritura y hoja de cotejo con el comprador escrito incompleto ("JUAN PRUEBAS")."""
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"comprador": "JUAN PRUEBAS", "nombre": "JUAN PRUEBAS"})
    return analizar_expediente([escritura, hoja])


def _estado(exp):
    return [(g.etiqueta, g.categoria, list(g.valores), g.activa) for g in exp.grupos]


def test_unificar_con_principal(tmp_path):
    exp = _escritura_y_hoja(tmp_path)
    juan, inc = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "JUAN PRUEBAS")
    veces = juan.veces + inc.veces
    u = exp.unificar([inc, juan], principal=juan)
    assert u is juan and not any(g is inc for g in exp.grupos)
    assert u.valores[0] == "JUAN EJEMPLO PRUEBAS" and "JUAN PRUEBAS" in u.valores
    assert u.etiqueta == "[PERSONA 1]" and u.veces == veces
    assert any(g is u for g in exp.unidos_a_mano)


def test_unificar_tipos_distintos_manda_el_principal(exp):
    juan, sabadell = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "Sabadell")
    u = exp.unificar([juan, sabadell], principal=sabadell)
    assert u.categoria == "domicilios" and u.etiqueta.startswith("[MUNICIPIO")
    dni = _grupo(exp, "12345678Z")
    assert re.fullmatch(r"\[DNI \d+\]", dni.etiqueta)  # ya no cuelga de una persona


def test_unificar_tipos_distintos_principal_persona(exp):
    juan, sabadell = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "Sabadell")
    u = exp.unificar([sabadell, juan], principal=juan)
    assert u.categoria == "personas" and u.etiqueta == "[PERSONA 1]"
    assert _grupo(exp, "12345678Z").etiqueta == "[DNI PERSONA 1]"


def test_etiqueta_a_mano_del_principal_se_conserva(exp):
    juan, lucia = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "LUCÍA FALSA MODELO")
    assert exp.cambiar_etiqueta(juan, "[COMPRADOR]") == "[COMPRADOR 1]"
    u = exp.unificar([juan, lucia], juan)
    assert u.etiqueta == "[COMPRADOR 1]" and u.fija


def test_etiqueta_a_mano_del_otro_desaparece(exp):
    juan, lucia = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "LUCÍA FALSA MODELO")
    exp.cambiar_etiqueta(lucia, "[CONYUGE]")
    u = exp.unificar([juan, lucia], juan)
    assert u.etiqueta == "[PERSONA 1]" and not any(g.etiqueta.startswith("[CONYUGE") for g in exp.grupos)


def test_estado_marcado_lo_pone_el_principal(exp):
    juan, lucia = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "LUCÍA FALSA MODELO")
    lucia.activa = False
    u = exp.unificar([juan, lucia], juan)
    assert u.activa and all(e.activa for _, e in u.miembros)


def test_separar_restaura_estado_de_antes(exp):
    juan, lucia = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "LUCÍA FALSA MODELO")
    lucia.activa = False
    foto = _estado(exp)
    u = exp.unificar([juan, lucia], juan)
    u.activa = False
    exp.cambiar_etiqueta(u, "[X]")
    exp.separar(u)
    assert _estado(exp) == foto
    assert exp.unidos_a_mano == []


def test_separar_uniones_encadenadas(exp):
    a, b, c = (_grupo(exp, v) for v in ("JUAN EJEMPLO PRUEBAS", "LUCÍA FALSA MODELO", "Pedro Anterior Vendedor"))
    valores_ab = set(a.valores + b.valores)
    u1 = exp.unificar([a, b], a)
    u2 = exp.unificar([u1, c], c)
    partes = exp.separar(u2)
    assert any(p is u1 for p in partes) and u1.union is not None and set(u1.valores) == valores_ab
    assert [g.etiqueta for g in exp.unidos_a_mano] == [u1.etiqueta]


def test_sugerencias_tras_unificar(tmp_path):
    exp = _escritura_y_hoja(tmp_path)
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    exp.unificar([sug.b, sug.a], sug.a)
    assert sug not in exp.sugerencias
    vivos = {id(g) for g in exp.grupos}
    assert all(s.a is not s.b and id(s.a) in vivos and id(s.b) in vivos for s in exp.sugerencias)


def test_es_el_mismo_igual_que_antes(tmp_path):
    exp = _escritura_y_hoja(tmp_path)
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    unido = exp.unir(sug.a, sug.b)
    assert unido.etiqueta == "[PERSONA 1]" and any(g is unido for g in exp.unidos_a_mano)


def test_unificar_valida_argumentos(exp):
    juan, lucia, pedro = (_grupo(exp, v) for v in ("JUAN EJEMPLO PRUEBAS", "LUCÍA FALSA MODELO", "Pedro Anterior Vendedor"))
    with pytest.raises(ValueError):
        exp.unificar([juan], juan)
    with pytest.raises(ValueError):
        exp.unificar([juan, lucia], pedro)
    with pytest.raises(ValueError):
        exp.separar(juan)


def test_unificar_no_cambia_lo_tapado(tmp_path):
    exp = _escritura_y_hoja(tmp_path)
    antes = [_tapado(a) for a in exp.documentos]
    exp.unificar([_grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "JUAN PRUEBAS")], _grupo(exp, "JUAN EJEMPLO PRUEBAS"))
    assert [_tapado(a) for a in exp.documentos] == antes
    resultados = anonimizar_expediente(exp, tmp_path / "salida")
    assert all(r.correcto for r in resultados), [r.pendientes for r in resultados]
    texto_hoja = "".join(p.get_text() for p in pymupdf.open(resultados[1].ruta_salida))
    assert "[PERSONA 1]" in texto_hoja and "JUAN" not in texto_hoja
    csv = exportar_csv_expediente(exp, tmp_path / "t.csv").read_text(encoding="utf-8-sig")
    assert csv.count("[PERSONA 1];") == 1 and "JUAN EJEMPLO PRUEBAS / " in csv and "JUAN PRUEBAS" in csv


def test_separar_conserva_las_sugerencias(tmp_path):
    """Tras separar, las preguntas del programa vuelven a apuntar a grupos que existen y «Es el mismo»
    no pierde ningún dato."""
    exp = _escritura_y_hoja(tmp_path)
    juan, inc, lucia = (_grupo(exp, v) for v in ("JUAN EJEMPLO PRUEBAS", "JUAN PRUEBAS", "LUCÍA FALSA MODELO"))
    miembros = sum(len(g.miembros) for g in exp.grupos)
    exp.unificar([juan, lucia], lucia)
    exp.separar(next(g for g in exp.grupos if g.union is not None))
    vivos = {id(g) for g in exp.grupos}
    assert all(id(s.a) in vivos and id(s.b) in vivos for s in exp.sugerencias)
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    exp.unir(sug.a, sug.b)
    assert sum(len(g.miembros) for g in exp.grupos) == miembros
    assert any("JUAN PRUEBAS" in g.valores and "JUAN EJEMPLO PRUEBAS" in g.valores for g in exp.grupos)


def test_separar_no_repite_una_etiqueta_a_mano(exp):
    juan, lucia, pedro = (_grupo(exp, v) for v in ("JUAN EJEMPLO PRUEBAS", "LUCÍA FALSA MODELO", "Pedro Anterior Vendedor"))
    exp.cambiar_etiqueta(juan, "[COMPRADOR]")
    u = exp.unificar([juan, lucia], lucia)
    assert exp.cambiar_etiqueta(pedro, "[COMPRADOR]") == "[COMPRADOR 1]"  # ha quedado libre
    exp.separar(u)
    etiquetas = [g.etiqueta for g in exp.grupos]
    assert len(etiquetas) == len(set(etiquetas))


def test_separar_no_devuelve_preguntas_ya_contestadas(tmp_path):
    exp = _escritura_y_hoja(tmp_path)
    juan, lucia = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "LUCÍA FALSA MODELO")
    u = exp.unificar([juan, lucia], lucia)
    sug = next(s for s in exp.sugerencias if "JUAN PRUEBAS" in s.a.valores + s.b.valores)
    exp.descartar(sug)
    exp.separar(u)
    assert not any("JUAN PRUEBAS" in s.a.valores + s.b.valores for s in exp.sugerencias)


@pytest.mark.parametrize("principal", ["calle del Ejemplo número 7, planta 1ª, puerta 4ª, de Sabadell", "Sabadell"])
def test_se_queda_la_etiqueta_del_principal(exp, principal):
    """La etiqueta del grupo unido es exactamente la del dato elegido como principal, no la del que
    aparece primero (aunque este cuelgue de una persona: [DOMICILIO PERSONA 1])."""
    grupos = [_grupo(exp, v) for v in ("calle de los Ensayos número 12, piso 3º, puerta 2ª",
                                       "calle del Ejemplo número 7, planta 1ª, puerta 4ª, de Sabadell", "Sabadell")]
    elegido = _grupo(exp, principal)
    etiqueta = elegido.etiqueta
    u = exp.unificar(grupos, elegido)
    assert u.etiqueta == etiqueta and all(e.etiqueta == etiqueta for _, e in u.miembros)


def test_se_queda_la_etiqueta_del_principal_persona(exp):
    juan, maria = _grupo(exp, "JUAN EJEMPLO PRUEBAS"), _grupo(exp, "MARÍA INVENTADA DE LA SIMULACIÓN")
    etiqueta = maria.etiqueta
    assert etiqueta != juan.etiqueta
    u = exp.unificar([juan, maria], maria)
    assert u.etiqueta == etiqueta
    etiquetas = [g.etiqueta for g in exp.grupos]
    assert len(etiquetas) == len(set(etiquetas))
