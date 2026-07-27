"""Сохранение и загрузка доски в файл .board.json + управление файлами изображений.

Формат хранения:
    <имя_файла>.board.json      — сама доска (JSON)
    <имя_файла>_assets/          — папка с копиями изображений карточек

Изображения копируются в папку assets рядом с файлом доски, чтобы
проект оставался переносимым (его можно целиком скопировать/заслать
архивом на другой компьютер, и все картинки останутся на месте).
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
from typing import Optional

from .models import BoardData

BOARD_EXTENSION = ".board.json"


def default_assets_dir(board_path: str) -> str:
    base = board_path
    if base.endswith(BOARD_EXTENSION):
        base = base[: -len(BOARD_EXTENSION)]
    else:
        base = os.path.splitext(base)[0]
    return base + "_assets"


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def import_image(source_path: str, assets_dir: str) -> str:
    """Копирует изображение в папку assets и возвращает имя файла (не путь)."""
    ensure_dir(assets_dir)
    ext = os.path.splitext(source_path)[1].lower() or ".png"
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(assets_dir, filename)
    shutil.copy2(source_path, dest)
    return filename


def save_board(board_path: str, board: BoardData) -> None:
    """Сохраняет доску в JSON. Изображения карточек уже должны иметь
    относительные пути (см. BoardController._register_image)."""
    if not board_path.endswith(BOARD_EXTENSION):
        board_path = os.path.splitext(board_path)[0] + BOARD_EXTENSION
    data = board.to_dict()
    tmp_path = board_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, board_path)


def load_board(board_path: str) -> BoardData:
    with open(board_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return BoardData.from_dict(data)


def resolve_image_path(board_path: str, relative_name: Optional[str]) -> Optional[str]:
    """Преобразует относительное имя файла картинки, хранимое в CardData.image_path,
    в абсолютный путь на диске для текущего расположения файла доски."""
    if not relative_name:
        return None
    assets_dir = default_assets_dir(board_path)
    full = os.path.join(assets_dir, relative_name)
    return full if os.path.exists(full) else None


def export_scene_image(pixmap, file_path: str) -> bool:
    return pixmap.save(file_path)
