"""Сборка QApplication и применение оформления."""
from __future__ import annotations

import sys

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont

from .widgets.main_window import MainWindow

STYLESHEET = """
QMainWindow, QDialog, QDockWidget {
    background-color: #23262e;
    color: #e7e2d5;
}
QWidget {
    color: #e7e2d5;
    font-size: 10.5pt;
}
QMenuBar {
    background-color: #1b1e24;
    color: #e7e2d5;
}
QMenuBar::item:selected {
    background-color: #3a3f4b;
}
QMenu {
    background-color: #262a33;
    color: #e7e2d5;
    border: 1px solid #3a3f4b;
}
QMenu::item:selected {
    background-color: #c0392b;
    color: #ffffff;
}
QToolBar {
    background-color: #1b1e24;
    border: none;
    padding: 4px;
    spacing: 4px;
}
QToolButton {
    background: transparent;
    color: #e7e2d5;
    padding: 5px 8px;
    border-radius: 4px;
}
QToolButton:hover {
    background-color: #3a3f4b;
}
QToolButton:checked {
    background-color: #c0392b;
    color: white;
}
QStatusBar {
    background-color: #1b1e24;
    color: #b7b2a5;
}
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #2c303a;
    color: #f0ece0;
    border: 1px solid #3a3f4b;
    border-radius: 4px;
    padding: 3px 6px;
    selection-background-color: #c0392b;
}
QComboBox QAbstractItemView {
    background-color: #2c303a;
    color: #f0ece0;
    selection-background-color: #c0392b;
}
QPushButton {
    background-color: #3a3f4b;
    color: #f0ece0;
    border: 1px solid #4a4f5b;
    border-radius: 4px;
    padding: 5px 12px;
}
QPushButton:hover {
    background-color: #4a4f5b;
}
QPushButton:pressed {
    background-color: #c0392b;
}
QCheckBox, QLabel {
    color: #e7e2d5;
}
QGraphicsView {
    border: none;
}
QScrollBar:vertical, QScrollBar:horizontal {
    background: #1b1e24;
    border: none;
}
QScrollBar::handle {
    background: #4a4f5b;
    border-radius: 4px;
}
QDockWidget::title {
    background: #1b1e24;
    padding: 6px;
}
"""


def run():
    app = QApplication(sys.argv)
    app.setApplicationName("Детективная доска")
    app.setOrganizationName("DetectiveBoard")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLESHEET)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())
