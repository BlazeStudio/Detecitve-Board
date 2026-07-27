"""BoardView — QGraphicsView с масштабированием, панорамированием и drag&drop."""
from __future__ import annotations

import os

from PyQt5.QtCore import Qt, QPointF, pyqtSignal
from PyQt5.QtGui import QPainter, QCursor
from PyQt5.QtWidgets import QGraphicsView, QGraphicsItem

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}


class BoardView(QGraphicsView):
    zoomChanged = pyqtSignal(float)
    imageDropped = pyqtSignal(str, QPointF)

    MIN_ZOOM = 0.15
    MAX_ZOOM = 4.0

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setAcceptDrops(True)
        self._zoom = 1.0
        self._space_panning = False
        self._prev_drag_mode = self.dragMode()
        self.centerOn(0, 0)

    # ------------------------------------------------------------------
    # Масштаб
    # ------------------------------------------------------------------
    def wheelEvent(self, event):
        angle = event.angleDelta().y()
        if angle == 0:
            super().wheelEvent(event)
            return
        factor = 1.15 if angle > 0 else 1 / 1.15
        self._apply_zoom(factor)
        event.accept()

    def _apply_zoom(self, factor: float):
        new_zoom = self._zoom * factor
        if new_zoom < self.MIN_ZOOM or new_zoom > self.MAX_ZOOM:
            return
        self._zoom = new_zoom
        self.scale(factor, factor)
        self.zoomChanged.emit(self._zoom)

    def zoom_in(self):
        self._apply_zoom(1.2)

    def zoom_out(self):
        self._apply_zoom(1 / 1.2)

    def zoom_reset(self):
        self.resetTransform()
        self._zoom = 1.0
        self.zoomChanged.emit(self._zoom)

    def fit_all(self):
        items_rect = self.scene().itemsBoundingRect()
        if items_rect.isEmpty():
            self.zoom_reset()
            return
        margin = 60
        items_rect = items_rect.adjusted(-margin, -margin, margin, margin)
        self.fitInView(items_rect, Qt.KeepAspectRatio)
        self._zoom = self.transform().m11()
        self.zoomChanged.emit(self._zoom)

    @property
    def zoom_percent(self) -> int:
        return int(round(self._zoom * 100))

    # ------------------------------------------------------------------
    # Панорамирование пробелом
    # ------------------------------------------------------------------
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat() and not self._space_panning:
            self._space_panning = True
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.setCursor(QCursor(Qt.OpenHandCursor))
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space_panning = False
            self.setDragMode(QGraphicsView.RubberBandDrag)
            self.unsetCursor()
        super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton:
            self._prev_drag_mode = self.dragMode()
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.setInteractive(False)
            fake = event
            self._pan_start = event.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MiddleButton and hasattr(self, "_pan_start"):
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            hbar = self.horizontalScrollBar()
            vbar = self.verticalScrollBar()
            hbar.setValue(hbar.value() - delta.x())
            vbar.setValue(vbar.value() - delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MiddleButton:
            self.setDragMode(self._prev_drag_mode)
            self.setInteractive(True)
            if hasattr(self, "_pan_start"):
                del self._pan_start
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------
    # Drag & drop изображений из проводника
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if not urls:
            super().dropEvent(event)
            return
        scene_pos = self.mapToScene(event.pos())
        accepted = False
        for i, url in enumerate(urls):
            path = url.toLocalFile()
            if not path:
                continue
            ext = os.path.splitext(path)[1].lower()
            if ext in IMAGE_EXTENSIONS:
                self.imageDropped.emit(path, scene_pos + QPointF(i * 25, i * 25))
                accepted = True
        if accepted:
            event.acceptProposedAction()
        else:
            event.ignore()
