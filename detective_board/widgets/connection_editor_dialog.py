"""Диалог редактирования связи (нити) между карточками."""
from __future__ import annotations

from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QComboBox, QPushButton,
    QCheckBox, QDoubleSpinBox, QDialogButtonBox, QColorDialog, QHBoxLayout,
)

from ..models import ConnectionData, CONNECTION_STYLES, CONNECTION_STYLE_LABELS
from .card_editor_dialog import color_icon


class ConnectionEditorDialog(QDialog):
    def __init__(self, parent, connection_data: ConnectionData,
                 from_title: str, to_title: str):
        super().__init__(parent)
        self.setWindowTitle("Редактирование связи")
        self.setMinimumWidth(360)
        self._color = connection_data.color

        layout = QVBoxLayout(self)
        info = QLineEdit(f"{from_title}  →  {to_title}")
        info.setReadOnly(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.label_edit = QLineEdit(connection_data.label)
        self.label_edit.setPlaceholderText("например: звонил, видел, мотив…")
        form.addRow("Подпись:", self.label_edit)

        self.style_combo = QComboBox()
        for key in CONNECTION_STYLES:
            self.style_combo.addItem(CONNECTION_STYLE_LABELS[key], key)
        idx = self.style_combo.findData(connection_data.style)
        self.style_combo.setCurrentIndex(idx if idx >= 0 else 0)
        form.addRow("Стиль линии:", self.style_combo)

        color_row = QHBoxLayout()
        self.color_button = QPushButton()
        self.color_button.clicked.connect(self._pick_color)
        color_row.addWidget(self.color_button)
        color_row.addStretch(1)
        form.addRow("Цвет:", color_row)
        self._update_color_button()

        self.thickness_spin = QDoubleSpinBox()
        self.thickness_spin.setRange(1.0, 10.0)
        self.thickness_spin.setSingleStep(0.5)
        self.thickness_spin.setValue(connection_data.thickness)
        form.addRow("Толщина:", self.thickness_spin)

        self.directional_check = QCheckBox("Стрелка (направленная связь)")
        self.directional_check.setChecked(connection_data.directional)
        form.addRow("", self.directional_check)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_color_button(self):
        self.color_button.setIcon(color_icon(self._color, 18))
        self.color_button.setText(self._color)

    def _pick_color(self):
        color = QColorDialog.getColor(QColor(self._color), self, "Выберите цвет связи")
        if color.isValid():
            self._color = color.name()
            self._update_color_button()

    def get_result(self) -> dict:
        return {
            "label": self.label_edit.text().strip(),
            "style": self.style_combo.currentData(),
            "color": self._color,
            "thickness": self.thickness_spin.value(),
            "directional": self.directional_check.isChecked(),
        }
