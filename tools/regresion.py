"""Comparar lo que detecta el Anonimizador entre dos versiones, sin subir documentos.

Pensado para los PDF reales, que nunca deben ir al repositorio. Se guarda una
"instantánea" (qué se anonimiza en cada documento) con la versión de partida y
otra con la versión nueva, y se comparan:

    python tools/regresion.py instantanea <carpeta_o_pdfs...> -o antes.json
    (… cambios en el código …)
    python tools/regresion.py instantanea <carpeta_o_pdfs...> -o despues.json
    python tools/regresion.py comparar antes.json despues.json

La instantánea contiene los datos reales detectados: guárdala fuera del
repositorio y bórrala al terminar.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador.core.analizador import analizar  # noqa: E402
from anonimizador.core.correspondencias import correspondencias  # noqa: E402


def resumen(ruta: Path, ocr: bool = True) -> dict:
    """Qué se anonimiza en un documento: [categoría, texto original, etiqueta, veces, páginas]."""
    a = analizar(ruta, ocr=ocr)
    return {
        "datos": [[c.categoria, c.original, c.etiqueta, c.veces, c.paginas] for c in correspondencias(a)],
        "avisos": a.avisos,
    }


def cobertura(ruta: Path, ocr: bool = True) -> dict:
    """Qué caracteres exactos se tapan en un documento (tramos [inicio, fin) del texto leído).
    No depende de las etiquetas: sirve para comprobar que un cambio de etiquetas no destapa nada."""
    a = analizar(ruta, ocr=ocr)
    tramos: list[list[int]] = []
    for ini, fin, _ in sorted(a.ocurrencias_finales(), key=lambda o: o[0]):
        if tramos and ini <= tramos[-1][1]:
            tramos[-1][1] = max(tramos[-1][1], fin)
        else:
            tramos.append([ini, fin])
    return {"texto": hashlib.sha1(a.texto.texto.encode("utf-8")).hexdigest(), "tapado": tramos}


def _indices(tramos: list[list[int]]) -> set[int]:
    return {i for a, b in tramos for i in range(a, b)}


def comparar_cobertura(antes: dict, despues: dict) -> int:
    """Devuelve cuántos documentos destapan algún carácter (regresiones)."""
    regresiones = 0
    for nombre in sorted(set(antes) | set(despues)):
        if nombre not in antes or nombre not in despues:
            print(f"== {nombre}: solo está en una de las dos instantáneas")
            continue
        a, d = antes[nombre], despues[nombre]
        if a["texto"] != d["texto"]:
            print(f"== {nombre}: el texto leído ha cambiado (OCR distinto): no se puede comparar carácter a carácter")
            continue
        destapados = _indices(a["tapado"]) - _indices(d["tapado"])
        nuevos = _indices(d["tapado"]) - _indices(a["tapado"])
        estado = "REGRESIÓN" if destapados else "ok"
        print(f"== {nombre}: {estado} · {len(destapados)} caracteres destapados · {len(nuevos)} tapados de más")
        regresiones += bool(destapados)
    return regresiones


def a_json(datos: dict) -> str:
    """JSON legible con un dato por línea (las diferencias se ven bien en git)."""
    lineas = ["{"]
    for i, (k, v) in enumerate(datos.items()):
        cuerpo = ",\n".join("  " + json.dumps(d, ensure_ascii=False) for d in v) if isinstance(v, list) else ""
        lineas.append(f" {json.dumps(k, ensure_ascii=False)}: [\n{cuerpo}\n ]" if isinstance(v, list)
                      else f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}")
        lineas[-1] += "," if i < len(datos) - 1 else ""
    return "\n".join(lineas) + "\n}\n"


def instantanea(rutas: list[Path], ocr: bool = True) -> dict:
    pdfs: list[Path] = []
    for r in rutas:
        pdfs += sorted(r.glob("*.pdf")) if r.is_dir() else [r]
    return {p.name: resumen(p, ocr) for p in pdfs}


def comparar(antes: dict, despues: dict) -> int:
    """Imprime las diferencias. Devuelve cuántos documentos cambian."""
    cambios = 0
    for nombre in sorted(set(antes) | set(despues)):
        if nombre not in antes or nombre not in despues:
            print(f"\n== {nombre}: solo está en {'la nueva' if nombre in despues else 'la antigua'}")
            cambios += 1
            continue
        a = {(d[0], d[1]): d for d in antes[nombre]["datos"]}
        b = {(d[0], d[1]): d for d in despues[nombre]["datos"]}
        perdidos = [a[k] for k in a if k not in b]
        nuevos = [b[k] for k in b if k not in a]
        distintos = [(a[k], b[k]) for k in a if k in b and a[k] != b[k]]
        if not (perdidos or nuevos or distintos):
            continue
        cambios += 1
        print(f"\n== {nombre}")
        for d in perdidos:
            print(f"  - YA NO SE DETECTA  {d[0]:18} {d[1]!r}  ({d[2]})")
        for d in nuevos:
            print(f"  + NUEVO             {d[0]:18} {d[1]!r}  ({d[2]})")
        for x, y in distintos:
            print(f"  ~ CAMBIA            {x[0]:18} {x[1]!r}: {x[2]} x{x[3]} → {y[2]} x{y[3]}")
    print(f"\n{cambios} documento(s) con cambios de {len(set(antes) | set(despues))}.")
    return cambios


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    i = sub.add_parser("instantanea")
    i.add_argument("rutas", nargs="+", type=Path)
    i.add_argument("-o", "--salida", type=Path, required=True)
    i.add_argument("--sin-ocr", action="store_true", help="no leer por OCR las páginas escaneadas")
    c = sub.add_parser("comparar")
    c.add_argument("antes", type=Path)
    c.add_argument("despues", type=Path)
    cb = sub.add_parser("cobertura", help="instantánea de los caracteres tapados")
    cb.add_argument("rutas", nargs="+", type=Path)
    cb.add_argument("-o", "--salida", type=Path, required=True)
    cb.add_argument("--sin-ocr", action="store_true")
    cc = sub.add_parser("comparar-cobertura", help="¿se destapa algo respecto a la instantánea anterior?")
    cc.add_argument("antes", type=Path)
    cc.add_argument("despues", type=Path)
    args = ap.parse_args()
    if args.orden == "instantanea":
        datos = instantanea(args.rutas, ocr=not args.sin_ocr)
        args.salida.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(datos)} documento(s) → {args.salida}")
    elif args.orden == "cobertura":
        pdfs: list[Path] = []
        for r in args.rutas:
            pdfs += sorted(r.glob("*.pdf")) if r.is_dir() else [r]
        datos = {p.name: cobertura(p, ocr=not args.sin_ocr) for p in pdfs}
        args.salida.write_text(json.dumps(datos), encoding="utf-8")
        print(f"{len(datos)} documento(s) → {args.salida}")
    else:
        antes = json.loads(args.antes.read_text(encoding="utf-8"))
        despues = json.loads(args.despues.read_text(encoding="utf-8"))
        funcion = comparar_cobertura if args.orden == "comparar-cobertura" else comparar
        sys.exit(1 if funcion(antes, despues) else 0)


if __name__ == "__main__":
    main()
