"""Restaurar un informe de Word: las etiquetas vuelven a ser los datos reales."""
import zipfile

import pytest
from lxml import etree

from anonimizador.core.analizador import analizar
from anonimizador.core.correspondencias import exportar_csv
from anonimizador.core.expediente import analizar_expediente, anonimizar_expediente, exportar_csv_expediente
from anonimizador.core.redactor import anonimizar
from anonimizador.core.restaurador import (Dato, analizar_informe, clave_etiqueta, leer_tabla, mayuscula_inicial,
                                           restaurar, ruta_restaurada_por_defecto, texto_docx, texto_restaurado)
from generar_fixtures import crear_escritura, crear_expediente, crear_informe

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@pytest.fixture(scope="module")
def tabla_expediente(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("exp")
    exp = analizar_expediente(crear_expediente(carpeta))
    anonimizar_expediente(exp, carpeta / "salida")
    return exportar_csv_expediente(exp, carpeta / "expediente_correspondencias.csv")


@pytest.fixture(scope="module")
def tabla_documento(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("doc")
    a = analizar(crear_escritura(carpeta / "escritura.pdf"))
    anonimizar(a, carpeta / "escritura_anonimizado.pdf")
    return exportar_csv(a, carpeta / "escritura_correspondencias.csv")


def _etiqueta(tabla, texto):
    return next(d.etiqueta for d in leer_tabla(tabla) if texto in d.original)


# ------------------------------------------------------------------ tabla de consulta
def test_lee_las_dos_tablas(tabla_documento, tabla_expediente):
    for tabla in (tabla_documento, tabla_expediente):
        datos = leer_tabla(tabla)
        assert datos and all(d.etiqueta.startswith("[") for d in datos)
        juan = next(d for d in datos if "JUAN EJEMPLO PRUEBAS" in d.original)
        assert juan.etiqueta == "[PERSONA 1]" and juan.categoria == "personas"


def test_tabla_guardada_con_excel(tmp_path, tabla_expediente):
    """Excel en español guarda los CSV en ANSI (cp1252) y puede quitar el título."""
    lineas = tabla_expediente.read_text(encoding="utf-8-sig").splitlines()[2:]
    ruta = tmp_path / "excel.csv"
    ruta.write_bytes("\r\n".join(lineas).encode("cp1252", errors="replace"))
    assert [d.etiqueta for d in leer_tabla(ruta)] == [d.etiqueta for d in leer_tabla(tabla_expediente)]


def test_tabla_que_no_es_del_anonimizador(tmp_path):
    ruta = tmp_path / "otra.csv"
    ruta.write_text("Nombre;Apellidos\nJuan;Pérez\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no parece una tabla de consulta"):
        leer_tabla(ruta)


# ------------------------------------------------------------------ texto que se escribe
def test_mayuscula_inicial():
    assert mayuscula_inicial("VADIM SKOSYRSKIY LAPTEV") == "Vadim Skosyrskiy Laptev"
    assert mayuscula_inicial("MARÍA DE LOS ÁNGELES GARCÍA-PÉREZ") == "María de los Ángeles García-Pérez"
    assert mayuscula_inicial("INVERSIONES DEL SUR, S.L.U.") == "Inversiones del Sur, S.L.U."
    assert mayuscula_inicial("CALLE MAYOR NÚMERO 12, PISO 3º") == "Calle Mayor Número 12, Piso 3º"
    assert mayuscula_inicial("Juan de la Cierva") == "Juan de la Cierva"  # ya estaba bien escrito
    assert mayuscula_inicial("ABANCA, CORPORACIÓN BANCARIA,S.A.") == "Abanca, Corporación Bancaria,S.A."
    assert mayuscula_inicial("IZ") == "IZ"  # abreviatura suelta
    assert texto_restaurado(Dato("[REGISTRO 1]", "registro", "de ADEJE")) == "de Adeje"


def test_texto_restaurado_elige_la_forma_mas_completa():
    assert texto_restaurado(Dato("[MUNICIPIO 1]", "domicilios", "ADEJE / Adeje")) == "Adeje"
    assert texto_restaurado(Dato("[PERSONA 1]", "personas", "JUAN PRUEBAS / Juan Ejemplo Pruebas")) == \
        "Juan Ejemplo Pruebas"
    assert texto_restaurado(Dato("[PERSONA 2]", "personas", "PRUEBAS EJEMPLO, JUAN")) == "Pruebas Ejemplo, Juan"
    assert texto_restaurado(Dato("[DNI 1]", "documentos", "12345678Z")) == "12345678Z"
    assert texto_restaurado(Dato("[FECHA 1]", "fechas", "DOCE DE MAYO")) == "DOCE DE MAYO"  # solo nombres y lugares


def test_clave_etiqueta_tolera_lo_que_cambia_la_ia():
    assert clave_etiqueta("[Notaria 1]") == clave_etiqueta("[NOTARÍA 1]")
    assert clave_etiqueta("[ PERSONA  1 ]") == clave_etiqueta("[PERSONA 1]")
    assert clave_etiqueta("[* 3]") == clave_etiqueta("[*3]")


# ------------------------------------------------------------------ restauración
def test_restaura_el_informe(tmp_path, tabla_expediente):
    persona, notario = _etiqueta(tabla_expediente, "JUAN EJEMPLO"), _etiqueta(tabla_expediente, "FICTICIO")
    informe = crear_informe(tmp_path / "informe.docx", [
        "Informe de riesgo",
        f"Comparece {persona} ante el notario {notario}.",
        ["En la escritura, [PERS", "ONA 1] declara su domicilio."],       # etiqueta partida
        ["El titular ", f"**{persona}", " es residente."],                    # etiqueta en negrita
        f"Se menciona a [persona 1] y a [PERSONA 99].",                       # minúsculas e inventada
    ], encabezado=f"Expediente de {persona}", tabla=[["Interviniente", "Papel"], [persona, "Vendedor"]])
    rest = analizar_informe(informe, tabla_expediente)
    fila = next(f for f in rest.filas if f.etiqueta == persona)
    assert fila.veces == 6 and fila.sustituto == "Juan Ejemplo Pruebas"
    assert [f.etiqueta for f in rest.desconocidas] == ["[PERSONA 99]"]

    res = restaurar(rest, ruta_restaurada_por_defecto(informe))
    assert res.correcto and res.sustituciones == 7 and res.desconocidas == ["[PERSONA 99]"]
    texto = texto_docx(res.ruta_salida)
    assert persona not in texto and notario not in texto and "[persona 1]" not in texto
    assert texto.count("Juan Ejemplo Pruebas") == 6
    assert "Alberto Ficticio Notarial" in texto and "[PERSONA 99]" in texto
    assert "En la escritura, Juan Ejemplo Pruebas declara su domicilio." in texto
    assert "Expediente de Juan Ejemplo Pruebas" in texto  # encabezado
    assert texto_docx(informe).count(persona) == 5  # el original no se modifica


def test_formato_y_resaltado(tmp_path, tabla_expediente):
    informe = crear_informe(tmp_path / "informe.docx", [["El titular ", "**[PERSONA 1]", " es residente; ver [OCULTO 7]."]])
    for resaltar in (True, False):
        salida = tmp_path / f"salida_{resaltar}.docx"
        restaurar(analizar_informe(informe, tabla_expediente), salida, resaltar=resaltar)
        with zipfile.ZipFile(salida) as z:
            raiz = etree.fromstring(z.read("word/document.xml"))
        run = next(r for r in raiz.iter(f"{W}r") if "".join(t.text or "" for t in r.iter(f"{W}t")) ==
                   "Juan Ejemplo Pruebas")
        assert run.find(f"{W}rPr/{W}b") is not None  # conserva la negrita de la etiqueta
        sombra = run.find(f"{W}rPr/{W}shd")
        assert (sombra is not None) == resaltar
        amarillo = [r for r in raiz.iter(f"{W}r") if r.find(f"{W}rPr/{W}shd") is not None
                    and "".join(t.text or "" for t in r.iter(f"{W}t")) == "[OCULTO 7]"]
        assert bool(amarillo) == resaltar
        # Word vuelve a abrirlo: el documento sigue siendo válido para python-docx.
        import docx
        assert "Juan Ejemplo Pruebas" in "\n".join(p.text for p in docx.Document(salida).paragraphs)


def test_desmarcar_y_editar(tmp_path, tabla_expediente):
    informe = crear_informe(tmp_path / "informe.docx", ["[PERSONA 1] vende a [PERSONA 3]."])
    rest = analizar_informe(informe, tabla_expediente)
    f1, f3 = rest.filas
    f1.sustituto = "D. Juan Ejemplo"
    f3.activa = False
    res = restaurar(rest, tmp_path / "salida.docx")
    assert res.correcto
    assert texto_docx(res.ruta_salida).startswith("D. Juan Ejemplo vende a [PERSONA 3].")


def test_abreviaturas_y_tabla_de_un_documento(tmp_path, tabla_documento):
    datos = leer_tabla(tabla_documento)
    abreviada = next((d for d in datos if d.abreviatura), None)
    parrafos = ["[PERSONA 1] es el comprador."]
    if abreviada:
        parrafos.append(f"Dato abreviado: {abreviada.abreviatura}.")
    rest = analizar_informe(crear_informe(tmp_path / "informe.docx", parrafos), tabla_documento)
    res = restaurar(rest, tmp_path / "salida.docx")
    texto = texto_docx(res.ruta_salida)
    assert res.correcto and texto.startswith("Juan Ejemplo Pruebas es el comprador.")
    if abreviada:
        fila = next(f for f in rest.filas if f.etiqueta == abreviada.abreviatura)
        assert fila.abreviatura_de == abreviada.etiqueta
        assert abreviada.abreviatura not in texto


def test_etiqueta_sin_corchetes_se_avisa(tmp_path, tabla_expediente):
    rest = analizar_informe(crear_informe(tmp_path / "informe.docx", [
        "Según la persona 1, el notario 1 no intervino. [DNI PERSONA 1] consta.",
        "Anexo [1] y [ANEXO 2] no son etiquetas."]), tabla_expediente)
    assert len(rest.sin_corchetes) == 2 and "persona 1" in rest.sin_corchetes[0]
    assert [f.etiqueta for f in rest.filas] == ["[DNI PERSONA 1]"]


def test_archivos_no_validos(tmp_path, tabla_expediente):
    doc = tmp_path / "antiguo.doc"
    doc.write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(ValueError, match="guárdalo como .docx"):
        analizar_informe(doc, tabla_expediente)
    falso = tmp_path / "falso.docx"
    falso.write_text("hola")
    with pytest.raises(ValueError, match="no es un documento de Word"):
        analizar_informe(falso, tabla_expediente)
    informe = crear_informe(tmp_path / "informe.docx", ["[PERSONA 1]"])
    with pytest.raises(ValueError, match="no puede sustituir al original"):
        restaurar(analizar_informe(informe, tabla_expediente), informe)


def test_restaura_con_datos_unidos_a_mano(tmp_path):
    from generar_fixtures import crear_hoja_cotejo
    escritura = crear_escritura(tmp_path / "e.pdf")
    hoja = crear_hoja_cotejo(tmp_path / "h.pdf", {"comprador": "JUAN PRUEBAS", "nombre": "JUAN PRUEBAS"})
    exp = analizar_expediente([escritura, hoja])
    juan = next(g for g in exp.grupos if "JUAN EJEMPLO PRUEBAS" in g.valores)
    incompleto = next(g for g in exp.grupos if "JUAN PRUEBAS" in g.valores)
    exp.unificar([incompleto, juan], juan)
    anonimizar_expediente(exp, tmp_path / "salida")
    tabla = exportar_csv_expediente(exp, tmp_path / "expediente_correspondencias.csv")
    informe = crear_informe(tmp_path / "informe.docx", [f"{juan.etiqueta} firma."])
    res = restaurar(analizar_informe(informe, tabla), ruta_restaurada_por_defecto(informe))
    assert res.correcto and "Juan Ejemplo Pruebas firma." in texto_docx(res.ruta_salida)
