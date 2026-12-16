"""OCR de páginas escaneadas (con documentos ficticios).

La garantía principal: los documentos con texto digital dan exactamente el mismo
resultado con el OCR activado y desactivado. El OCR solo añade las páginas que
antes se quedaban sin anonimizar.
"""
import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.documento import TextoDocumento, plegar
from anonimizador.core.ocr import ocr_disponible
from anonimizador.core.redactor import anonimizar
from conftest import PLANTILLA
from generar_fixtures import crear_escritura, crear_escritura_escaneada, crear_hoja_cotejo

pytestmark = pytest.mark.skipif(not ocr_disponible(), reason="falta el modelo de idioma del OCR")

# Datos de la escritura ficticia que el OCR debe encontrar en la versión escaneada.
ESPERADOS = ["JUAN EJEMPLO PRUEBAS", "MARÍA INVENTADA DE LA SIMULACIÓN", "ALBERTO FICTICIO NOTARIAL",
             "87654321X", "9872023VH5797S0001WX", "Terrassa", "Sabadell"]


def _resumen(a):
    return [(e.categoria, e.valor, e.etiqueta, e.ocurrencias) for e in a.entidades]


@pytest.fixture(scope="module")
def escaneada(tmp_path_factory):
    return crear_escritura_escaneada(tmp_path_factory.mktemp("ocr") / "escaneada.pdf")


@pytest.mark.parametrize("crear", [
    lambda d: crear_escritura(d / "escritura.pdf"),
    lambda d: crear_hoja_cotejo(d / "hoja.pdf"),
    lambda d: PLANTILLA,
], ids=["escritura", "hoja_cotejo", "plantilla"])
def test_documentos_digitales_no_cambian_con_ocr(crear, tmp_path):
    ruta = crear(tmp_path)
    con, sin = analizar(ruta, ocr=True), analizar(ruta, ocr=False)
    assert con.texto.paginas_ocr == []
    assert _resumen(con) == _resumen(sin)
    assert con.avisos == sin.avisos


def test_escritura_escaneada_se_lee_y_anonimiza(escaneada, tmp_path):
    a = analizar(escaneada)
    assert a.texto.paginas_ocr == [1, 2, 3] and a.texto.paginas_sin_texto == []
    assert any("OCR" in av for av in a.avisos)
    valores = " | ".join(plegar(e.valor) for e in a.entidades)
    for dato in ESPERADOS:
        assert plegar(dato) in valores, dato

    r = anonimizar(a, tmp_path / "salida.pdf")
    assert r.correcto, r.pendientes
    # Se vuelve a leer el resultado por OCR: los datos ya no están en la imagen.
    with pymupdf.open(r.ruta_salida) as doc:
        salida = plegar(TextoDocumento.desde_pdf(doc, forzar_ocr={0, 1, 2}).texto)
    for dato in ESPERADOS:
        assert plegar(dato) not in salida, dato
    assert "[persona 1]" in salida and "[notario 1]" in salida  # las etiquetas sí están


def test_escritura_mixta(tmp_path):
    """Solo la página 2 escaneada: las demás se leen como texto digital."""
    a = analizar(crear_escritura_escaneada(tmp_path / "mixta.pdf", paginas={1}))
    assert a.texto.paginas_ocr == [2]
    juan = next(e for e in a.entidades if e.valor == "JUAN EJEMPLO PRUEBAS")
    assert 2 in {p for x, y in juan.ocurrencias for p in a.texto.paginas(x, y)}


def test_sin_ocr_se_avisa_y_no_se_lee(escaneada):
    a = analizar(escaneada, ocr=False)
    assert a.entidades == []
    assert a.texto.paginas_sin_texto == [1, 2, 3]
    assert any("sin OCR" in av for av in a.avisos)


@pytest.fixture(scope="module")
def anexos(tmp_path_factory):
    from generar_fixtures import crear_anexos_escaneados
    ruta = crear_anexos_escaneados(tmp_path_factory.mktemp("anexos") / "anexos.pdf")
    a = analizar(ruta)
    salida = anonimizar(a, ruta.with_name("anexos_anon.pdf"))
    with pymupdf.open(salida.ruta_salida) as doc:
        leido = TextoDocumento.desde_pdf(doc, forzar_ocr={p - 1 for p in a.texto.paginas_ocr}, giros=a.texto.giros)
    return a, salida, leido


def _texto_pagina(t: TextoDocumento, pagina: int) -> str:
    """Texto plegado de una página (desde 1), sin espacios: se comparan datos sin espacios."""
    return plegar("".join(c for c, g in zip(t.texto, t.glifos) if g is not None and g.pagina == pagina - 1))


def _sin_espacios(t: str) -> str:
    return plegar(t).replace(" ", "")


def test_anexos_se_verifican(anexos):
    a, salida, _ = anexos
    assert a.texto.paginas_ocr == [4, 5, 6, 7]
    assert salida.correcto, salida.pendientes


