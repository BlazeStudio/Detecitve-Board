"""CardItem — карточка на доске (подозреваемый, улика, заметка и т.д.)."""
from __future__ import annotations

from PyQt5.QtCore import Qt, QRectF, QPointF, QSizeF
from PyQt5.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont,
    QLinearGradient, QRadialGradient, QPixmap, QCursor, QFontMetrics,
    QImageReader,
)
from PyQt5.QtWidgets import (
    QGraphicsObject, QGraphicsDropShadowEffect, QMenu, QGraphicsItem,
    QStyle,
)

from ..models import CardData, CARD_CATEGORIES

MIN_WIDTH = 150
MIN_HEIGHT = 110
HANDLE_SIZE = 16
PIN_RADIUS = 7


def load_pixmap_autorotate(path: str) -> QPixmap:
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    image = reader.read()
    return QPixmap.fromImage(image)


class CardItem(QGraphicsObject):
    """Карточка доски. Хранит CardData и рисует себя сама."""

    def __init__(self, data: CardData, image_abs_path: str = None):
        super().__init__()
        self.data = data
        self._pixmap: QPixmap = None
        self._resizing = False
        self._resize_start_size = None
        self._resize_start_mouse = None
        self._press_pos = None
        self._connect_hover = False

        self.setFlags(
            QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges
            | QGraphicsItem.ItemIsFocusable
        )
        self.setAcceptHoverEvents(True)
        self.setZValue(data.z)
        self.setPos(data.x, data.y)
        self.setRotation(data.rotation)
        self.setTransformOriginPoint(data.width / 2, data.height / 2)

        self.shadow = QGraphicsDropShadowEffect()
        self.shadow.setBlurRadius(18)
        self.shadow.setOffset(3, 5)
        self.shadow.setColor(QColor(0, 0, 0, 160))
        self.setGraphicsEffect(self.shadow)

        if image_abs_path:
            self.set_image(image_abs_path, register=False)

    # ------------------------------------------------------------------
    # Геометрия
    # ------------------------------------------------------------------
    def boundingRect(self) -> QRectF:
        pad = 10  # запас под булавку и тень
        return QRectF(-pad, -pad, self.data.width + pad * 2, self.data.height + pad * 2)

    def card_rect(self) -> QRectF:
        return QRectF(0, 0, self.data.width, self.data.height)

    def _handle_rect(self) -> QRectF:
        w, h = self.data.width, self.data.height
        return QRectF(w - HANDLE_SIZE, h - HANDLE_SIZE, HANDLE_SIZE, HANDLE_SIZE)

    def set_image(self, abs_path: str, register: bool = True):
        try:
            pm = load_pixmap_autorotate(abs_path)
        except Exception:
            pm = None
        self._pixmap = pm if pm and not pm.isNull() else None

    def clear_image(self):
        self._pixmap = None
        self.data.image_path = None

    def apply_geometry_to_data(self):
        pos = self.pos()
        self.data.x = pos.x()
        self.data.y = pos.y()

    # ------------------------------------------------------------------
    # Отрисовка
    # ------------------------------------------------------------------
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        rect = self.card_rect()
        color = QColor(self.data.effective_color())

        body_path = QPainterPath()
        body_path.addRoundedRect(rect, 6, 6)

        # Бумага/фон карточки
        paper = QColor("#fbf3e3")
        painter.fillPath(body_path, QBrush(paper))

        # Цветная полоса категории сверху
        header_h = 10
        header_rect = QRectF(rect.left(), rect.top(), rect.width(), header_h)
        header_path = QPainterPath()
        header_path.addRoundedRect(rect, 6, 6)
        painter.save()
        painter.setClipRect(header_rect)
        painter.fillPath(header_path, QBrush(color))
        painter.restore()

        # Рамка
        is_selected = bool(option.state & QStyle.State_Selected)
        border_color = QColor("#f4c542") if is_selected else color.darker(130)
        pen = QPen(border_color, 2.4 if is_selected else 1.4)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(body_path)

        content_top = header_h + 6
        content_rect = QRectF(rect.left() + 10, rect.top() + content_top,
                               rect.width() - 20, rect.height() - content_top - 8)

        y_cursor = content_rect.top()

        # Изображение
        if self._pixmap is not None:
            img_h = min(content_rect.height() * 0.55, content_rect.width() * 0.7)
            img_rect = QRectF(content_rect.left(), y_cursor, content_rect.width(), img_h)
            scaled = self._pixmap.scaled(int(img_rect.width()), int(img_rect.height()),
                                          Qt.KeepAspectRatioByExpanding,
                                          Qt.SmoothTransformation)
            painter.save()
            clip_path = QPainterPath()
            clip_path.addRoundedRect(img_rect, 3, 3)
            painter.setClipPath(clip_path)
            sx = (scaled.width() - img_rect.width()) / 2
            sy = (scaled.height() - img_rect.height()) / 2
            painter.drawPixmap(img_rect.topLeft(), scaled, QRectF(sx, sy, img_rect.width(), img_rect.height()))
            painter.restore()
            painter.setPen(QPen(QColor(0, 0, 0, 60), 1))
            painter.drawRoundedRect(img_rect, 3, 3)
            y_cursor += img_h + 6

        # Заголовок
        title_font = QFont("Georgia", 10, QFont.Bold)
        painter.setFont(title_font)
        painter.setPen(QPen(QColor("#1b1b1b")))
        fm = QFontMetrics(title_font)
        title_text = fm.elidedText(self.data.title or "(без названия)", Qt.ElideRight, int(content_rect.width()))
        title_rect = QRectF(content_rect.left(), y_cursor, content_rect.width(), fm.height() + 2)
        painter.drawText(title_rect, Qt.AlignLeft | Qt.AlignVCenter, title_text)
        y_cursor += title_rect.height() + 2

        # Описание
        remaining_h = content_rect.bottom() - y_cursor - 20
        if remaining_h > 10 and self.data.description:
            desc_font = QFont("Segoe UI", 8)
            painter.setFont(desc_font)
            painter.setPen(QPen(QColor("#3a3a3a")))
            desc_rect = QRectF(content_rect.left(), y_cursor, content_rect.width(), remaining_h)
            painter.save()
            painter.setClipRect(desc_rect)
            painter.drawText(desc_rect, Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop, self.data.description)
            painter.restore()

        # Теги
        if self.data.tags:
            tag_font = QFont("Segoe UI", 7)
            painter.setFont(tag_font)
            tag_fm = QFontMetrics(tag_font)
            tx = content_rect.left()
            ty = content_rect.bottom() - 16
            for tag in self.data.tags:
                text = f"#{tag}"
                tw = tag_fm.horizontalAdvance(text) + 10
                if tx + tw > content_rect.right():
                    break
                chip_rect = QRectF(tx, ty, tw, 14)
                chip_path = QPainterPath()
                chip_path.addRoundedRect(chip_rect, 7, 7)
                painter.fillPath(chip_path, QBrush(color.lighter(170)))
                painter.setPen(QPen(color.darker(140)))
                painter.drawText(chip_rect, Qt.AlignCenter, text)
                tx += tw + 4

        # Булавка
        if self.data.pinned:
            self._draw_pin(painter, rect.width() / 2, 0, color)

        # Ручка изменения размера
        if is_selected:
            handle = self._handle_rect()
            painter.setPen(QPen(QColor("#555555"), 1.4))
            for i in range(1, 4):
                off = i * 4
                painter.drawLine(
                    QPointF(handle.right() - off, handle.bottom()),
                    QPointF(handle.right(), handle.bottom() - off),
                )

    def _draw_pin(self, painter: QPainter, cx: float, cy: float, color: QColor):
        painter.save()
        shadow = QRadialGradient(QPointF(cx, cy + 1), PIN_RADIUS + 3)
        shadow.setColorAt(0, QColor(0, 0, 0, 90))
        shadow.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(shadow))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy + 2), PIN_RADIUS + 3, PIN_RADIUS + 3)

        grad = QRadialGradient(QPointF(cx - 2, cy - 2), PIN_RADIUS * 1.6)
        pin_color = QColor("#d64545") if color.name() == "#fbf3e3" else color
        grad.setColorAt(0, pin_color.lighter(170))
        grad.setColorAt(1, pin_color.darker(120))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(pin_color.darker(160), 0.8))
        painter.drawEllipse(QPointF(cx, cy), PIN_RADIUS, PIN_RADIUS)
        painter.restore()

    # ------------------------------------------------------------------
    # Взаимодействие
    # ------------------------------------------------------------------
    def hoverMoveEvent(self, event):
        if self.isSelected() and self._handle_rect().contains(event.pos()):
            self.setCursor(QCursor(Qt.SizeFDiagCursor))
        else:
            self.setCursor(QCursor(Qt.OpenHandCursor))
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isSelected() and self._handle_rect().contains(event.pos()):
            self._resizing = True
            self._resize_start_size = QSizeF(self.data.width, self.data.height)
            self._resize_start_mouse = event.scenePos()
            event.accept()
            return
        self._press_pos = self.pos()
        board = self.scene()
        if board is not None and getattr(board, "connect_mode", False):
            board.connection_click(self)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resizing:
            delta = event.scenePos() - self._resize_start_mouse
            new_w = max(MIN_WIDTH, self._resize_start_size.width() + delta.x())
            new_h = max(MIN_HEIGHT, self._resize_start_size.height() + delta.y())
            self.prepareGeometryChange()
            self.data.width = new_w
            self.data.height = new_h
            self.setTransformOriginPoint(new_w / 2, new_h / 2)
            self.update()
            board = self.scene()
            if board is not None:
                board.update_connections_for(self)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._resizing:
            self._resizing = False
            board = self.scene()
            if board is not None:
                board.card_resized(self, self._resize_start_size,
                                    QSizeF(self.data.width, self.data.height))
                board.mark_dirty()
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if self._press_pos is not None and self._press_pos != self.pos():
            board = self.scene()
            if board is not None:
                board.card_moved(self, self._press_pos, self.pos())
                board.mark_dirty()
        self._press_pos = None

    def mouseDoubleClickEvent(self, event):
        board = self.scene()
        if board is not None:
            board.edit_card(self)
        event.accept()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.scene() is not None:
            board = self.scene()
            if getattr(board, "snap_enabled", False):
                grid = board.grid_size
                x = round(value.x() / grid) * grid
                y = round(value.y() / grid) * grid
                value = QPointF(x, y)
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.apply_geometry_to_data()
            board = self.scene()
            if board is not None:
                board.update_connections_for(self)
        return super().itemChange(change, value)

    def contextMenuEvent(self, event):
        board = self.scene()
        if board is None:
            return
        menu = QMenu()
        act_edit = menu.addAction("Редактировать…")
        act_dup = menu.addAction("Дублировать")
        menu.addSeparator()
        act_connect = menu.addAction("Соединить с…")
        menu.addSeparator()
        act_front = menu.addAction("На передний план")
        act_back = menu.addAction("На задний план")
        menu.addSeparator()
        pin_label = "Открепить булавку" if self.data.pinned else "Прикрепить булавку"
        act_pin = menu.addAction(pin_label)
        menu.addSeparator()
        act_delete = menu.addAction("Удалить")

        chosen = menu.exec_(event.screenPos())
        if chosen == act_edit:
            board.edit_card(self)
        elif chosen == act_dup:
            board.duplicate_card(self)
        elif chosen == act_connect:
            board.start_connection_mode(self)
        elif chosen == act_front:
            board.raise_card(self)
        elif chosen == act_back:
            board.lower_card(self)
        elif chosen == act_pin:
            board.toggle_pin(self)
        elif chosen == act_delete:
            board.delete_items([self])
