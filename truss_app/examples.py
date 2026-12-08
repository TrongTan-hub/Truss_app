"""Các giàn mẫu để người dùng thử nhanh (mỗi hàm trả về một đối tượng Truss)."""
from __future__ import annotations

from typing import Callable, Dict

from .models import SupportType, Truss

A_DEFAULT = 10.0     # cm2
SIGMA_DEFAULT = 160  # MPa


def _members(t: Truss, pairs):
    for a, b in pairs:
        t.add_member(a, b, A_DEFAULT, SIGMA_DEFAULT)


def triangle() -> Truss:
    t = Truss(name="Giàn tam giác (3 nút)")
    for x, y in [(0, 0), (4, 0), (2, 3)]:
        t.add_node(x, y)
    _members(t, [(1, 2), (2, 3), (3, 1)])
    t.add_support(1, SupportType.PIN)
    t.add_support(2, SupportType.ROLLER_X)
    t.add_load(3, 5, -20)
    return t


def warren() -> Truss:
    t = Truss(name="Giàn Warren (5 nút)")
    for x, y in [(0, 0), (4, 0), (8, 0), (2, 3), (6, 3)]:
        t.add_node(x, y)
    _members(t, [(1, 2), (2, 3), (1, 4), (4, 2), (2, 5), (5, 3), (4, 5)])
    t.add_support(1, SupportType.PIN)
    t.add_support(3, SupportType.ROLLER_X)
    t.add_load(4, 0, -10)
    t.add_load(5, 0, -10)
    return t


def pratt_bridge() -> Truss:
    t = Truss(name="Giàn cầu Pratt (8 nút)")
    for x in (0, 3, 6, 9, 12):          # nút 1..5: biên dưới
        t.add_node(x, 0)
    for x in (3, 6, 9):                 # nút 6..8: biên trên
        t.add_node(x, 3)
    _members(t, [(1, 2), (2, 3), (3, 4), (4, 5),          # biên dưới
                 (6, 7), (7, 8),                           # biên trên
                 (2, 6), (3, 7), (4, 8),                   # thanh đứng
                 (1, 6), (6, 3), (3, 8), (8, 5)])          # thanh xiên
    t.add_support(1, SupportType.PIN)
    t.add_support(5, SupportType.ROLLER_X)
    for n in (2, 3, 4):
        t.add_load(n, 0, -20)
    return t


EXAMPLES: Dict[str, Callable[[], Truss]] = {
    "Giàn tam giác (3 nút)": triangle,
    "Giàn Warren (5 nút)": warren,
    "Giàn cầu Pratt (8 nút)": pratt_bridge,
}
