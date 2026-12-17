"""Authoritative canvas state: validates drawing messages and stores strokes."""
import re
from typing import List, Optional

WIDTH, HEIGHT = 800, 500  # logical canvas size shared by every client
MAX_POINTS_PER_MESSAGE = 500
MAX_POINTS_PER_CANVAS = 50_000
MAX_BRUSH = 40
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def _clean_points(points) -> Optional[list]:
    if not isinstance(points, list) or not 0 < len(points) <= MAX_POINTS_PER_MESSAGE:
        return None
    cleaned = []
    for point in points:
        if not (isinstance(point, list) and len(point) == 2 and all(map(_number, point))):
            return None
        x, y = point
        cleaned.append([round(min(max(x, 0), WIDTH), 1), round(min(max(y, 0), HEIGHT), 1)])
    return cleaned


class Canvas:
    def __init__(self, strokes: Optional[List[dict]] = None):
        self.strokes: List[dict] = strokes or []

    @property
    def point_count(self) -> int:
        return sum(len(stroke["points"]) for stroke in self.strokes)

    def apply(self, message: dict) -> Optional[dict]:
        """Apply a client message. Returns what to relay, or None if rejected."""
        kind = message.get("type")
        if kind == "stroke":
            return self._add(message)
        if kind == "undo" and self.strokes:
            removed = self.strokes.pop()
            return {"type": "undo", "id": removed["id"]}
        if kind == "clear":
            self.strokes.clear()
            return {"type": "clear"}
        return None

    def _add(self, message: dict) -> Optional[dict]:
        stroke_id, color, size = message.get("id"), message.get("color"), message.get("size")
        points = _clean_points(message.get("points"))
        if not (isinstance(stroke_id, str) and 0 < len(stroke_id) <= 40 and points):
            return None
        if not (isinstance(color, str) and COLOR.match(color) and _number(size) and 1 <= size <= MAX_BRUSH):
            return None
        if self.point_count + len(points) > MAX_POINTS_PER_CANVAS:
            return None

        # A long stroke arrives in several batches sharing one id.
        if self.strokes and self.strokes[-1]["id"] == stroke_id:
            self.strokes[-1]["points"].extend(points)
        else:
            self.strokes.append({"id": stroke_id, "color": color, "size": size, "points": list(points)})
        return {"type": "stroke", "id": stroke_id, "color": color, "size": size, "points": points}
