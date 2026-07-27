"""Диалог создания/редактирования карточки."""
from __future__ import annotations

import os

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QPixmap, QColor, QIcon
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QTextEdit,
    QComboBox, QPushButton, QLabel, QCheckBox, QSlider, QColorDialog,
    QFileDialog, QDialogButtonBox, QMessageBox, QWidget,
)

from ..models import CardData, CARD_CATEGORIES


def color_icon(color_hex: str, size: int = 16) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    from PyQt5.QtGui import QPainter, QBrush, QPen
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(color_hex)))
    p.setPen(QPen(QColor(color_hex).darker(150)))
    p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QIcon(pm)


class CardEditorDialog(QDialog):
    """mode: 'new' или 'edit' — влияет только на заголовок окна."""

    def __init__(self, parent, card_data: CardData, display_image_path: str = None, mode: str = "edit"):
        super().__init__(parent)
        self.card_data = card_data
        self.setWindowTitle("Новая карточка" if mode == "new" else "Редактирование карточки")
        self.setMinimumWidth(420)

        self._image_action = "keep"  # keep | set | remove
        self._image_new_abs = None
        self._current_display_image = display_image_path
        self._custom_color = card_data.color

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.title_edit = QLineEdit(card_data.title)
        self.title_edit.setPlaceholderText("Например: Иван Петров")
        form.addRow("Заголовок:", self.title_edit)

        self.desc_edit = QTextEdit(card_data.description)
        self.desc_edit.setPlaceholderText("Подробности, заметки, факты…")
        self.desc_edit.setFixedHeight(90)
        form.addRow("Описание:", self.desc_edit)

        self.category_combo = QComboBox()
        for key, meta in CARD_CATEGORIES.items():
            self.category_combo.addItem(color_icon(meta["color"]), meta["label"], key)
        idx = self.category_combo.findData(card_data.category)
        self.category_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.category_combo.currentIndexChanged.connect(self._update_color_button)
        form.addRow("Категория:", self.category_combo)

        color_row = QHBoxLayout()
        self.color_button = QPushButton()
        self.color_button.setFixedWidth(90)
        self.color_button.clicked.connect(self._pick_color)
        self.color_reset_button = QPushButton("Сбросить")
        self.color_reset_button.setToolTip("Использовать цвет категории")
        self.color_reset_button.clicked.connect(self._reset_color)
        color_row.addWidget(self.color_button)
        color_row.addWidget(self.color_reset_button)
        color_row.addStretch(1)
        form.addRow("Цвет карточки:", color_row)
        self._update_color_button()

        self.tags_edit = QLineEdit(", ".join(card_data.tags))
        self.tags_edit.setPlaceholderText("теги через запятую: алиби, мотив, оружие")
        form.addRow("Теги:", self.tags_edit)

        self.pinned_check = QCheckBox("Показывать булавку")
        self.pinned_check.setChecked(card_data.pinned)
        form.addRow("", self.pinned_check)

        self.rotation_slider = QSlider(Qt.Horizontal)
        self.rotation_slider.setRange(-20, 20)
        self.rotation_slider.setValue(int(card_data.rotation))
        self.rotation_label = QLabel(f"{card_data.rotation:.0f}°")
        self.rotation_slider.valueChanged.connect(
            lambda v: self.rotation_label.setText(f"{v}°")
        )
        rot_row = QHBoxLayout()
        rot_row.addWidget(self.rotation_slider)
        rot_row.addWidget(self.rotation_label)
        form.addRow("Наклон:", rot_row)

        layout.addLayout(form)

        # --- Изображение ---
        img_box = QVBoxLayout()
        img_label_row = QHBoxLayout()
        img_label_row.addWidget(QLabel("Изображение:"))
        img_label_row.addStretch(1)
        self.browse_btn = QPushButton("Выбрать файл…")
        self.browse_btn.clicked.connect(self._browse_image)
        self.remove_img_btn = QPushButton("Удалить изображение")
        self.remove_img_btn.clicked.connect(self._remove_image)
        img_label_row.addWidget(self.browse_btn)
        img_label_row.addWidget(self.remove_img_btn)
        img_box.addLayout(img_label_row)

        self.preview_label = QLabel()
        self.preview_label.setFixedHeight(120)
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setStyleSheet(
            "background:#20242b; border:1px solid #3a3f4b; border-radius:4px; color:#888;"
        )
        img_box.addWidget(self.preview_label)
        layout.addLayout(img_box)
        self._refresh_preview()

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ------------------------------------------------------------------
    def _update_color_button(self):
        cat_key = self.category_combo.currentData()
        base_color = CARD_CATEGORIES.get(cat_key, CARD_CATEGORIES["other"])["color"]
        shown = self._custom_color or base_color
        self.color_button.setIcon(color_icon(shown, 18))
        self.color_button.setText(shown)

    def _pick_color(self):
        start = QColor(self._custom_color or self.color_button.text())
        color = QColorDialog.getColor(start, self, "Выберите цвет карточки")
        if color.isValid():
            self._custom_color = color.name()
            self._update_color_button()

    def _reset_color(self):
        self._custom_color = None
        self._update_color_button()

    def _browse_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите изображение", "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;Все файлы (*)"
        )
        if path:
            self._image_action = "set"
            self._image_new_abs = path
            self._current_display_image = path
            self._refresh_preview()

    def _remove_image(self):
        self._image_action = "remove"
        self._image_new_abs = None
        self._current_display_image = None
        self._refresh_preview()

    def _refresh_preview(self):
        if self._current_display_image and os.path.exists(self._current_display_image):
            pm = QPixmap(self._current_display_image)
            if not pm.isNull():
                self.preview_label.setPixmap(
                    pm.scaled(self.preview_label.width() or 380, 120,
                              Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                self.preview_label.setText("")
                return
        self.preview_label.setPixmap(QPixmap())
        self.preview_label.setText("Без изображения")

    def _on_accept(self):
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "Нужен заголовок", "Пожалуйста, укажите заголовок карточки.")
            return
        self.accept()

    def get_result(self) -> dict:
        tags = [t.strip() for t in self.tags_edit.text().split(",") if t.strip()]
        return {
            "title": self.title_edit.text().strip(),
            "description": self.desc_edit.toPlainText(),
            "category": self.category_combo.currentData(),
            "color": self._custom_color,
            "tags": tags,
            "pinned": self.pinned_check.isChecked(),
            "rotation": float(self.rotation_slider.value()),
            "image_action": self._image_action,
            "image_new_abs": self._image_new_abs,
        }
