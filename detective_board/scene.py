"""BoardScene — сцена детективной доски: хранит карточки и связи,
управляет режимом соединения, поиском, буфером обмена и отменой действий."""
from __future__ import annotations

import os
import copy
import random

from PyQt5.QtCore import Qt, QPointF, pyqtSignal
from PyQt5.QtGui import QPainter, QColor, QBrush, QPen, QPixmap
from PyQt5.QtWidgets import (
    QGraphicsScene, QUndoStack, QMenu, QMessageBox, QFileDialog, QDialog,
)

from .models import BoardData, CardData, ConnectionData
from .items.card_item import CardItem
from .items.connection_item import ConnectionItem
from .widgets.card_editor_dialog import CardEditorDialog
from .widgets.connection_editor_dialog import ConnectionEditorDialog
from . import storage
from .commands import (
    AddCardCommand, DeleteItemsCommand, MoveCardCommand, ResizeCardCommand,
    EditCardCommand, AddConnectionCommand, EditConnectionCommand, TogglePinCommand,
)

_CORK_TILE = None


def _build_cork_tile(size: int = 160) -> QPixmap:
    pm = QPixmap(size, size)
    base = QColor("#c7a06a")
    pm.fill(base)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    rnd = random.Random(1337)
    for _ in range(260):
        x = rnd.uniform(0, size)
        y = rnd.uniform(0, size)
        r = rnd.uniform(0.5, 2.4)
        shade = rnd.randint(-45, 35)
        c = base.darker(100 + shade) if shade > 0 else base.lighter(100 - shade)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(c))
        painter.setOpacity(rnd.uniform(0.2, 0.55))
        painter.drawEllipse(QPointF(x, y), r, r)
    painter.end()
    return pm


