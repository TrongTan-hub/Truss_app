"""
Mô hình dữ liệu (Model) của bài toán giàn phẳng.

Các lớp:
    TrussError   - lỗi dữ liệu / lỗi tính toán (thông báo tiếng Việt cho người dùng)
    SupportType  - loại liên kết ngoài (Enum)
    Node         - nút
    Member       - thanh (biết tự tính chiều dài, cos, sin, ma trận độ cứng)
    Support      - liên kết tại một nút
    Load         - tải trọng tập trung tại một nút
    Truss        - cả giàn: chứa nút, thanh, liên kết, tải; kiểm tra, lưu/mở JSON

Đơn vị: tọa độ [m], lực [kN], diện tích [cm2], E [GPa], ứng suất [MPa].
Nút được đánh số từ 1 (như người dùng thấy); bậc tự do của nút k là 2(k-1) và 2(k-1)+1.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List

import numpy as np


class TrussError(Exception):
    """Lỗi dữ liệu hoặc lỗi tính toán; nội dung là câu tiếng Việt hiển thị trực tiếp."""


class SupportType(Enum):
    """Loại liên kết ngoài: (nhãn hiển thị, chặn phương x, chặn phương y)."""

    PIN = ("Gối cố định (khớp)", True, True)
    ROLLER_X = ("Con lăn - trượt ngang", False, True)   # chặn y, trượt tự do theo x
    ROLLER_Y = ("Con lăn - trượt đứng", True, False)    # chặn x, trượt tự do theo y

    def __init__(self, label: str, fix_x: bool, fix_y: bool):
        self.label = label
        self.fix_x = fix_x
        self.fix_y = fix_y

    @classmethod
    def from_label(cls, label: str) -> "SupportType":
        for t in cls:
            if t.label == label:
                return t
        raise TrussError(f"Loại liên kết không hợp lệ: {label!r}")


@dataclass(frozen=True)
class Node:
    id: int
    x: float
    y: float

    @property
    def dof_x(self) -> int:
        return 2 * (self.id - 1)

    @property
    def dof_y(self) -> int:
        return 2 * (self.id - 1) + 1


@dataclass(eq=False)
class Member:
    id: int
    start: Node
    end: Node
    area: float        # cm2
    allowable: float   # MPa

    @property
    def dx(self) -> float:
        return self.end.x - self.start.x

    @property
    def dy(self) -> float:
        return self.end.y - self.start.y

    @property
    def length(self) -> float:
        return math.hypot(self.dx, self.dy)

    @property
    def cos(self) -> float:
        return self.dx / self.length

    @property
    def sin(self) -> float:
        return self.dy / self.length

    @property
    def dofs(self) -> List[int]:
        """4 bậc tự do (u_i, v_i, u_j, v_j) của thanh trong vector chuyển vị toàn giàn."""
        return [self.start.dof_x, self.start.dof_y, self.end.dof_x, self.end.dof_y]

    def axial_stiffness(self, E: float) -> float:
        """k = EA/L  [kN/m].  E[GPa] * A[cm2] * 100 = EA [kN]."""
        return E * self.area * 100.0 / self.length

    def local_matrix(self, E: float) -> np.ndarray:
        """Ma trận độ cứng 4x4 của thanh trong hệ tọa độ chung: ke = k * B^T B, B = [-c, -s, c, s]."""
        b = np.array([-self.cos, -self.sin, self.cos, self.sin])
        return self.axial_stiffness(E) * np.outer(b, b)

    def elongation(self, u: np.ndarray) -> float:
        """Độ giãn dài của thanh = c.(uj-ui) + s.(vj-vi), từ vector chuyển vị toàn giàn u."""
        d = self.dofs
        return self.cos * (u[d[2]] - u[d[0]]) + self.sin * (u[d[3]] - u[d[1]])


@dataclass(eq=False)
class Support:
    node: Node
    type: SupportType


@dataclass(eq=False)
class Load:
    node: Node
    fx: float  # kN
    fy: float  # kN


class Truss:
    """Toàn bộ bài toán giàn phẳng (dữ liệu đầu vào)."""

    def __init__(self, E: float = 200.0, name: str = ""):
        self.E = E
        self.name = name
        self.nodes: List[Node] = []
        self.members: List[Member] = []
        self.supports: List[Support] = []
        self.loads: List[Load] = []

    # ---------- xây dựng ----------
    def add_node(self, x: float, y: float) -> Node:
        node = Node(len(self.nodes) + 1, float(x), float(y))
        self.nodes.append(node)
        return node

    def node(self, node_id: int) -> Node:
        if not 1 <= node_id <= len(self.nodes):
            raise TrussError(f"Nút {node_id} không tồn tại (hiện có {len(self.nodes)} nút).")
        return self.nodes[node_id - 1]

    def add_member(self, start_id: int, end_id: int, area: float, allowable: float) -> Member:
        m = Member(len(self.members) + 1, self.node(start_id), self.node(end_id),
                   float(area), float(allowable))
        self.members.append(m)
        return m

    def add_support(self, node_id: int, stype: SupportType) -> Support:
        s = Support(self.node(node_id), stype)
        self.supports.append(s)
        return s

    def add_load(self, node_id: int, fx: float, fy: float) -> Load:
        ld = Load(self.node(node_id), float(fx), float(fy))
        self.loads.append(ld)
        return ld

    # ---------- thông tin ----------
    @property
    def n_dof(self) -> int:
        return 2 * len(self.nodes)

    @property
    def span(self) -> float:
        """Kích thước lớn nhất của giàn (dùng để chọn tỉ lệ vẽ)."""
        if not self.nodes:
            return 1.0
        xs = [n.x for n in self.nodes]
        ys = [n.y for n in self.nodes]
        return max(max(xs) - min(xs), max(ys) - min(ys), 1.0)

    def validate(self) -> None:
        """Kiểm tra dữ liệu; ném TrussError với câu giải thích cụ thể."""
        if len(self.nodes) < 2:
            raise TrussError("Cần ít nhất 2 nút.")
        if not self.members:
            raise TrussError("Chưa có thanh nào.")
        if not self.E > 0:
            raise TrussError("Mô đun đàn hồi E phải lớn hơn 0.")
        used = set()
        for m in self.members:
            if m.start is m.end:
                raise TrussError(f"Thanh {m.id} có hai đầu trùng một nút.")
            if m.length < 1e-9:
                raise TrussError(f"Thanh {m.id} (nút {m.start.id}-{m.end.id}) có chiều dài bằng 0.")
            if not m.area > 0:
                raise TrussError(f"Thanh {m.id}: diện tích A phải lớn hơn 0.")
            if not m.allowable > 0:
                raise TrussError(f"Thanh {m.id}: ứng suất cho phép [σ] phải lớn hơn 0.")
            used.update((m.start.id, m.end.id))
        for n in self.nodes:
            if n.id not in used:
                raise TrussError(f"Nút {n.id} chưa được nối với thanh nào.")
        if not self.supports:
            raise TrussError("Chưa có liên kết ngoài (gối) nào.")

    # ---------- lưu / mở ----------
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "E": self.E,
            "nodes": [{"x": n.x, "y": n.y} for n in self.nodes],
            "members": [{"start": m.start.id, "end": m.end.id, "area": m.area,
                         "allowable": m.allowable} for m in self.members],
            "supports": [{"node": s.node.id, "type": s.type.name} for s in self.supports],
            "loads": [{"node": l.node.id, "fx": l.fx, "fy": l.fy} for l in self.loads],
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Truss":
        try:
            t = cls(E=float(data.get("E", 200.0)), name=str(data.get("name", "")))
            for nd in data.get("nodes", []):
                t.add_node(nd["x"], nd["y"])
            for m in data.get("members", []):
                t.add_member(int(m["start"]), int(m["end"]), m["area"], m["allowable"])
            for s in data.get("supports", []):
                t.add_support(int(s["node"]), SupportType[s["type"]])
            for l in data.get("loads", []):
                t.add_load(int(l["node"]), l["fx"], l["fy"])
            return t
        except (KeyError, TypeError, ValueError) as e:
            raise TrussError(f"File dữ liệu không đúng định dạng ({e!r}).") from e

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "Truss":
        try:
            with open(path, "r", encoding="utf-8") as f:
                return cls.from_dict(json.load(f))
        except (OSError, json.JSONDecodeError) as e:
            raise TrussError(f"Không đọc được file: {e}") from e
