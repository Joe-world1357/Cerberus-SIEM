"""Line icons drawn with QPainter, matching the Figma icon set.

The application ships no binary icon assets in Phase 1. Icons are rendered from simple
vector paths at two device pixels per logical pixel so they stay crisp on HiDPI screens.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from .tokens import Theme


def _draw(name: str, painter: QPainter) -> None:
    if name == "dashboard":
        for x, y in ((2.0, 2.0), (9.0, 2.0), (2.0, 9.0), (9.0, 9.0)):
            painter.drawRoundedRect(QRectF(x, y, 5.0, 5.0), 1.0, 1.0)
    elif name == "log":
        painter.drawPolyline(
            [QPointF(3.0, 4.0), QPointF(6.0, 8.0), QPointF(3.0, 12.0)]
        )
        painter.drawLine(QPointF(9.0, 12.0), QPointF(13.0, 12.0))
    elif name == "scanner":
        path = QPainterPath(QPointF(8.0, 1.6))
        path.lineTo(13.8, 4.0)
        path.lineTo(12.9, 10.3)
        path.lineTo(8.0, 14.4)
        path.lineTo(3.1, 10.3)
        path.lineTo(2.2, 4.0)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawPolyline(
            [QPointF(5.5, 8.0), QPointF(7.3, 9.8), QPointF(10.6, 6.3)]
        )
    elif name == "alerts":
        path = QPainterPath(QPointF(4.2, 11.0))
        path.lineTo(4.2, 7.2)
        path.cubicTo(4.2, 4.6, 5.7, 2.6, 8.0, 2.6)
        path.cubicTo(10.3, 2.6, 11.8, 4.6, 11.8, 7.2)
        path.lineTo(11.8, 11.0)
        painter.drawPath(path)
        painter.drawLine(QPointF(3.0, 11.0), QPointF(13.0, 11.0))
        painter.drawArc(QRectF(6.3, 11.4, 3.4, 2.6), 200 * 16, 140 * 16)
    elif name == "investigation":
        painter.drawEllipse(QRectF(2.8, 2.8, 8.2, 8.2))
        painter.drawLine(QPointF(10.4, 10.4), QPointF(13.6, 13.6))
    elif name == "activity":
        painter.drawPolyline(
            [
                QPointF(1.8, 8.8),
                QPointF(4.2, 8.8),
                QPointF(6.0, 4.2),
                QPointF(9.0, 12.0),
                QPointF(11.0, 6.8),
                QPointF(14.2, 6.8),
            ]
        )
    elif name == "quarantine":
        painter.drawRoundedRect(QRectF(3.4, 7.0, 9.2, 7.0), 1.2, 1.2)
        path = QPainterPath(QPointF(5.2, 7.0))
        path.lineTo(5.2, 5.0)
        path.cubicTo(5.2, 2.6, 10.8, 2.6, 10.8, 5.0)
        path.lineTo(10.8, 7.0)
        painter.drawPath(path)
        painter.drawEllipse(QRectF(7.3, 9.6, 1.4, 1.4))
    elif name == "reports":
        painter.drawRoundedRect(QRectF(3.4, 1.8, 9.2, 12.4), 1.2, 1.2)
        painter.drawLine(QPointF(5.6, 5.2), QPointF(10.4, 5.2))
        painter.drawLine(QPointF(5.6, 8.0), QPointF(10.4, 8.0))
        painter.drawLine(QPointF(5.6, 10.8), QPointF(8.8, 10.8))
    elif name == "settings":
        painter.drawEllipse(QRectF(5.6, 5.6, 4.8, 4.8))
        for sx, sy, ex, ey in (
            (8.0, 1.4, 8.0, 3.4),
            (8.0, 12.6, 8.0, 14.6),
            (1.4, 8.0, 3.4, 8.0),
            (12.6, 8.0, 14.6, 8.0),
            (3.3, 3.3, 4.7, 4.7),
            (11.3, 11.3, 12.7, 12.7),
            (12.7, 3.3, 11.3, 4.7),
            (4.7, 11.3, 3.3, 12.7),
        ):
            painter.drawLine(QPointF(sx, sy), QPointF(ex, ey))
    elif name == "refresh":
        painter.drawArc(QRectF(2.6, 2.6, 10.8, 10.8), 40 * 16, 290 * 16)
        painter.drawPolyline(
            [QPointF(10.8, 1.8), QPointF(13.4, 4.0), QPointF(10.6, 5.4)]
        )
    elif name == "plus":
        painter.drawLine(QPointF(8.0, 2.6), QPointF(8.0, 13.4))
        painter.drawLine(QPointF(2.6, 8.0), QPointF(13.4, 8.0))
    elif name == "filter":
        painter.drawPolyline(
            [
                QPointF(2.0, 3.2),
                QPointF(14.0, 3.2),
                QPointF(9.4, 8.4),
                QPointF(9.4, 13.2),
                QPointF(6.6, 11.6),
                QPointF(6.6, 8.4),
                QPointF(2.0, 3.2),
            ]
        )
    elif name == "export":
        painter.drawPolyline(
            [QPointF(8.0, 1.8), QPointF(8.0, 9.4), QPointF(5.0, 6.6)]
        )
        painter.drawPolyline(
            [QPointF(8.0, 9.4), QPointF(11.0, 6.6)]
        )
        painter.drawPolyline(
            [
                QPointF(2.4, 10.4),
                QPointF(2.4, 13.2),
                QPointF(13.6, 13.2),
                QPointF(13.6, 10.4),
            ]
        )
    elif name == "copy":
        painter.drawRoundedRect(QRectF(5.0, 5.0, 8.0, 9.0), 1.0, 1.0)
        painter.drawPolyline(
            [
                QPointF(10.4, 5.0),
                QPointF(10.4, 2.2),
                QPointF(2.4, 2.2),
                QPointF(2.4, 10.2),
                QPointF(5.0, 10.2),
            ]
        )
    elif name == "trash":
        painter.drawLine(QPointF(2.6, 4.2), QPointF(13.4, 4.2))
        painter.drawPolyline(
            [
                QPointF(5.0, 4.2),
                QPointF(5.6, 2.4),
                QPointF(10.4, 2.4),
                QPointF(11.0, 4.2),
            ]
        )
        painter.drawPolyline(
            [
                QPointF(4.0, 4.2),
                QPointF(4.8, 13.4),
                QPointF(11.2, 13.4),
                QPointF(12.0, 4.2),
            ]
        )
        painter.drawLine(QPointF(6.6, 6.4), QPointF(6.9, 11.2))
        painter.drawLine(QPointF(9.4, 6.4), QPointF(9.1, 11.2))
    elif name == "chevron":
        painter.drawPolyline(
            [QPointF(5.4, 3.4), QPointF(10.2, 8.0), QPointF(5.4, 12.6)]
        )
    elif name == "alert":
        path = QPainterPath(QPointF(8.0, 1.8))
        path.lineTo(14.4, 13.4)
        path.lineTo(1.6, 13.4)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(8.0, 5.6), QPointF(8.0, 9.4))
        painter.drawEllipse(QRectF(7.4, 10.8, 1.2, 1.2))
    elif name == "clock":
        painter.drawEllipse(QRectF(2.2, 2.2, 11.6, 11.6))
        painter.drawPolyline(
            [QPointF(8.0, 4.6), QPointF(8.0, 8.0), QPointF(10.6, 9.4)]
        )
    elif name == "database":
        painter.drawEllipse(QRectF(2.6, 2.0, 10.8, 3.4))
        painter.drawLine(QPointF(2.6, 3.7), QPointF(2.6, 12.3))
        painter.drawLine(QPointF(13.4, 3.7), QPointF(13.4, 12.3))
        painter.drawArc(QRectF(2.6, 8.0, 10.8, 3.4), 180 * 16, 180 * 16)
        painter.drawArc(QRectF(2.6, 10.6, 10.8, 3.4), 180 * 16, 180 * 16)
    else:
        painter.drawEllipse(QRectF(4.0, 4.0, 8.0, 8.0))


def make_icon(name: str, color: str, size: int = 16) -> QIcon:
    """Render a named line icon in a single color."""
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(color))
        pen.setWidthF(1.35)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.scale(size / 16.0, size / 16.0)
        _draw(name, painter)
    finally:
        painter.end()
    return QIcon(pixmap)


def make_themed_icon(name: str, theme: Theme, size: int = 16) -> QIcon:
    return make_icon(name, theme.text_muted, size)


def make_nav_icon(name: str, theme: Theme, size: int = 16) -> QIcon:
    """Return an icon that turns white while its navigation item is selected."""
    muted = make_icon(name, theme.sidebar_muted, size).pixmap(size, size)
    active = make_icon(name, "#ffffff", size).pixmap(size, size)
    icon = QIcon()
    icon.addPixmap(muted, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(active, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(active, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(muted, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(muted, QIcon.Mode.Disabled, QIcon.State.Off)
    return icon