class BoardScene(QGraphicsScene):
    boardChanged = pyqtSignal()
    statusMessage = pyqtSignal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(-4000, -4000, 8000, 8000)

        self.card_items: dict[str, CardItem] = {}
        self.connection_items: dict[str, ConnectionItem] = {}
        self.undo_stack = QUndoStack(self)

        self.board_path: str | None = None
        self.board_name = "Новое дело"
        self.board_notes = ""
        self.dirty = False

        self.connect_mode = False
        self.connect_source: CardItem | None = None

        self.snap_enabled = False
        self.grid_size = 20
        self.grid_visible = True

        self.search_term = ""

        self._clipboard: list[CardData] = []
        self._clipboard_images: dict[str, str | None] = {}

    # ------------------------------------------------------------------
    # Фон
    # ------------------------------------------------------------------
    def drawBackground(self, painter: QPainter, rect):
        global _CORK_TILE
        if _CORK_TILE is None:
            _CORK_TILE = _build_cork_tile()
        painter.fillRect(rect, QBrush(_CORK_TILE))

        # виньетка
        if self.grid_visible:
            step = self.grid_size * 5
            pen = QPen(QColor(0, 0, 0, 28))
            pen.setWidthF(1)
            painter.setPen(pen)
            left = int(rect.left()) - (int(rect.left()) % step)
            top = int(rect.top()) - (int(rect.top()) % step)
            x = left
            while x < rect.right():
                painter.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
                x += step
            y = top
            while y < rect.bottom():
                painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
                y += step

    # ------------------------------------------------------------------
    # Служебное
    # ------------------------------------------------------------------
    def _dialog_parent(self):
        views = self.views()
        return views[0] if views else None

    def mark_dirty(self):
        self.dirty = True
        self.boardChanged.emit()

    def card_count(self) -> int:
        return len(self.card_items)

    def connection_count(self) -> int:
        return len(self.connection_items)

    def resolve_display_path(self, image_path: str | None) -> str | None:
        if not image_path:
            return None
        if os.path.isabs(image_path):
            return image_path if os.path.exists(image_path) else None
        if self.board_path:
            return storage.resolve_image_path(self.board_path, image_path)
        return None

    # ------------------------------------------------------------------
    # Низкоуровневое создание/удаление (используется командами undo/redo)
    # ------------------------------------------------------------------
    def _create_card_item(self, card_data: CardData, image_abs_path: str | None = None) -> CardItem:
        item = CardItem(card_data, image_abs_path)
        self.addItem(item)
        self.card_items[card_data.id] = item
        self.boardChanged.emit()
        return item

    def _remove_card_by_id(self, card_id: str):
        item = self.card_items.pop(card_id, None)
        if item is not None:
            self.removeItem(item)
            self.boardChanged.emit()

    def _create_connection_item(self, conn_data: ConnectionData) -> ConnectionItem | None:
        card_a = self.card_items.get(conn_data.from_id)
        card_b = self.card_items.get(conn_data.to_id)
        if not card_a or not card_b:
            return None
        item = ConnectionItem(conn_data, card_a, card_b)
        self.addItem(item)
        self.connection_items[conn_data.id] = item
        self.boardChanged.emit()
        return item

    def _remove_connection_by_id(self, conn_id: str):
        item = self.connection_items.pop(conn_id, None)
        if item is not None:
            self.removeItem(item)
            self.boardChanged.emit()

    def update_connections_for(self, card_item: CardItem):
        cid = card_item.data.id
        for conn in self.connection_items.values():
            if conn.data.from_id == cid or conn.data.to_id == cid:
                conn.update_path()

    # ------------------------------------------------------------------
    # Файл доски
    # ------------------------------------------------------------------
    def new_board(self, silent: bool = False):
        for item in list(self.card_items.values()):
            self.removeItem(item)
        for item in list(self.connection_items.values()):
            self.removeItem(item)
        self.card_items.clear()
        self.connection_items.clear()
        self.undo_stack.clear()
        self.board_path = None
        self.board_name = "Новое дело"
        self.board_notes = ""
        self.dirty = False
        self.connect_mode = False
        self.connect_source = None
        if not silent:
            self.boardChanged.emit()

    def to_board_data(self) -> BoardData:
        cards = [item.data for item in self.card_items.values()]
        connections = [item.data for item in self.connection_items.values()]
        return BoardData(name=self.board_name, notes=self.board_notes, cards=cards, connections=connections)

    def prepare_for_save(self, target_path: str):
        assets_dir = storage.default_assets_dir(target_path)
        same_location = (
            self.board_path is not None
            and os.path.abspath(storage.default_assets_dir(self.board_path)) == os.path.abspath(assets_dir)
        )
        for item in self.card_items.values():
            ip = item.data.image_path
            if not ip:
                continue
            if os.path.isabs(ip):
                source = ip
            elif same_location:
                continue
            else:
                old_assets = storage.default_assets_dir(self.board_path) if self.board_path else assets_dir
                source = os.path.join(old_assets, ip)
            if not os.path.exists(source):
                continue
            filename = storage.import_image(source, assets_dir)
            item.data.image_path = filename

    def autosave_to(self, path: str):
        """Безопасное автосохранение для восстановления после сбоя.
        В отличие от save_to_file НЕ копирует изображения и не меняет
        image_path карточек — реальные данные доски не затрагиваются."""
        data = self.to_board_data()
        storage.save_board(path, data)

    def save_to_file(self, path: str):
        self.prepare_for_save(path)
        data = self.to_board_data()
        storage.save_board(path, data)
        final_path = path if path.endswith(storage.BOARD_EXTENSION) else os.path.splitext(path)[0] + storage.BOARD_EXTENSION
        self.board_path = final_path
        self.dirty = False
        self.undo_stack.setClean()
        self.boardChanged.emit()

    def load_from_file(self, path: str):
        data = storage.load_board(path)
        self.new_board(silent=True)
        self.board_path = path
        self.board_name = data.name
        self.board_notes = data.notes
        for card in data.cards:
            abs_img = storage.resolve_image_path(path, card.image_path)
            self._create_card_item(card, abs_img)
        for conn in data.connections:
            self._create_connection_item(conn)
        self.undo_stack.clear()
        self.dirty = False
        self.boardChanged.emit()

    # ------------------------------------------------------------------
    # Добавление / редактирование / удаление карточек
    # ------------------------------------------------------------------
    def add_card_interactive(self, pos: QPointF, with_image: bool = False) -> CardData | None:
        parent = self._dialog_parent()
        initial_abs_image = None
        if with_image:
            path, _ = QFileDialog.getOpenFileName(
                parent, "Выберите изображение", "",
                "Изображения (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;Все файлы (*)"
            )
            if not path:
                return None
            initial_abs_image = path
        return self._new_card_dialog(pos, initial_abs_image)

    def add_card_with_image(self, pos: QPointF, image_abs_path: str) -> CardData | None:
        """Создаёт новую карточку с уже известным изображением (например, из drag&drop)."""
        return self._new_card_dialog(pos, image_abs_path)

    def _new_card_dialog(self, pos: QPointF, initial_abs_image: str | None) -> CardData | None:
        parent = self._dialog_parent()
        card_data = CardData(x=pos.x(), y=pos.y())
        if initial_abs_image:
            card_data.image_path = initial_abs_image

        dialog = CardEditorDialog(parent, card_data, initial_abs_image, mode="new")
        if dialog.exec_() != QDialog.Accepted:
            return None
        result = dialog.get_result()

        card_data.title = result["title"]
        card_data.description = result["description"]
        card_data.category = result["category"]
        card_data.color = result["color"]
        card_data.tags = result["tags"]
        card_data.pinned = result["pinned"]
        card_data.rotation = result["rotation"]

        image_abs = None
        if result["image_action"] == "set":
            card_data.image_path = result["image_new_abs"]
            image_abs = result["image_new_abs"]
        elif result["image_action"] == "remove":
            card_data.image_path = None
        else:
            card_data.image_path = initial_abs_image
            image_abs = initial_abs_image

        self.undo_stack.push(AddCardCommand(self, card_data, image_abs))
        self.mark_dirty()
        return card_data

    def edit_card(self, card_item: CardItem):
        parent = self._dialog_parent()
        old_abs_image = self.resolve_display_path(card_item.data.image_path)
        dialog = CardEditorDialog(parent, card_item.data, old_abs_image, mode="edit")
        if dialog.exec_() != QDialog.Accepted:
            return
        result = dialog.get_result()

        old_snapshot = {
            "title": card_item.data.title,
            "description": card_item.data.description,
            "category": card_item.data.category,
            "color": card_item.data.color,
            "tags": list(card_item.data.tags),
            "pinned": card_item.data.pinned,
            "rotation": card_item.data.rotation,
            "image_path": card_item.data.image_path,
        }
        new_snapshot = dict(old_snapshot)
        new_snapshot.update({
            "title": result["title"],
            "description": result["description"],
            "category": result["category"],
            "color": result["color"],
            "tags": result["tags"],
            "pinned": result["pinned"],
            "rotation": result["rotation"],
        })

        old_image_abs = old_abs_image
        new_image_abs = old_image_abs
        if result["image_action"] == "set":
            new_snapshot["image_path"] = result["image_new_abs"]
            new_image_abs = result["image_new_abs"]
        elif result["image_action"] == "remove":
            new_snapshot["image_path"] = None
            new_image_abs = None

        if new_snapshot == old_snapshot:
            return

        cmd = EditCardCommand(self, card_item.data.id, old_snapshot, new_snapshot, old_image_abs, new_image_abs)
        self.undo_stack.push(cmd)
        self.mark_dirty()

    def duplicate_card(self, card_item: CardItem):
        d = card_item.data.to_dict()
        d.pop("id", None)
        new_data = CardData.from_dict(d)
        new_data.x = card_item.data.x + 30
        new_data.y = card_item.data.y + 30
        abs_image = self.resolve_display_path(card_item.data.image_path)
        self.undo_stack.push(AddCardCommand(self, new_data, abs_image))
        self.mark_dirty()

    def raise_card(self, card_item: CardItem):
        maxz = max((c.data.z for c in self.card_items.values()), default=0)
        card_item.data.z = maxz + 1
        card_item.setZValue(card_item.data.z)
        self.mark_dirty()

    def lower_card(self, card_item: CardItem):
        minz = min((c.data.z for c in self.card_items.values()), default=0)
        card_item.data.z = minz - 1
        card_item.setZValue(card_item.data.z)
        self.mark_dirty()

    def toggle_pin(self, card_item: CardItem):
        self.undo_stack.push(TogglePinCommand(self, card_item.data.id))
        self.mark_dirty()

    def card_moved(self, card_item: CardItem, old_pos: QPointF, new_pos: QPointF):
        self.undo_stack.push(MoveCardCommand(self, card_item.data.id, old_pos, new_pos))

    def card_resized(self, card_item: CardItem, old_size, new_size):
        self.undo_stack.push(ResizeCardCommand(self, card_item.data.id, old_size, new_size))

    # ------------------------------------------------------------------
    # Связи
    # ------------------------------------------------------------------
    def start_connection_mode(self, source: CardItem | None = None):
        self.connect_mode = True
        self.connect_source = source
        self._update_connect_highlight()
        if source is None:
            self.statusMessage.emit("Режим соединения: выберите первую карточку (Esc — отмена)", 0)
        else:
            self.statusMessage.emit(f"«{source.data.title}» выбрана. Выберите вторую карточку (Esc — отмена)", 0)

    def cancel_connection_mode(self):
        self.connect_mode = False
        self.connect_source = None
        self._update_connect_highlight()
        self.statusMessage.emit("", 1)

    def _update_connect_highlight(self):
        self.clearSelection()
        if self.connect_source is not None:
            self.connect_source.setSelected(True)

    def connection_click(self, card_item: CardItem):
        if self.connect_source is None:
            self.connect_source = card_item
            self._update_connect_highlight()
            self.statusMessage.emit(f"«{card_item.data.title}» выбрана. Выберите вторую карточку (Esc — отмена)", 0)
            return
        if card_item is self.connect_source:
            self.cancel_connection_mode()
            return

        from_id = self.connect_source.data.id
        to_id = card_item.data.id
        for c in self.connection_items.values():
            if {c.data.from_id, c.data.to_id} == {from_id, to_id}:
                QMessageBox.information(self._dialog_parent(), "Связь уже существует",
                                         "Эти карточки уже соединены между собой.")
                self.connect_source = None
                self._update_connect_highlight()
                return

        conn_data = ConnectionData(from_id=from_id, to_id=to_id)
        self.undo_stack.push(AddConnectionCommand(self, conn_data))
        self.mark_dirty()
        self.connect_source = None
        self._update_connect_highlight()
        self.statusMessage.emit("Связь создана. Выберите следующую пару или нажмите Esc для выхода.", 3000)

    def edit_connection(self, conn_item: ConnectionItem):
        parent = self._dialog_parent()
        dialog = ConnectionEditorDialog(parent, conn_item.data,
                                         conn_item.card_a.data.title, conn_item.card_b.data.title)
        if dialog.exec_() != QDialog.Accepted:
            return
        result = dialog.get_result()
        old_snapshot = {
            "label": conn_item.data.label, "style": conn_item.data.style,
            "color": conn_item.data.color, "thickness": conn_item.data.thickness,
            "directional": conn_item.data.directional,
        }
        if result == old_snapshot:
            return
        cmd = EditConnectionCommand(self, conn_item.data.id, old_snapshot, result)
        self.undo_stack.push(cmd)
        self.mark_dirty()

    def toggle_connection_direction(self, conn_item: ConnectionItem):
        cmd = EditConnectionCommand(
            self, conn_item.data.id,
            {"directional": conn_item.data.directional},
            {"directional": not conn_item.data.directional},
        )
        self.undo_stack.push(cmd)
        self.mark_dirty()

    # ------------------------------------------------------------------
    # Удаление / буфер обмена
    # ------------------------------------------------------------------
    def delete_items(self, items):
        cards = [i for i in items if isinstance(i, CardItem)]
        explicit_conns = [i for i in items if isinstance(i, ConnectionItem)]
        card_ids = {c.data.id for c in cards}

        all_conns = {c.data.id: c for c in explicit_conns}
        for c in self.connection_items.values():
            if c.data.from_id in card_ids or c.data.to_id in card_ids:
                all_conns[c.data.id] = c

        if not cards and not all_conns:
            return

        card_datas = [c.data for c in cards]
        card_images = {c.data.id: self.resolve_display_path(c.data.image_path) for c in cards}
        connection_bundles = [(c.data, c.data.from_id, c.data.to_id) for c in all_conns.values()]

        cmd = DeleteItemsCommand(self, card_datas, card_images, connection_bundles)
        self.undo_stack.push(cmd)
        self.mark_dirty()

    def select_all_cards(self):
        for item in self.card_items.values():
            item.setSelected(True)

    def copy_selected(self):
        cards = [i for i in self.selectedItems() if isinstance(i, CardItem)]
        if not cards:
            return
        self._clipboard = [copy.deepcopy(c.data) for c in cards]
        self._clipboard_images = {c.data.id: self.resolve_display_path(c.data.image_path) for c in cards}
        self.statusMessage.emit(f"Скопировано карточек: {len(cards)}", 2000)

    def paste(self):
        if not self._clipboard:
            return
        self.clearSelection()
        for data in self._clipboard:
            abs_image = self._clipboard_images.get(data.id)
            d = data.to_dict()
            d.pop("id", None)
            new_data = CardData.from_dict(d)
            new_data.x = data.x + 30
            new_data.y = data.y + 30
            self.undo_stack.push(AddCardCommand(self, new_data, abs_image))
            item = self.card_items.get(new_data.id)
            if item:
                item.setSelected(True)
        self.mark_dirty()
        self.statusMessage.emit(f"Вставлено карточек: {len(self._clipboard)}", 2000)

    # ------------------------------------------------------------------
    # Поиск
    # ------------------------------------------------------------------
    def set_search_term(self, term: str) -> int:
        self.search_term = term.strip().lower()
        matches = 0
        for item in self.card_items.values():
            if self.search_term:
                haystack = " ".join([item.data.title, item.data.description, " ".join(item.data.tags)]).lower()
                is_match = self.search_term in haystack
                item.setOpacity(1.0 if is_match else 0.2)
                if is_match:
                    matches += 1
            else:
                item.setOpacity(1.0)
        return matches

    def find_matches(self) -> list[CardItem]:
        if not self.search_term:
            return []
        result = []
        for item in self.card_items.values():
            haystack = " ".join([item.data.title, item.data.description, " ".join(item.data.tags)]).lower()
            if self.search_term in haystack:
                result.append(item)
        return result

    # ------------------------------------------------------------------
    # Ввод пользователя на уровне сцены
    # ------------------------------------------------------------------
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_items(self.selectedItems())
            event.accept()
            return
        if event.key() == Qt.Key_Escape and self.connect_mode:
            self.cancel_connection_mode()
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if self.connect_mode and self.views():
            item = self.itemAt(event.scenePos(), self.views()[0].transform())
            if item is None and event.button() == Qt.LeftButton:
                self.cancel_connection_mode()
                event.accept()
                return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        item = None
        if self.views():
            item = self.itemAt(event.scenePos(), self.views()[0].transform())
        if item is None:
            self._show_canvas_menu(event)
        else:
            super().contextMenuEvent(event)

    def _show_canvas_menu(self, event):
        menu = QMenu()
        act_add = menu.addAction("Добавить карточку")
        act_add_img = menu.addAction("Добавить карточку с изображением…")
        menu.addSeparator()
        act_paste = menu.addAction("Вставить")
        act_paste.setEnabled(bool(self._clipboard))
        menu.addSeparator()
        act_grid = menu.addAction("Показывать сетку")
        act_grid.setCheckable(True)
        act_grid.setChecked(self.grid_visible)
        act_snap = menu.addAction("Прилипание к сетке")
        act_snap.setCheckable(True)
        act_snap.setChecked(self.snap_enabled)

        chosen = menu.exec_(event.screenPos())
        pos = event.scenePos()
        if chosen == act_add:
            self.add_card_interactive(pos, with_image=False)
        elif chosen == act_add_img:
            self.add_card_interactive(pos, with_image=True)
        elif chosen == act_paste:
            self.paste()
        elif chosen == act_grid:
            self.grid_visible = not self.grid_visible
            self.update()
        elif chosen == act_snap:
            self.snap_enabled = not self.snap_enabled
