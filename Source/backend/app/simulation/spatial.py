"""O(1) 2D spatial grid index for fast citizen proximity queries (v0.4)."""

from __future__ import annotations

from typing import Dict, Iterable, List, Tuple


class SpatialIndex:
    """
    Flat W*H bucket grid mapping (x, y) tiles to living citizen IDs.
    Eliminates O(N^2) pairwise scans for relationships, parenting, and mentorship.
    """

    __slots__ = ("width", "height", "_buckets", "_positions")

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self._buckets: List[List[str]] = [[] for _ in range(width * height)]
        self._positions: Dict[str, int] = {}

    def clear(self) -> None:
        for idx in self._positions.values():
            self._buckets[idx].clear()
        self._positions.clear()

    def rebuild(self, living_items: Iterable[Tuple[str, int, int]]) -> None:
        self.clear()
        w = self.width
        buckets = self._buckets
        positions = self._positions
        for cid, x, y in living_items:
            idx = y * w + x
            buckets[idx].append(cid)
            positions[cid] = idx

    def add(self, citizen_id: str, x: int, y: int) -> None:
        idx = y * self.width + x
        old = self._positions.get(citizen_id)
        if old is not None:
            if old == idx:
                return
            try:
                self._buckets[old].remove(citizen_id)
            except ValueError:
                pass
        self._buckets[idx].append(citizen_id)
        self._positions[citizen_id] = idx

    def move(self, citizen_id: str, new_x: int, new_y: int) -> None:
        self.add(citizen_id, new_x, new_y)

    def remove(self, citizen_id: str) -> None:
        old = self._positions.pop(citizen_id, None)
        if old is not None:
            try:
                self._buckets[old].remove(citizen_id)
            except ValueError:
                pass

    def nearby(self, x: int, y: int, radius: int = 1, exclude_id: str = "") -> List[str]:
        """Return citizen IDs within Chebyshev radius (default 3x3 neighborhood) in deterministic order."""
        w = self.width
        h = self.height
        x0 = 0 if x - radius < 0 else x - radius
        x1 = w - 1 if x + radius >= w else x + radius
        y0 = 0 if y - radius < 0 else y - radius
        y1 = h - 1 if y + radius >= h else y + radius
        buckets = self._buckets
        result: List[str] = []
        for ty in range(y0, y1 + 1):
            row = ty * w
            for tx in range(x0, x1 + 1):
                cell = buckets[row + tx]
                if cell:
                    for cid in cell:
                        if cid != exclude_id:
                            result.append(cid)
        return result

    def count_at(self, x: int, y: int) -> int:
        return len(self._buckets[y * self.width + x])
