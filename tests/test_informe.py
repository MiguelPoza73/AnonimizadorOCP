"""Informes del OCP («Comunicación de operativa»): tablas, notarios, sociedades, expedientes y lugares."""
import pymupdf
import pytest

from anonimizador.core.analizador import analizar
from anonimizador.core.documento import plegar
from anonimizador.core.expediente import analizar_expediente
from anonimizador.core.redactor import anonimizar
from generar_fixtures import INFORME_OCP as D, crear_informe_ocp

# Datos que no pueden quedar a la vista en el PDF anonimizado.
SENSIBLES = [
    D["notario1"], D["notario2"], "Supuesta", "Notario_Alberto", "Ficticio Notarial", "LUCÍA", "Lucía",
    "Ejemplo", "PRUEBAS", "MARCOS", "Marcos", "FICTICIO", "INVENTADO", "Inventado", "HUGO", "SIMULADO",
    "ACME", "Acme", "Tomás", "Falsete", "ZETA BANK", "EUROPE", D["dni1"], D["dni2"], D["dni3"],
    D["dni_n1"], D["dni_n2"], D["pasaporte"], D["expediente"], D["relacionado"], D["sepblac"],
    D["referencia"], D["asunto"], "acme-ficticia", "Luxemburgo", "Barbados", "Frankfurt", "Alemania",
    "Comunidad de Madrid", "Alcalá, 48", "28014", "22-02-1980", "3 de marzo de 2023",
]
# Rótulos, normas e instituciones: deben seguir legibles.
SE_QUEDAN = ["Titular Real", "Representante", "Policía Nacional", "Banco de España", "SEPBLAC",
             "Ley 10/2010", "RD 304/2014", "HFP/115/2023", "Consejo General del Notariado",
             "COMUNICACIÓN DE OPERATIVA", "PRÉSTAMO O CRÉDITO PERSONAL", "Deudor/acreditado", "Acreedor"]


@pytest.fixture(scope="module")
def informe(tmp_path_factory):
    ruta = crear_informe_ocp(tmp_path_factory.mktemp("inf") / "informe.pdf")
    a = analizar(ruta, ocr=False)
    r = anonimizar(a, ruta.with_name("informe_anonimizado.pdf"))
    with pymupdf.open(r.ruta_salida) as doc:
        salida = "\n".join(p.get_text() for p in doc)
    return a, r, salida


def test_se_reconoce_como_informe(informe, escritura_ficticia):
    assert informe[0].informe
    assert not analizar(escritura_ficticia, ocr=False).informe


def test_no_queda_ningun_dato(informe):
    _, r, salida = informe
    assert r.correcto
    plano = plegar(" ".join(salida.split()))
    quedan = [s for s in SENSIBLES if plegar(s) in plano]
    assert quedan == []


def test_rotulos_normas_e_instituciones_siguen(informe):
    _, _, salida = informe
    plano = " ".join(salida.split())
    assert [s for s in SE_QUEDAN if s not in plano] == []


def _etiqueta(a, valor):
    return next(e.etiqueta for e in a.entidades if plegar(e.valor) == plegar(valor))


def _etiqueta_en(a, texto):
    i = a.texto.texto.index(texto)
    return next(e.etiqueta for x, y, e in a.ocurrencias_finales() if x <= i < y)


