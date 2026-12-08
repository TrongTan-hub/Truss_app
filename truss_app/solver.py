"""
Bộ giải (Controller/Service): phương pháp ma trận độ cứng cho giàn phẳng.

    TrussSolver(truss).solve()  ->  TrussResult

Các bước (mỗi bước là một phương thức riêng để dễ đọc, dễ kiểm thử):
    1. _assemble_stiffness : ghép ma trận độ cứng toàn giàn K
    2. _assemble_loads     : lập vector tải F
    3. _boundary           : tách bậc tự do bị chặn (fixed) / tự do (free)
    4. _check_stability    : phát hiện hệ biến hình bằng hạng ma trận
    5. giải K_ff u_f = F_f ;  phản lực R = K u - F
    6. _member_results     : lực dọc N, ứng suất sigma, kiểm tra bền
Không có dòng nào của file này phụ thuộc vào giao diện.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from .models import Member, Truss, TrussError

ZERO_FORCE_TOL = 1e-6  # kN: |N| nhỏ hơn mức này coi là thanh không chịu lực


@dataclass
class MemberResult:
    member: Member
    force: float    # kN, > 0 là kéo, < 0 là nén
    stress: float   # MPa

    @property
    def kind(self) -> str:
        if self.force > ZERO_FORCE_TOL:
            return "Kéo"
        if self.force < -ZERO_FORCE_TOL:
            return "Nén"
        return "Không chịu lực"

    @property
    def utilization(self) -> float:
        """Hệ số sử dụng = |sigma| / [sigma]; > 1 là không đạt bền."""
        return abs(self.stress) / self.member.allowable

    @property
    def ok(self) -> bool:
        return abs(self.stress) <= self.member.allowable


@dataclass
class TrussResult:
    displacements: np.ndarray                    # (n, 2): u, v của từng nút [m]
    reactions: Dict[int, Tuple[float, float]]    # id nút -> (Rx, Ry) [kN]
    members: List[MemberResult]

    @property
    def all_ok(self) -> bool:
        return all(r.ok for r in self.members)

    @property
    def failed(self) -> List[MemberResult]:
        return [r for r in self.members if not r.ok]

    @property
    def worst(self) -> MemberResult:
        return max(self.members, key=lambda r: r.utilization)

    @property
    def max_displacement(self) -> float:
        return float(np.max(np.hypot(self.displacements[:, 0], self.displacements[:, 1])))

    def of(self, member_id: int) -> MemberResult:
        return self.members[member_id - 1]


class TrussSolver:
    def __init__(self, truss: Truss):
        self.truss = truss

    # ---------------------------------------------------------------
    def solve(self) -> TrussResult:
        t = self.truss
        t.validate()
        K = self._assemble_stiffness()
        F = self._assemble_loads()
        fixed, free = self._boundary()
        self._check_stability(K, fixed, free)

        u = np.zeros(t.n_dof)
        if free:
            u[free] = np.linalg.solve(K[np.ix_(free, free)], F[free])
        R = K @ u - F
        R[np.abs(R) < ZERO_FORCE_TOL] = 0.0     # loại nhiễu làm tròn (~1e-15)

        reactions: Dict[int, Tuple[float, float]] = {}
        fixed_set = set(fixed)
        for node in t.nodes:
            if node.dof_x in fixed_set or node.dof_y in fixed_set:
                rx = R[node.dof_x] if node.dof_x in fixed_set else 0.0
                ry = R[node.dof_y] if node.dof_y in fixed_set else 0.0
                reactions[node.id] = (float(rx), float(ry))

        return TrussResult(u.reshape(-1, 2), reactions, self._member_results(u))

    # ---------------------------------------------------------------
    def _assemble_stiffness(self) -> np.ndarray:
        t = self.truss
        K = np.zeros((t.n_dof, t.n_dof))
        for m in t.members:
            d = m.dofs
            K[np.ix_(d, d)] += m.local_matrix(t.E)   # cộng độ cứng thanh vào đúng vị trí
        return K

    def _assemble_loads(self) -> np.ndarray:
        F = np.zeros(self.truss.n_dof)
        for ld in self.truss.loads:
            F[ld.node.dof_x] += ld.fx
            F[ld.node.dof_y] += ld.fy
        return F

    def _boundary(self) -> Tuple[List[int], List[int]]:
        fixed = set()
        for s in self.truss.supports:
            if s.type.fix_x:
                fixed.add(s.node.dof_x)
            if s.type.fix_y:
                fixed.add(s.node.dof_y)
        fixed_list = sorted(fixed)
        free = [d for d in range(self.truss.n_dof) if d not in fixed]
        return fixed_list, free

    @staticmethod
    def _check_stability(K: np.ndarray, fixed: List[int], free: List[int]) -> None:
        if len(fixed) < 3:
            raise TrussError("Hệ chưa đủ liên kết ngoài: cần tối thiểu 3 thành phần phản lực "
                             f"(hiện có {len(fixed)}).")
        if free:
            Kff = K[np.ix_(free, free)]
            if np.linalg.matrix_rank(Kff) < len(free):
                raise TrussError("Hệ biến hình hoặc liên kết bố trí chưa hợp lý "
                                 "(ma trận độ cứng suy biến). Hãy bổ sung thanh hoặc kiểm tra lại gối.")

    def _member_results(self, u: np.ndarray) -> List[MemberResult]:
        out = []
        for m in self.truss.members:
            N = m.axial_stiffness(self.truss.E) * m.elongation(u)   # định luật Hooke
            if abs(N) < ZERO_FORCE_TOL:
                N = 0.0
            sigma = N / m.area * 10.0                                # kN/cm2 -> MPa
            out.append(MemberResult(m, float(N), float(sigma)))
        return out
