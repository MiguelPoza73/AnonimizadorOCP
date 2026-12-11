"""Punto de entrada: `python -m anonimizador` o el ejecutable."""
from __future__ import annotations

import sys
from pathlib import Path


def _recurso(nombre: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    candidato = base / "anonimizador" / "gui" / nombre
    return candidato if candidato.exists() else Path(__file__).resolve().parent / "gui" / nombre


def _modo_sin_interfaz(args: list[str]) -> int:
    """AnonimizadorEscrituras.exe --anonimizar entrada.pdf [salida.pdf] [--sin-ocr]
    Código de salida: 0 correcto, 1 error, 2 datos pendientes tras la verificación."""
    from anonimizador.core.analizador import analizar
    from anonimizador.core.redactor import anonimizar

    try:
        ocr = "--sin-ocr" not in args
        args = [a for a in args if not a.startswith("--")]
        analisis = analizar(args[0], ocr=ocr)
        r = anonimizar(analisis, args[1] if len(args) > 1 else None)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"{r.ruta_salida} · {r.sustituciones} sustituciones · "
          f"{'verificación OK' if r.correcto else 'PENDIENTES: ' + '; '.join(r.pendientes)}")
    for aviso in r.avisos:
        print(f"AVISO: {aviso}")
    return 0 if r.correcto else 2


def _modo_expediente(args: list[str]) -> int:
    """AnonimizadorEscrituras.exe --expediente a.pdf b.pdf … --carpeta salida [--sin-ocr]
    Anonimiza varios documentos de una operación con etiquetas comunes; en la carpeta deja un
    PDF anonimizado por documento y expediente_correspondencias.csv.
    Código de salida: 0 correcto, 1 error, 2 datos pendientes tras la verificación."""
    from pathlib import Path

    from anonimizador.core.expediente import analizar_expediente, anonimizar_expediente, exportar_csv_expediente

    try:
        ocr = "--sin-ocr" not in args
        carpeta = Path(args[args.index("--carpeta") + 1]) if "--carpeta" in args else None
        pdfs = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] != "--carpeta")]
        exp = analizar_expediente(pdfs, ocr=ocr)
        carpeta = carpeta or Path(pdfs[0]).parent
        carpeta.mkdir(parents=True, exist_ok=True)
        resultados = anonimizar_expediente(exp, carpeta)
        csv = exportar_csv_expediente(exp, carpeta / "expediente_correspondencias.csv")
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    for r in resultados:
        print(f"{r.ruta_salida} · {r.sustituciones} sustituciones · "
              f"{'verificación OK' if r.correcto else 'PENDIENTES: ' + '; '.join(r.pendientes)}")
    for s in exp.sugerencias:
        print(f"POSIBLE COINCIDENCIA ({s.motivo}): {s.a.etiqueta} «{s.a.valor}» / {s.b.etiqueta} «{s.b.valor}»")
    print(f"Tabla de consulta: {csv}")
    return 0 if all(r.correcto for r in resultados) else 2


def _modo_restaurar(args: list[str]) -> int:
    """AnonimizadorEscrituras.exe --restaurar informe.docx tabla.csv [salida.docx] [--sin-resaltar]
    Sustituye las etiquetas del informe por los datos reales de la tabla de consulta.
    Código de salida: 0 correcto, 1 error, 2 etiquetas pendientes tras la verificación."""
    from pathlib import Path

    from anonimizador.core.restaurador import analizar_informe, restaurar, ruta_restaurada_por_defecto

    try:
        posicionales = [a for a in args if not a.startswith("--")]
        informe, tabla = Path(posicionales[0]), Path(posicionales[1])
        salida = Path(posicionales[2]) if len(posicionales) > 2 else ruta_restaurada_por_defecto(informe)
        rest = analizar_informe(informe, tabla)
        res = restaurar(rest, salida, resaltar="--sin-resaltar" not in args)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    for f in rest.conocidas:
        print(f"{f.etiqueta} -> {f.sustituto} ({f.veces})")
    for aviso in rest.avisos:
        print(f"AVISO: {aviso}")
    print(f"{res.ruta_salida} · {res.sustituciones} sustituciones · "
          f"{'verificación OK' if res.correcto else 'PENDIENTES: ' + ', '.join(res.pendientes)}")
    return 0 if res.correcto else 2


def main() -> int:
    if len(sys.argv) >= 4 and sys.argv[1] == "--restaurar":
        return _modo_restaurar(sys.argv[2:])
    if len(sys.argv) >= 3 and sys.argv[1] == "--expediente":
        return _modo_expediente(sys.argv[2:])
    if len(sys.argv) >= 3 and sys.argv[1] == "--anonimizar":
        return _modo_sin_interfaz(sys.argv[2:])

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    if sys.platform == "win32":
        try:  # icono propio en la barra de tareas
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Empresa.AnonimizadorEscrituras")
        except Exception:  # noqa: BLE001
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Anonimizador de Escrituras")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(_recurso("tema.qss").read_text(encoding="utf-8"))

    from anonimizador.gui.ventana_principal import VentanaPrincipal
    ventana = VentanaPrincipal()
    ventana.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
