# -*- mode: python ; coding: utf-8 -*-
# Construcción:  pyinstaller anonimizador.spec  ->  dist/AnonimizadorEscrituras.exe

block_cipher = None

# Módulos de Qt que no usamos: excluirlos reduce mucho el tamaño del .exe.
EXCLUIR_QT = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtDesigner",
    "PySide6.QtHelp", "PySide6.QtUiTools", "PySide6.QtXml", "PySide6.QtSvg",
]

a = Analysis(
    ["src/anonimizador/__main__.py"],
    pathex=["src"],
    datas=[
        ("src/anonimizador/gui/tema.qss", "anonimizador/gui"),
        # Modelo de español del OCR (Tesseract va integrado en PyMuPDF).
        ("src/anonimizador/assets/tessdata/spa.traineddata", "anonimizador/assets/tessdata"),
        # Vocabulario para reconocer si una página escaneada está girada.
        ("src/anonimizador/assets/palabras_es.txt", "anonimizador/assets"),
    ],
    hiddenimports=["anonimizador.gui.ventana_principal", "lxml.etree"],
    excludes=EXCLUIR_QT + ["tkinter", "unittest", "pydoc", "PIL", "numpy"],
    cipher=block_cipher,
    noarchive=False,
)

# Archivos que arrastran los hooks pero la aplicación no necesita (~70 MB).
SOBRAN = ("pymupdf\\layout", "pymupdf/layout", "mupdf-devel", "opengl32sw.dll", "Qt6Quick", "Qt6Qml",
          "Qt6Pdf", "Qt6Network", "Qt6OpenGL", "Qt6VirtualKeyboard", "PySide6\\translations",
          "PySide6/translations", "qtvirtualkeyboard", "Qt6Svg", "qsvg")


def _necesario(entrada):
    return not any(s.lower() in entrada[0].lower() for s in SOBRAN)


a.binaries = [b for b in a.binaries if _necesario(b)]
a.datas = [d for d in a.datas if _necesario(d)]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="AnonimizadorEscrituras",
    icon="src/anonimizador/assets/icono.ico",
    version="version_info.txt",
    console=False,
    upx=False,  # UPX dispara falsos positivos en antivirus corporativos
    debug=False,
    strip=False,
    runtime_tmpdir=None,
)
