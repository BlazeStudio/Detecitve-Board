"""ConnectionItem — нить/стрелка, соединяющая две карточки на доске."""
from __future__ import annotations

import math

from PyQt5.QtCore import Qt, QRectF, QPointF, QLineF
from PyQt5.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics
from PyQt5.QtWidgets import QGraphicsObject, QGraphicsItem, QMenu, QStyle, QGraphicsPathItem

from ..models import ConnectionData
from ..geometry import line_between_rects

DASH_PATTERNS = {
    "solid": Qt.SolidLine,
    "dashed": Qt.DashLine,
    "dotted": Qt.DotLine,
}


class ConnectionItem(QGraphicsObject):
    def __init__(self, data: ConnectionData, card_a, card_b):
        super().__init__()
        self.data = data
        self.card_a = card_a
        self.card_b = card_b
        self.setFlags(QGraphicsItem.ItemIsSelectable)
        self.setZValue(-5)
        self.setAcceptHoverEvents(True)
        self._p1 = QPointF(0, 0)
        self._p2 = QPointF(1, 1)
        self._hover = False
        self.update_path()

    # ------------------------------------------------------------------
    def other_card(self, card):
        return self.card_b if card is self.card_a else self.card_a

    def update_path(self):
        self.prepareGeometryChange()
        rect_a = self.card_a.sceneBoundingRect()
        rect_b = self.card_b.sceneBoundingRect()
        self._p1, self._p2 = line_between_rects(rect_a, rect_b)
        self.update()

    def boundingRect(self) -> QRectF:
        margin = 30
        rect = QRectF(self._p1, self._p2).normalized()
        return rect.adjusted(-margin, -margin, margin, margin)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.moveTo(self._p1)
        path.lineTo(self._p2)
        stroker = QPainterPath()
        stroker.addPath(path)
        from PyQt5.QtGui import QPainterPathStroker
        s = QPainterPathStroker()
        s.setWidth(14)
        return s.createStroke(path)

    # ------------------------------------------------------------------
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing, True)
        is_selected = bool(option.state & QStyle.State_Selected)
        color = QColor(self.data.color)

        pen = QPen(color, self.data.thickness)
        pen.setStyle(DASH_PATTERNS.get(self.data.style, Qt.SolidLine))
        pen.setCapStyle(Qt.RoundCap)
        if is_selected or self._hover:
            glow = QPen(QColor("#f4c542"), self.data.thickness + 4)
            glow.setCapStyle(Qt.RoundCap)
            painter.setPen(glow)
            painter.setOpacity(0.45)
            painter.drawLine(self._p1, self._p2)
            painter.setOpacity(1.0)

        painter.setPen(pen)
        painter.drawLine(self._p1, self._p2)

        if self.data.directional:
            self._draw_arrowhead(painter, color)

        if self.data.label:
            self._draw_label(painter)

    def _draw_arrowhead(self, painter: QPainter, color: QColor):
        line = QLineF(self._p1, self._p2)
        angle = math.atan2(-(self._p2.y() - self._p1.y()), self._p2.x() - self._p1.x())
        size = 11
        p2 = self._p2
        a1 = p2 - QPointF(math.cos(angle - math.pi / 7) * size,
                           -math.sin(angle - math.pi / 7) * size)
        a2 = p2 - QPointF(math.cos(angle + math.pi / 7) * size,
                           -math.sin(angle + math.pi / 7) * size)
        arrow = QPainterPath()
        arrow.moveTo(p2)
        arrow.lineTo(a1)
        arrow.lineTo(a2)
        arrow.closeSubpath()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPath(arrow)

    def _draw_label(self, painter: QPainter):
        mid = QPointF((self._p1.x() + self._p2.x()) / 2, (self._p1.y() + self._p2.y()) / 2)
        font = QFont("Segoe UI", 8, QFont.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text = self.data.label
        w = fm.horizontalAdvance(text) + 12
        h = fm.height() + 6
        rect = QRectF(mid.x() - w / 2, mid.y() - h / 2, w, h)
        path = QPainterPath()
        path.addRoundedRect(rect, 5, 5)
        painter.fillPath(path, QBrush(QColor(251, 243, 227, 235)))
        painter.setPen(QPen(QColor(self.data.color).darker(130), 1))
        painter.drawPath(path)
        painter.setPen(QPen(QColor("#1b1b1b")))
        painter.drawText(rect, Qt.AlignCenter, text)

    # ------------------------------------------------------------------
    def hoverEnterEvent(self, event):
        self._hover = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover = False
        self.update()
        super().hoverLeaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        board = self.scene()
        if board is not None:
            board.edit_connection(self)
        event.accept()

    def contextMenuEvent(self, event):
        board = self.scene()
        if board is None:
            return
        menu = QMenu()
        act_edit = menu.addAction("Редактировать связь…")
        act_dir = menu.addAction("Убрать стрелку" if self.data.directional else "Сделать стрелкой")
        menu.addSeparator()
        act_delete = menu.addAction("Удалить связь")
        chosen = menu.exec_(event.screenPos())
        if chosen == act_edit:
            board.edit_connection(self)
        elif chosen == act_dir:
            board.toggle_connection_direction(self)
        elif chosen == act_delete:
            board.delete_items([self])
