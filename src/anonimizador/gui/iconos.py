"""Iconos dibujados por código: no dependen de archivos externos y escalan bien."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

AZUL_OSCURO = QColor("#1F3B5C")
AZUL = QColor("#2F6DB5")
AZUL_CLARO = QColor("#4A8FD9")


def _lienzo(tam: int) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 100, tam / 100)
    return pm, p


def _documento(p: QPainter, x: float, y: float, w: float, h: float, borde: QColor, relleno: QColor) -> None:
    doblez = w * 0.28
    ruta = QPainterPath()
    ruta.moveTo(x, y)
    ruta.lineTo(x + w - doblez, y)
    ruta.lineTo(x + w, y + doblez)
    ruta.lineTo(x + w, y + h)
    ruta.lineTo(x, y + h)
    ruta.closeSubpath()
    p.setPen(QPen(borde, 3))
    p.setBrush(relleno)
    p.drawPath(ruta)
    esquina = QPainterPath()
    esquina.moveTo(x + w - doblez, y)
    esquina.lineTo(x + w - doblez, y + doblez)
    esquina.lineTo(x + w, y + doblez)
    p.drawPath(esquina)


def icono_app(tam: int = 256) -> QPixmap:
    pm, p = _lienzo(tam)
    grad = QLinearGradient(0, 0, 100, 100)
    grad.setColorAt(0, QColor("#2A5585"))
    grad.setColorAt(1, AZUL_OSCURO)
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(QRectF(4, 4, 92, 92), 20, 20)
    _documento(p, 24, 16, 46, 62, QColor("#FFFFFF"), QColor("#FFFFFF"))
    # Líneas de texto: unas visibles y otras "tachadas" (anonimizadas).
    p.setPen(Qt.NoPen)
    for i, (ancho, oculto) in enumerate([(26, False), (32, True), (20, False), (30, True), (24, False)]):
        p.setBrush(AZUL if oculto else QColor("#9DB6D3"))
        alto = 6 if oculto else 3.5
        p.drawRoundedRect(QRectF(31, 34 + i * 8 - alto / 2, ancho, alto), 1.5, 1.5)
    # Escudo.
    escudo = QPainterPath()
    escudo.moveTo(70, 52)
    escudo.cubicTo(78, 56, 84, 55, 88, 54)
    escudo.lineTo(88, 70)
    escudo.cubicTo(88, 80, 80, 86, 70, 90)
    escudo.cubicTo(60, 86, 52, 80, 52, 70)
    escudo.lineTo(52, 54)
    escudo.cubicTo(56, 55, 62, 56, 70, 52)
    p.setPen(QPen(QColor("#FFFFFF"), 3))
    p.setBrush(AZUL_CLARO)
    p.drawPath(escudo)
    p.setPen(QPen(QColor("#FFFFFF"), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(62, 70), QPointF(68, 76), QPointF(79, 63)])
    p.end()
    return pm


def icono_pdf(tam: int = 96) -> QPixmap:
    pm, p = _lienzo(tam)
    _documento(p, 22, 8, 56, 76, AZUL, QColor("#FFFFFF"))
    p.setPen(Qt.NoPen)
    p.setBrush(AZUL)
    p.drawRoundedRect(QRectF(14, 52, 46, 22), 4, 4)
    p.setPen(QColor("#FFFFFF"))
    f = p.font()
    f.setPixelSize(14)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(14, 52, 46, 22), Qt.AlignCenter, "PDF")
    p.end()
    return pm


WORD = QColor("#2B579A")
VERDE = QColor("#2E9B5A")


def icono_tipo(texto: str, color: QColor, tam: int = 80, lineas: str = "") -> QPixmap:
    """Documento con su tipo en una banda (DOCX, CSV, PDF) y, dentro, líneas de texto:
    "etiquetas" (con bloques de etiqueta), "datos" (restaurados, en verde) o "tabla"."""
    pm, p = _lienzo(tam)
    _documento(p, 22, 8, 56, 76, color, QColor("#FFFFFF"))
    p.setPen(Qt.NoPen)
    if lineas in ("etiquetas", "datos"):
        resalte = AZUL if lineas == "etiquetas" else QColor("#7CC79A")
        for i, (ancho, dato) in enumerate([(30, False), (18, True), (34, False), (22, True)]):
            p.setBrush(resalte if dato else QColor("#B7C8DC"))
            p.drawRoundedRect(QRectF(30, 22 + i * 7, ancho, 4 if dato else 3), 1.2, 1.2)
    elif lineas == "tabla":
        p.setPen(QPen(QColor("#B7C8DC"), 1.6))
        for i in range(4):
            p.drawLine(QPointF(30, 22 + i * 7), QPointF(66, 22 + i * 7))
        p.drawLine(QPointF(44, 20), QPointF(44, 43))
        p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(10, 52, 56, 22), 4, 4)
    p.setPen(QColor("#FFFFFF"))
    f = p.font()
    f.setPixelSize(13 if len(texto) > 3 else 14)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(10, 52, 56, 22), Qt.AlignCenter, texto)
    p.end()
    return pm


def icono_flecha(tam: int = 34) -> QPixmap:
    pm, p = _lienzo(tam)
    p.setPen(QPen(QColor("#7F9CC0"), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawLine(QPointF(18, 50), QPointF(78, 50))
    p.drawPolyline([QPointF(58, 30), QPointF(80, 50), QPointF(58, 70)])
    p.end()
    return pm


def icono_ok(tam: int = 96, color: QColor = QColor("#2E9B5A")) -> QPixmap:
    pm, p = _lienzo(tam)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QRectF(6, 6, 88, 88))
    p.setPen(QPen(QColor("#FFFFFF"), 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(30, 52), QPointF(44, 66), QPointF(71, 37)])
    p.end()
    return pm


def icono_alerta(tam: int = 96) -> QPixmap:
    pm, p = _lienzo(tam)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#D08A00"))
    p.drawEllipse(QRectF(6, 6, 88, 88))
    p.setPen(QPen(QColor("#FFFFFF"), 9, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(50, 26), QPointF(50, 56))
    p.drawPoint(QPointF(50, 73))
    p.end()
    return pm


def qicon_app() -> QIcon:
    icono = QIcon()
    for t in (16, 24, 32, 48, 64, 128, 256):
        icono.addPixmap(icono_app(t))
    return icono
