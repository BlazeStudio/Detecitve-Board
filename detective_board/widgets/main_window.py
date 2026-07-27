"""MainWindow — главное окно приложения: меню, панель инструментов, статусбар."""
from __future__ import annotations

import os

from PyQt5.QtCore import Qt, QTimer, QStandardPaths, QPointF, QRectF
from PyQt5.QtGui import QKeySequence, QIcon, QPainter
from PyQt5.QtWidgets import (
    QMainWindow, QToolBar, QAction, QFileDialog, QMessageBox, QLabel,
    QLineEdit, QWidget, QHBoxLayout, QStatusBar, QDockWidget, QTextEdit,
    QVBoxLayout, QPushButton, QApplication, QStyle,
)

from ..scene import BoardScene
from .view import BoardView
from .. import storage

AUTOSAVE_INTERVAL_MS = 2 * 60 * 1000  # 2 минуты


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Детективная доска")
        self.resize(1400, 900)

        self.scene = BoardScene(self)
        self.view = BoardView(self.scene, self)
        self.setCentralWidget(self.view)

        self._build_actions()
        self._build_toolbar()
        self._build_menu()
        self._build_statusbar()
        self._build_notes_dock()

        self.scene.boardChanged.connect(self._on_board_changed)
        self.scene.statusMessage.connect(self._on_scene_status)
        self.view.zoomChanged.connect(self._on_zoom_changed)
        self.scene.undo_stack.cleanChanged.connect(lambda _c: self._update_title())
        self.scene.selectionChanged.connect(self._update_status_counts)

        self.view.imageDropped.connect(self._on_image_dropped)

        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self._do_autosave)
        self._autosave_timer.start(AUTOSAVE_INTERVAL_MS)

        self._update_title()
        self._update_status_counts()
        QTimer.singleShot(300, self._check_recovery)

    # ------------------------------------------------------------------
    # Действия
    # ------------------------------------------------------------------
    def _build_actions(self):
        style = self.style()

        self.act_new = QAction("Новое дело", self, shortcut=QKeySequence.New, triggered=self.new_board)
        self.act_open = QAction("Открыть…", self, shortcut=QKeySequence.Open, triggered=self.open_board)
        self.act_save = QAction("Сохранить", self, shortcut=QKeySequence.Save, triggered=self.save_board)
        self.act_save_as = QAction("Сохранить как…", self, shortcut=QKeySequence.SaveAs, triggered=self.save_board_as)
        self.act_export_png = QAction("Экспорт в PNG…", self, triggered=self.export_png)
        self.act_exit = QAction("Выход", self, shortcut=QKeySequence.Quit, triggered=self.close)

        self.act_undo = self.scene.undo_stack.createUndoAction(self, "Отменить")
        self.act_undo.setShortcut(QKeySequence.Undo)
        self.act_redo = self.scene.undo_stack.createRedoAction(self, "Повторить")
        self.act_redo.setShortcut(QKeySequence.Redo)

        self.act_copy = QAction("Копировать", self, shortcut=QKeySequence.Copy, triggered=self.scene.copy_selected)
        self.act_paste = QAction("Вставить", self, shortcut=QKeySequence.Paste, triggered=self.scene.paste)
        self.act_delete = QAction("Удалить", self, shortcut=QKeySequence.Delete,
                                   triggered=lambda: self.scene.delete_items(self.scene.selectedItems()))
        self.act_duplicate = QAction("Дублировать", self, shortcut="Ctrl+D", triggered=self._duplicate_selected)
        self.act_select_all = QAction("Выделить всё", self, shortcut=QKeySequence.SelectAll,
                                       triggered=self.scene.select_all_cards)

        self.act_add_card = QAction("Добавить карточку", self, shortcut="Ctrl+N", triggered=self.add_card)
        self.act_add_image_card = QAction("Добавить карточку с изображением", self, shortcut="Ctrl+I",
                                           triggered=self.add_image_card)
        self.act_connect_mode = QAction("Режим соединения", self, shortcut="Ctrl+L", checkable=True,
                                         triggered=self._toggle_connect_mode)

        self.act_zoom_in = QAction("Увеличить", self, shortcut=QKeySequence.ZoomIn, triggered=self.view.zoom_in)
        self.act_zoom_out = QAction("Уменьшить", self, shortcut=QKeySequence.ZoomOut, triggered=self.view.zoom_out)
        self.act_zoom_reset = QAction("Сбросить масштаб", self, shortcut="Ctrl+0", triggered=self.view.zoom_reset)
        self.act_fit = QAction("Показать всё", self, shortcut="Ctrl+9", triggered=self.view.fit_all)
        self.act_grid = QAction("Сетка", self, checkable=True, checked=True, triggered=self._toggle_grid)
        self.act_snap = QAction("Прилипание к сетке", self, checkable=True, triggered=self._toggle_snap)
        self.act_notes = QAction("Заметки по делу", self, checkable=True, triggered=self._toggle_notes)

        self.act_about = QAction("О программе", self, triggered=self._show_about)
        self.act_help = QAction("Инструкция по использованию", self, shortcut=QKeySequence.HelpContents,
                                 triggered=self._show_help)

    def _build_toolbar(self):
        tb = QToolBar("Инструменты", self)
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(tb)

        tb.addAction(self.act_new)
        tb.addAction(self.act_open)
        tb.addAction(self.act_save)
        tb.addSeparator()
        tb.addAction(self.act_undo)
        tb.addAction(self.act_redo)
        tb.addSeparator()
        tb.addAction(self.act_add_card)
        tb.addAction(self.act_add_image_card)
        tb.addAction(self.act_connect_mode)
        tb.addSeparator()
        tb.addAction(self.act_zoom_out)
        tb.addAction(self.act_zoom_in)
        tb.addAction(self.act_fit)
        tb.addSeparator()
        tb.addAction(self.act_grid)
        tb.addAction(self.act_snap)
        tb.addAction(self.act_notes)
        tb.addSeparator()

        search_widget = QWidget()
        search_layout = QHBoxLayout(search_widget)
        search_layout.setContentsMargins(4, 0, 4, 0)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по карточкам…")
        self.search_edit.setFixedWidth(220)
        self.search_edit.textChanged.connect(self._on_search_changed)
        self.search_edit.returnPressed.connect(self._search_next)
        self.search_label = QLabel("")
        btn_next = QPushButton("Далее")
        btn_next.clicked.connect(self._search_next)
        search_layout.addWidget(QLabel("🔍"))
        search_layout.addWidget(self.search_edit)
        search_layout.addWidget(btn_next)
        search_layout.addWidget(self.search_label)
        tb.addWidget(search_widget)

        self._search_matches = []
        self._search_index = -1

    def _build_menu(self):
        menubar = self.menuBar()

        m_file = menubar.addMenu("&Файл")
        m_file.addAction(self.act_new)
        m_file.addAction(self.act_open)
        m_file.addAction(self.act_save)
        m_file.addAction(self.act_save_as)
        m_file.addSeparator()
        m_file.addAction(self.act_export_png)
        m_file.addSeparator()
        m_file.addAction(self.act_exit)

        m_edit = menubar.addMenu("&Правка")
        m_edit.addAction(self.act_undo)
        m_edit.addAction(self.act_redo)
        m_edit.addSeparator()
        m_edit.addAction(self.act_copy)
        m_edit.addAction(self.act_paste)
        m_edit.addAction(self.act_duplicate)
        m_edit.addAction(self.act_delete)
        m_edit.addSeparator()
        m_edit.addAction(self.act_select_all)

        m_insert = menubar.addMenu("&Вставка")
        m_insert.addAction(self.act_add_card)
        m_insert.addAction(self.act_add_image_card)
        m_insert.addAction(self.act_connect_mode)

        m_view = menubar.addMenu("&Вид")
        m_view.addAction(self.act_zoom_in)
        m_view.addAction(self.act_zoom_out)
        m_view.addAction(self.act_zoom_reset)
        m_view.addAction(self.act_fit)
        m_view.addSeparator()
        m_view.addAction(self.act_grid)
        m_view.addAction(self.act_snap)
        m_view.addAction(self.act_notes)

        m_help = menubar.addMenu("&Справка")
        m_help.addAction(self.act_help)
        m_help.addAction(self.act_about)

    def _build_statusbar(self):
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.status_counts = QLabel("")
        self.status_zoom = QLabel("100%")
        self.status_path = QLabel("Не сохранено")
        sb.addPermanentWidget(self.status_counts)
        sb.addPermanentWidget(self.status_zoom)
        sb.addPermanentWidget(self.status_path)

    def _build_notes_dock(self):
        self.notes_dock = QDockWidget("Заметки по делу", self)
        self.notes_dock.setAllowedAreas(Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Общие заметки, версии теорий, выводы по делу…")
        self.notes_edit.textChanged.connect(self._on_notes_changed)
        layout.addWidget(self.notes_edit)
        self.notes_dock.setWidget(panel)
        self.addDockWidget(Qt.RightDockWidgetArea, self.notes_dock)
        self.notes_dock.hide()
        self.notes_dock.visibilityChanged.connect(self.act_notes.setChecked)

    # ------------------------------------------------------------------
    # Файловые операции
    # ------------------------------------------------------------------
    def _confirm_discard(self) -> bool:
        if self.scene.undo_stack.isClean():
            return True
        ret = QMessageBox.question(
            self, "Несохранённые изменения",
            "В текущем деле есть несохранённые изменения. Сохранить перед продолжением?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if ret == QMessageBox.Save:
            return self.save_board()
        return ret == QMessageBox.Discard

    def new_board(self):
        if not self._confirm_discard():
            return
        self.scene.new_board()
        self.notes_edit.blockSignals(True)
        self.notes_edit.setPlainText("")
        self.notes_edit.blockSignals(False)
        self.view.zoom_reset()
        self._update_title()

    def open_board(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть доску", "", "Детективная доска (*.board.json);;Все файлы (*)"
        )
        if not path:
            return
        self._load_path(path)

    def _load_path(self, path: str):
        try:
            self.scene.load_from_file(path)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка загрузки", f"Не удалось загрузить файл:\n{exc}")
            return
        self.notes_edit.blockSignals(True)
        self.notes_edit.setPlainText(self.scene.board_notes)
        self.notes_edit.blockSignals(False)
        self.view.fit_all()
        self._update_title()
        self.statusBar().showMessage(f"Открыто: {path}", 4000)

    def save_board(self) -> bool:
        if self.scene.board_path:
            return self._save_path(self.scene.board_path)
        return self.save_board_as()

    def save_board_as(self) -> bool:
        default = self.scene.board_path or "Новое дело.board.json"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить доску как", default, "Детективная доска (*.board.json)"
        )
        if not path:
            return False
        return self._save_path(path)

    def _save_path(self, path: str) -> bool:
        try:
            self.scene.save_to_file(path)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", f"Не удалось сохранить файл:\n{exc}")
            return False
        self._update_title()
        self.statusBar().showMessage(f"Сохранено: {self.scene.board_path}", 4000)
        return True

    def export_png(self):
        if not self.scene.card_items:
            QMessageBox.information(self, "Нечего экспортировать", "На доске пока нет карточек.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт в изображение", "board.png", "PNG (*.png)")
        if not path:
            return
        rect = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        from PyQt5.QtGui import QImage
        img = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        self.scene.clearSelection()
        self.scene.render(painter, target=QRectF(img.rect()), source=rect)
        painter.end()
        if img.save(path):
            self.statusBar().showMessage(f"Экспортировано: {path}", 4000)
        else:
            QMessageBox.warning(self, "Ошибка экспорта", "Не удалось сохранить изображение.")

    # ------------------------------------------------------------------
    # Восстановление после сбоя (автосохранение)
    # ------------------------------------------------------------------
    def _recovery_path(self) -> str:
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        if not base:
            base = os.path.join(os.path.expanduser("~"), ".detective_board")
        os.makedirs(base, exist_ok=True)
        return os.path.join(base, "autosave.board.json")

    def _do_autosave(self):
        if not self.scene.dirty or not self.scene.card_items:
            return
        try:
            self.scene.autosave_to(self._recovery_path())
        except Exception:
            pass

    def _check_recovery(self):
        path = self._recovery_path()
        if not os.path.exists(path):
            return
        ret = QMessageBox.question(
            self, "Найдено автосохранение",
            "Обнаружены несохранённые данные с прошлого сеанса.\n"
            "Восстановить их сейчас?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        if ret == QMessageBox.Yes:
            try:
                self.scene.load_from_file(path)
                self.scene.board_path = None  # заставит сохранить в новое место
                self.notes_edit.setPlainText(self.scene.board_notes)
                self.view.fit_all()
                self._update_title()
            except Exception as exc:
                QMessageBox.warning(self, "Ошибка восстановления", str(exc))
        try:
            os.remove(path)
        except OSError:
            pass

    # ------------------------------------------------------------------
    # Действия карточек/связей
    # ------------------------------------------------------------------
    def add_card(self):
        center = self.view.mapToScene(self.view.viewport().rect().center())
        self.scene.add_card_interactive(center, with_image=False)

    def add_image_card(self):
        center = self.view.mapToScene(self.view.viewport().rect().center())
        self.scene.add_card_interactive(center, with_image=True)

    def _duplicate_selected(self):
        from ..items.card_item import CardItem
        for item in self.scene.selectedItems():
            if isinstance(item, CardItem):
                self.scene.duplicate_card(item)

    def _toggle_connect_mode(self, checked: bool):
        if checked:
            self.scene.start_connection_mode(None)
        else:
            self.scene.cancel_connection_mode()

    def _toggle_grid(self, checked: bool):
        self.scene.grid_visible = checked
        self.scene.update()

    def _toggle_snap(self, checked: bool):
        self.scene.snap_enabled = checked

    def _toggle_notes(self, checked: bool):
        self.notes_dock.setVisible(checked)

    def _on_notes_changed(self):
        self.scene.board_notes = self.notes_edit.toPlainText()
        self.scene.mark_dirty()

    def _on_image_dropped(self, path: str, scene_pos: QPointF):
        self.scene.add_card_with_image(scene_pos, path)

    # ------------------------------------------------------------------
    # Поиск
    # ------------------------------------------------------------------
    def _on_search_changed(self, text: str):
        count = self.scene.set_search_term(text)
        if text.strip():
            self.search_label.setText(f"{count} найдено")
        else:
            self.search_label.setText("")
        self._search_matches = self.scene.find_matches()
        self._search_index = -1

    def _search_next(self):
        if not self._search_matches:
            self._search_matches = self.scene.find_matches()
        if not self._search_matches:
            return
        self._search_index = (self._search_index + 1) % len(self._search_matches)
        item = self._search_matches[self._search_index]
        self.view.centerOn(item)
        self.scene.clearSelection()
        item.setSelected(True)

    # ------------------------------------------------------------------
    # Служебное состояние
    # ------------------------------------------------------------------
    def _on_board_changed(self):
        self._update_title()
        self._update_status_counts()

    def _on_scene_status(self, text: str, timeout: int):
        if text:
            self.statusBar().showMessage(text, timeout)
        else:
            self.statusBar().clearMessage()

    def _on_zoom_changed(self, zoom: float):
        self.status_zoom.setText(f"{int(round(zoom * 100))}%")

    def _update_status_counts(self):
        self.status_counts.setText(
            f"Карточек: {self.scene.card_count()}   Связей: {self.scene.connection_count()}"
        )

    def _update_title(self):
        name = os.path.basename(self.scene.board_path) if self.scene.board_path else "Новое дело"
        dirty_mark = "" if self.scene.undo_stack.isClean() else " *"
        self.setWindowTitle(f"{name}{dirty_mark} — Детективная доска")
        self.status_path.setText(self.scene.board_path or "Не сохранено")

    def _show_about(self):
        QMessageBox.about(
            self, "О программе",
            "<h3>Детективная доска</h3>"
            "<p>Интерактивная доска расследования: карточки, изображения, нити и заметки.</p>"
            "<p>Версия 1.0</p>"
        )

    def _show_help(self):
        readme_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "README.md")
        if os.path.exists(readme_path):
            os.startfile(readme_path) if hasattr(os, "startfile") else None
        else:
            QMessageBox.information(self, "Инструкция", "Файл README.md не найден рядом с программой.")

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        if not self._confirm_discard():
            event.ignore()
            return
        try:
            os.remove(self._recovery_path())
        except OSError:
            pass
        event.accept()
