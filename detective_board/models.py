"""Модели данных детективной доски и (де)сериализация в JSON.

Все геометрические координаты хранятся в системе координат сцены
(QGraphicsScene), в "пиксельных" единицах масштаба 1.0.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any

# ---------------------------------------------------------------------------
# Справочник категорий карточек. Каждая категория задаёт цвет по умолчанию,
# который можно переопределить у конкретной карточки полем color.
# ---------------------------------------------------------------------------
CARD_CATEGORIES: Dict[str, Dict[str, str]] = {
    "suspect": {"label": "Подозреваемый", "color": "#c0392b"},
    "victim": {"label": "Жертва", "color": "#2c2c2c"},
    "witness": {"label": "Свидетель", "color": "#2e6da4"},
    "evidence": {"label": "Улика", "color": "#2e8b57"},
    "location": {"label": "Место", "color": "#b8860b"},
    "event": {"label": "Событие", "color": "#7d3c98"},
    "note": {"label": "Заметка", "color": "#d4b106"},
    "other": {"label": "Прочее", "color": "#5d6d7e"},
}

CONNECTION_STYLES = ["solid", "dashed", "dotted"]
CONNECTION_STYLE_LABELS = {
    "solid": "Сплошная",
    "dashed": "Пунктирная",
    "dotted": "Точечная",
}

CURRENT_FORMAT_VERSION = 1


def _new_id() -> str:
    return uuid.uuid4().hex


@dataclass
class CardData:
    id: str = field(default_factory=_new_id)
    title: str = "Новая карточка"
    description: str = ""
    category: str = "other"
    color: Optional[str] = None  # переопределение цвета категории, hex
    image_path: Optional[str] = None  # относительный путь внутри проекта
    x: float = 0.0
    y: float = 0.0
    width: float = 220.0
    height: float = 170.0
    rotation: float = 0.0
    tags: List[str] = field(default_factory=list)
    pinned: bool = True
    z: float = 0.0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def effective_color(self) -> str:
        if self.color:
            return self.color
        return CARD_CATEGORIES.get(self.category, CARD_CATEGORIES["other"])["color"]

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CardData":
        known = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in d.items() if k in known}
        return cls(**clean)


@dataclass
class ConnectionData:
    id: str = field(default_factory=_new_id)
    from_id: str = ""
    to_id: str = ""
    label: str = ""
    color: str = "#c0392b"
    style: str = "solid"
    directional: bool = True
    thickness: float = 2.2

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ConnectionData":
        known = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in d.items() if k in known}
        return cls(**clean)


@dataclass
class BoardData:
    name: str = "Новое дело"
    notes: str = ""
    cards: List[CardData] = field(default_factory=list)
    connections: List[ConnectionData] = field(default_factory=list)
    version: int = CURRENT_FORMAT_VERSION

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "notes": self.notes,
            "version": self.version,
            "cards": [c.to_dict() for c in self.cards],
            "connections": [c.to_dict() for c in self.connections],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "BoardData":
        cards = [CardData.from_dict(c) for c in d.get("cards", [])]
        connections = [ConnectionData.from_dict(c) for c in d.get("connections", [])]
        return cls(
            name=d.get("name", "Новое дело"),
            notes=d.get("notes", ""),
            cards=cards,
            connections=connections,
            version=d.get("version", CURRENT_FORMAT_VERSION),
        )

    def find_card(self, card_id: str) -> Optional[CardData]:
        for c in self.cards:
            if c.id == card_id:
                return c
        return None