def test_copia_de_documento_de_identidad_se_tapa_entera(anexos):
    a, salida, leido = anexos
    ent = next(e for e in a.entidades if e.pagina_completa is not None)
    assert ent.pagina_completa == 3 and ent.etiqueta == "[COPIA DE DOCUMENTO DE IDENTIDAD 1]"
    with pymupdf.open(salida.ruta_salida) as doc:
        assert doc[3].get_images() == []  # la foto y el escaneo han desaparecido
    assert _sin_espacios("COPIA DE DOCUMENTO DE IDENTIDAD") in _texto_pagina(leido, 4)


def test_ficha_con_rotulos_mal_leidos(anexos):
    _, _, leido = anexos
    pagina = _texto_pagina(leido, 5)
    for dato in ("12345678z", "pruebas", "ejemplo", "ficticio", "inventada", "932111222"):
        assert dato not in pagina, dato
    assert "[persona1]" in pagina and "[notario1]" in pagina  # nombre al revés = PERSONA 1; "Hotario:" = notario


def test_bloque_de_titularidad(anexos):
    a, _, leido = anexos
    pagina = _texto_pagina(leido, 6)
    for dato in ("falso", "prueba", "roberto", "87654321x"):
        assert dato not in pagina, dato
    assert "[persona" in pagina
    # Solo el nombre, como [PERSONA n]; ni etiqueta [TITULAR] ni los rótulos de la tabla.
    assert not any("TITULAR" in e.etiqueta for e in a.entidades)
    assert "apellidosnombre/razonsocial" in pagina


def test_cheque_girado(anexos):
    a, _, leido = anexos
    assert a.texto.giros == {6: 90}
    pagina = _texto_pagina(leido, 7)
    for dato in ("maria", "simulacion", "16/09/2025", "00491234560000420027"):
        assert dato not in pagina, dato
    assert "cienmileuros" in pagina  # el importe se conserva


# ------------------------------------------- justificantes escaneados y membrete del notario
@pytest.fixture(scope="module")
def justificantes(tmp_path_factory):
    from generar_fixtures import crear_justificantes_escaneados
    ruta = crear_justificantes_escaneados(tmp_path_factory.mktemp("just") / "justificantes.pdf")
    a = analizar(ruta)
    salida = anonimizar(a, ruta.with_name("justificantes_anon.pdf"))
    with pymupdf.open(salida.ruta_salida) as doc:
        leido = TextoDocumento.desde_pdf(doc, forzar_ocr={p - 1 for p in a.texto.paginas_ocr}, membrete=True)
    return a, salida, leido


def _de_ocr(a, ent) -> bool:
    return any(g is not None and g.ocr for x, y in ent.ocurrencias for g in a.texto.glifos[x:y])


def test_justificantes_se_verifican(justificantes):
    a, salida, _ = justificantes
    assert a.texto.paginas_ocr == [3, 4]
    assert salida.correcto, salida.pendientes


def test_rotulos_y_otros_datos_no_son_personas(justificantes):
    """«IBAN DEL ORDENANTE», «NIF/NIE Derecho Domicilio fiscal», la notaría, la sociedad y el IBAN
    leídos por OCR no salen como [PERSONA n]."""
    a, _, leido = justificantes
    # La única persona de estas páginas es la titular del Catastro (fila sin encabezado).
    assert [e.valor for e in a.entidades if e.categoria == "personas" and _de_ocr(a, e)] == ["SANCHEZ DE OTERO ROSA"]
    assert "[persona" not in _texto_pagina(leido, 4)
    assert "ibandelordenante" in _texto_pagina(leido, 4)  # los rótulos siguen a la vista
    assert "nif/niederechodomiciliofiscal" in _texto_pagina(leido, 3)


def test_notaria_con_restos_una_sola_etiqueta(justificantes):
    a, _, leido = justificantes
    notarias = [e for e in a.entidades if e.etiqueta.startswith("[NOTARÍA")]
    assert len(notarias) == 1 and len(notarias[0].ocurrencias) >= 2
    assert notarias[0].valor == "NOTARIA 12 DE CIUDADELA"  # sin los restos de la línea (". os del …")
    assert "ciudadela" not in _texto_pagina(leido, 3)
    assert "solopodrautilizarse" in _texto_pagina(leido, 3)


def test_sociedad_mal_leida_una_sola_etiqueta(justificantes):
    """"TRANSPORTES GALAICOS $ L", "S L" separado, "Z … SL '" y "Titulares: …": una sola sociedad."""
    a, _, leido = justificantes
    soc = [e for e in a.entidades if e.categoria == "sociedades" and "galaicos" in plegar(e.valor)]
    assert len(soc) == 1 and len(soc[0].ocurrencias) >= 4
    for pagina in (3, 4):
        assert "galaicos" not in _texto_pagina(leido, pagina)


def test_iban_mal_leido(justificantes):
    from generar_fixtures import IBAN_ORDENANTE
    a, _, leido = justificantes
    iban = [e for e in a.entidades if e.categoria == "bancarios" and IBAN_ORDENANTE[4:12] in e.valor.replace(" ", "")]
    assert len(iban) == 1
    # También la lectura en minúsculas con espacios y basura detrás ("Es91 … p").
    assert any(a.texto.texto[x:y].startswith("Es") for x, y in iban[0].ocurrencias)
    assert IBAN_ORDENANTE[4:12].lower() not in _texto_pagina(leido, 4).replace(" ", "")