def test_formas_de_un_mismo_nombre_comparten_etiqueta(informe):
    a = informe[0]
    lucia = _etiqueta(a, "LUCÍA EJEMPLO PRUEBAS")
    assert lucia.startswith("[PERSONA")
    # En el resumen, en la tabla de documentos partida en dos líneas, y el apellido suelto.
    for texto in ("Lucía Ejemplo Pruebas", "Lucía Ejemplo es", "Ejemplo ha usado", "PRUEBAS ( "):
        assert _etiqueta_en(a, texto) == lucia, texto
    # Nombre partido en dos líneas de la misma celda.
    assert _etiqueta_en(a, "INVENTADO SIMULADO") == _etiqueta(a, "MARCOS FICTICIO INVENTADO")
    assert _etiqueta_en(a, "SIMULADO CASO") == _etiqueta(a, "HUGO SIMULADO CASO")
    assert _etiqueta_en(a, "Falsete") == _etiqueta(a, "Tomás Prueba Falsete")
    # La sociedad en mayúsculas y en el texto con otra forma de escribirla.
    assert _etiqueta_en(a, "Acme Ficticia") == _etiqueta(a, "ACME FICTICIA HOLDINGS LTD")


def test_notarios(informe):
    a = informe[0]
    n2 = _etiqueta(a, D["notario2"])
    assert n2.startswith("[NOTARIO")
    assert _etiqueta_en(a, "Inventada Prueba)") == n2  # partido por el guion a final de línea
    assert _etiqueta_en(a, "Rosa Supuesta-Inventada Prueba de Madrid") == n2
    n1 = _etiqueta(a, D["notario1"])
    assert _etiqueta_en(a, "Ficticio Notarial.txt") == n1  # nombre del archivo, centrado y partido


def test_categorias_nuevas(informe):
    a = informe[0]
    cat = {e.valor: (e.categoria, e.etiqueta) for e in a.entidades}
    assert cat[D["expediente"]][1].startswith("[EXPEDIENTE")
    assert cat[D["referencia"]][1].startswith("[REFERENCIA")
    assert cat["Luxemburgo"][0] == "lugares"
    assert cat[D["pasaporte"]][1].startswith("[PASAPORTE")
    assert cat["22-02-1980"][0] == "fechas"  # en un informe, la de nacimiento también se tapa


def test_titular_real_no_es_una_persona(informe):
    assert not any("titular" in plegar(e.valor) for e in informe[0].entidades)


def test_categorias_desmarcadas(tmp_path):
    ruta = crear_informe_ocp(tmp_path / "informe.pdf")
    a = analizar(ruta, categorias={"personas", "notario"}, ocr=False)
    assert {e.categoria for e in a.entidades} <= {"personas", "notario"}


def test_codigo_de_documento_en_un_expediente(tmp_path, escritura_ficticia):
    ruta = crear_informe_ocp(tmp_path / "informe.pdf")
    exp = analizar_expediente([escritura_ficticia, ruta])
    assert exp.codigos == ["E1", "I1"]


def test_sociedad_entre_comillas(tmp_path):
    """Sociedad citada entre comillas en el resumen del informe y, en otra línea, sin ellas."""
    ruta = crear_informe_ocp(tmp_path / "informe.pdf")
    with pymupdf.open(ruta) as doc:
        p = doc[1]
        p.insert_font(fontname="F0", fontbuffer=pymupdf.Font("cjk").buffer)
        for k, t in enumerate(["Préstamo garantizado por “Inversiones de la Ribera del Sur” S.L. y por",
                               "«Gestora del Valle, S.L.»; los fondos llegan a INVERSIONES DE LA RIBERA DEL SUR SL"]):
            p.insert_text((40, 700 + 12 * k), t, fontname="F0", fontsize=8)
        doc.save(tmp_path / "informe_comillas.pdf")
    a = analizar(tmp_path / "informe_comillas.pdf", ocr=False)
    assert a.informe
    r = anonimizar(a, tmp_path / "informe_comillas_anon.pdf")
    with pymupdf.open(r.ruta_salida) as doc:
        salida = doc[1].get_text()
    for dato in ("Inversiones", "INVERSIONES", "Ribera", "RIBERA", "Gestora", "Valle"):
        assert dato not in salida, dato
    ribera = [e for e in a.entidades if e.categoria == "sociedades" and e.clave == "inversiones de la ribera del sur"]
    assert len(ribera) == 1 and len(ribera[0].ocurrencias) == 2
