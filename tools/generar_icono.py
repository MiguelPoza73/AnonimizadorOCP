"""Genera src/anonimizador/assets/icono.ico a partir del icono dibujado en código."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from PySide6.QtGui import QGuiApplication  # noqa: E402

from anonimizador.gui.iconos import icono_app  # noqa: E402

app = QGuiApplication(sys.argv)
destino = RAIZ / "src" / "anonimizador" / "assets"
destino.mkdir(parents=True, exist_ok=True)
icono_app(256).save(str(destino / "icono.png"))
# Pillow genera un .ico multi-resolución (16…256 px) a partir del PNG.
from PIL import Image  # noqa: E402

Image.open(destino / "icono.png").save(destino / "icono.ico",
                                         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(destino / "icono.ico")
