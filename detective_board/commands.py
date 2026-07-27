"""QUndoCommand-команды для отмены/повтора действий на доске."""
from __future__ import annotations

import copy

from PyQt5.QtWidgets import QUndoCommand
from PyQt5.QtCore import QPointF, QSizeF


class AddCardCommand(QUndoCommand):
    def __init__(self, scene, card_data, image_abs_path=None):
        super().__init__("Добавление карточки")
        self.scene = scene
        self.card_data = card_data
        self.image_abs_path = image_abs_path

    def redo(self):
        self.scene._create_card_item(self.card_data, self.image_abs_path)

    def undo(self):
        self.scene._remove_card_by_id(self.card_data.id)


class DeleteItemsCommand(QUndoCommand):
    """Удаляет набор карточек и связей (включая связи, зависящие от карточек)."""

    def __init__(self, scene, card_datas, card_images, connection_bundles):
        super().__init__("Удаление")
        self.scene = scene
        self.card_datas = card_datas  # list[CardData]
        self.card_images = card_images  # dict id -> abs image path or None
        self.connection_bundles = connection_bundles  # list[(ConnectionData, from_id, to_id)]

    def redo(self):
        for conn_data, _, _ in self.connection_bundles:
            self.scene._remove_connection_by_id(conn_data.id)
        for card in self.card_datas:
            self.scene._remove_card_by_id(card.id)

    def undo(self):
        for card in self.card_datas:
            self.scene._create_card_item(card, self.card_images.get(card.id))
        for conn_data, from_id, to_id in self.connection_bundles:
            self.scene._create_connection_item(conn_data)


class MoveCardCommand(QUndoCommand):
    def __init__(self, scene, card_id, old_pos: QPointF, new_pos: QPointF):
        super().__init__("Перемещение карточки")
        self.scene = scene
        self.card_id = card_id
        self.old_pos = QPointF(old_pos)
        self.new_pos = QPointF(new_pos)

    def _apply(self, pos):
        item = self.scene.card_items.get(self.card_id)
        if item:
            item.setPos(pos)
            self.scene.update_connections_for(item)

    def redo(self):
        self._apply(self.new_pos)

    def undo(self):
        self._apply(self.old_pos)


class ResizeCardCommand(QUndoCommand):
    def __init__(self, scene, card_id, old_size: QSizeF, new_size: QSizeF):
        super().__init__("Изменение размера карточки")
        self.scene = scene
        self.card_id = card_id
        self.old_size = QSizeF(old_size)
        self.new_size = QSizeF(new_size)

    def _apply(self, size):
        item = self.scene.card_items.get(self.card_id)
        if item:
            item.prepareGeometryChange()
            item.data.width = size.width()
            item.data.height = size.height()
            item.setTransformOriginPoint(size.width() / 2, size.height() / 2)
            item.update()
            self.scene.update_connections_for(item)

    def redo(self):
        self._apply(self.new_size)

    def undo(self):
        self._apply(self.old_size)


class EditCardCommand(QUndoCommand):
    def __init__(self, scene, card_id, old_snapshot, new_snapshot, old_image_abs, new_image_abs):
        super().__init__("Редактирование карточки")
        self.scene = scene
        self.card_id = card_id
        self.old_snapshot = old_snapshot
        self.new_snapshot = new_snapshot
        self.old_image_abs = old_image_abs
        self.new_image_abs = new_image_abs

    def _apply(self, snapshot, image_abs):
        item = self.scene.card_items.get(self.card_id)
        if not item:
            return
        item.prepareGeometryChange()
        for k, v in snapshot.items():
            setattr(item.data, k, v)
        if image_abs:
            item.set_image(image_abs)
        elif snapshot.get("image_path") is None:
            item.clear_image()
        item.setTransformOriginPoint(item.data.width / 2, item.data.height / 2)
        item.setRotation(item.data.rotation)
        item.setZValue(item.data.z)
        item.update()
        self.scene.update_connections_for(item)

    def redo(self):
        self._apply(self.new_snapshot, self.new_image_abs)

    def undo(self):
        self._apply(self.old_snapshot, self.old_image_abs)


class AddConnectionCommand(QUndoCommand):
    def __init__(self, scene, connection_data):
        super().__init__("Добавление связи")
        self.scene = scene
        self.connection_data = connection_data

    def redo(self):
        self.scene._create_connection_item(self.connection_data)

    def undo(self):
        self.scene._remove_connection_by_id(self.connection_data.id)


class EditConnectionCommand(QUndoCommand):
    def __init__(self, scene, connection_id, old_snapshot, new_snapshot):
        super().__init__("Редактирование связи")
        self.scene = scene
        self.connection_id = connection_id
        self.old_snapshot = old_snapshot
        self.new_snapshot = new_snapshot

    def _apply(self, snapshot):
        item = self.scene.connection_items.get(self.connection_id)
        if not item:
            return
        for k, v in snapshot.items():
            setattr(item.data, k, v)
        item.update_path()

    def redo(self):
        self._apply(self.new_snapshot)

    def undo(self):
        self._apply(self.old_snapshot)


class TogglePinCommand(QUndoCommand):
    def __init__(self, scene, card_id):
        super().__init__("Булавка")
        self.scene = scene
        self.card_id = card_id

    def _toggle(self):
        item = self.scene.card_items.get(self.card_id)
        if item:
            item.data.pinned = not item.data.pinned
            item.update()

    def redo(self):
        self._toggle()

    def undo(self):
        self._toggle()
