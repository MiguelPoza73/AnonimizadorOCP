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
    assert not [e.valor for e in a.entidades if e.categoria == "personas" and _de_ocr(a, e)]
    for pagina in (3, 4):
        texto = _texto_pagina(leido, pagina)
        assert "[persona" not in texto
    assert "ibandelordenante" in _texto_pagina(leido, 4)  # los rótulos siguen a la vista
    assert "nif/niederechodomiciliofiscal" in _texto_pagina(leido, 3)


def test_notaria_con_restos_una_sola_etiqueta(justificantes):
    a, _, leido = justificantes
    notarias = [e for e in a.entidades if e.etiqueta.startswith("[NOTARÍA")]
    assert len(notarias) == 1 and len(notarias[0].ocurrencias) == 2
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


def test_sello_ilegible_se_tapa_entero():
    """Sello circular que el OCR no sabe leer: la imagen entera se tapa como [SELLO NOTARIO n]."""
    from anonimizador.core.detectores.ocr_paginas import detectar_membrete
    from anonimizador.core.documento import SELLO, Glifo
    glifos = [Glifo(0, 10 + i, 11 + i, 60, 50, False, 10, 60, True) for i in range(len(SELLO))]
    t = TextoDocumento(SELLO + "\n", glifos + [None], 1, membrete=[(0, len(SELLO))])
    h, = detectar_membrete(t)
    assert h.categoria == "notario" and h.etiqueta == "[SELLO NOTARIO {n}]"
    r = t.tramos(h.ini, h.fin)[0].rect
    assert r.x0 <= 10 and r.x1 >= 10 + len(SELLO) and r.y0 <= 10 and r.y1 >= 60
