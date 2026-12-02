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


def main() -> int:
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