def test_membrete_del_notario(justificantes):
    """Recuadro del notario (imagen) en la cabecera de la primera página: nombre, dirección,
    teléfono y web se tapan; la palabra «NOTARIO» se queda."""
    a, _, leido = justificantes
    assert [a.texto.texto[x:y] for x, y in a.texto.membrete][0] == "ALBERTO FICTICIO NOTARIAL"
    notario = next(e for e in a.entidades if e.categoria == "notario" and e.valor == "ALBERTO FICTICIO NOTARIAL")
    assert any(x < a.texto.membrete[0][1] for x, _ in notario.ocurrencias)  # misma etiqueta que en el texto
    etiquetas = {e.etiqueta.split()[0] for e in a.entidades
                 if any(x < a.texto.membrete[-1][1] for x, _ in e.ocurrencias)}
    assert {"[NOTARIO", "[DIRECCIÓN", "[TELÉFONO", "[WEB"} <= etiquetas
    cabecera = plegar(" ".join(leido.texto[x:y] for x, y in leido.membrete))
    for dato in ("ficticio", "inventada", "93 111", "08099", "ciudadela", "notariaficticia"):
        assert dato not in cabecera, dato
    assert "notario" in cabecera


def test_sello_de_la_izquierda_no_es_el_membrete(justificantes):
    """Solo el recuadro de arriba a la derecha es el membrete: el sello de la izquierda no se lee."""
    a, _, _ = justificantes
    membrete = " ".join(a.texto.texto[x:y] for x, y in a.texto.membrete)
    assert "SELLO" not in membrete and "PRUEBA" not in membrete
    assert not any("SELLO" in e.etiqueta for e in a.entidades)


def test_otros_datos_del_justificante_no_son_personas(justificantes):
    """Banco con su oficina → sociedad; «NOTPROVIDED», importes y rótulos → sin etiqueta."""
    a, _, leido = justificantes
    banco = [e for e in a.entidades if e.categoria == "sociedades" and "imaginario" in plegar(e.clave or "")]
    assert len(banco) == 1 and len(banco[0].ocurrencias) == 2  # con forma jurídica y con la oficina
    pagina = _texto_pagina(leido, 4)
    for queda in ("notprovided", "13,00eur", "referenciadelordenante", "totalgastosordenante"):
        assert queda in pagina, queda
    assert "imaginario" not in pagina


def test_notaria_partida_en_dos_lineas(justificantes):
    a, _, leido = justificantes
    notaria, = [e for e in a.entidades if e.etiqueta.startswith("[NOTARÍA")]
    assert len(notaria.ocurrencias) == 4  # las dos de siempre y las dos mitades de "NOTARIA / 12DECIUDADELA"
    assert "12deciudadela" not in _texto_pagina(leido, 3)
    assert "finalidad:" in _texto_pagina(leido, 3)


def test_fila_de_titulares_sin_encabezado(justificantes):
    a, _, leido = justificantes
    pagina = _texto_pagina(leido, 3)
    for dato in ("sanchez", "otero", "x1234567l", "imaginada", "07999"):
        assert dato not in pagina, dato
    persona = next(e for e in a.entidades if e.categoria == "personas" and "ROSA" in e.valor)
    assert persona.valor == "SANCHEZ DE OTERO ROSA"


def test_membrete_en_texto_digital(tmp_path):
    """Recuadro del notario escrito como texto (no imagen) arriba a la derecha de la primera página."""
    ruta = crear_escritura(tmp_path / "base.pdf", repeticiones=1, y_inicio=170)
    with pymupdf.open(ruta) as doc:
        for k, t in enumerate(["ALBERTO FICTICIO NOTARIAL", "NOTARIO", "Calle Inventada 12, 3",
                               "08099 CIUDADELA", "Tel: 93 111 22 33", "notaria@notariaficticia.com", "COPIA SIMPLE"]):
            doc[0].insert_text((380, 40 + 14 * k), t, fontname="helv", fontsize=9)
        doc.save(tmp_path / "membrete.pdf")
    a = analizar(tmp_path / "membrete.pdf", ocr=False)
    assert len(a.texto.membrete) == 7
    tapado = {a.texto.texto[x:y]: e.etiqueta for x, y, e in a.ocurrencias_finales() if x < a.texto.membrete[-1][1]}
    assert tapado["Calle Inventada 12, 3"].startswith("[DIRECCIÓN") and tapado["08099 CIUDADELA"].startswith("[DIRECCIÓN")
    assert tapado["notaria@notariaficticia.com"].startswith("[EMAIL")
    assert tapado["ALBERTO FICTICIO NOTARIAL"] == next(e.etiqueta for e in a.entidades if e.categoria == "notario")
    assert not any("NOTARIO" == k or "COPIA" in k for k in tapado)  # «NOTARIO» y «COPIA SIMPLE» se quedan
