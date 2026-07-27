"""Вспомогательная геометрия: обрезка линии по прямоугольнику карточки,
чтобы нити между карточками начинались/заканчивались точно на их рамке,
а не в центре карточки поверх текста."""
from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF


def _segment_intersection(p1, p2, p3, p4):
    """Пересечение отрезков p1p2 и p3p4. Возвращает QPointF или None."""
    x1, y1 = p1.x(), p1.y()
    x2, y2 = p2.x(), p2.y()
    x3, y3 = p3.x(), p3.y()
    x4, y4 = p4.x(), p4.y()

    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-9:
        return None

    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = ((x1 - x3) * (y1 - y2) - (y1 - y3) * (x1 - x2)) / denom

    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return QPointF(x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


def clip_point_to_rect(inside_point: QPointF, outside_point: QPointF, rect: QRectF) -> QPointF:
    """Находит точку на границе rect на отрезке между inside_point (внутри
    или в центре rect) и outside_point (снаружи). Если пересечения не найдено
    (вырожденный случай), возвращает inside_point."""
    corners = [
        rect.topLeft(), rect.topRight(),
        rect.bottomRight(), rect.bottomLeft(),
    ]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    for a, b in edges:
        pt = _segment_intersection(inside_point, outside_point, a, b)
        if pt is not None:
            return pt
    return inside_point


def line_between_rects(rect_a: QRectF, rect_b: QRectF):
    """Возвращает (p1, p2) — точки на границах rect_a и rect_b, соединяющие
    их центры, обрезанные по краям прямоугольников."""
    center_a = rect_a.center()
    center_b = rect_b.center()
    p1 = clip_point_to_rect(center_a, center_b, rect_a)
    p2 = clip_point_to_rect(center_b, center_a, rect_b)
    return p1, p2
