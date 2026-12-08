"""
TrussPlotter: vẽ mô hình giàn và kết quả lên một matplotlib Axes.
Không phụ thuộc Tkinter nên có thể dùng độc lập (ví dụ lưu hình bằng backend Agg).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon

from . import theme
from .models import SupportType, Truss
from .solver import TrussResult


@dataclass
class PlotOptions:
    show_values: bool = True
    show_deformed: bool = False
    deform_factor: float = 1.0           # 1.0 = độ phóng đại tự động
    highlight: Optional[int] = None      # id thanh đang được chọn


class TrussPlotter:
    def __init__(self, ax):
        self.ax = ax
        self._centroid = (0.0, 0.0)

    # ---------------------------------------------------------------
    def draw(self, truss: Optional[Truss], result: Optional[TrussResult] = None,
             opts: Optional[PlotOptions] = None) -> None:
        opts = opts or PlotOptions()
        ax = self.ax
        ax.clear()
        ax.set_facecolor(theme.CARD)
        if truss is None or not truss.nodes:
            ax.text(0.5, 0.5, "Thêm nút và thanh ở bảng bên trái\nđể xem mô hình giàn",
                    transform=ax.transAxes, ha="center", va="center",
                    color=theme.MUTED, fontsize=12)
            ax.set_axis_off()
            return
        ax.set_axis_on()
        span = truss.span
        self._centroid = (sum(n.x for n in truss.nodes) / len(truss.nodes),
                          sum(n.y for n in truss.nodes) / len(truss.nodes))

        if opts.highlight:
            self._draw_highlight(truss, opts.highlight)
        self._draw_members(truss, result, opts, span)
        if result is not None and opts.show_deformed:
            self._draw_deformed(truss, result, opts, span)
        for s in truss.supports:
            self._draw_support(s.node.x, s.node.y, s.type, span * 0.035)
        self._draw_loads(truss, span)
        if result is not None:
            self._draw_reactions(truss, result, span)
        self._draw_nodes(truss)
        self._finish_axes(truss, result, opts, span)

    # ---------------------------------------------------------------
    def _draw_highlight(self, truss: Truss, member_id: Optional[int]) -> None:
        if not member_id or member_id > len(truss.members):
            return
        m = truss.members[member_id - 1]
        self.ax.plot([m.start.x, m.end.x], [m.start.y, m.end.y], color="#FDE68A",
                     lw=12, solid_capstyle="round", zorder=1)

    def _draw_members(self, truss, result, opts, span) -> None:
        ax = self.ax
        max_force = max([abs(r.force) for r in result.members] + [1e-9]) if result else 1.0
        for m in truss.members:
            color, lw, ls = "#374151", 2.6, "-"
            label = f"T{m.id}"
            if result is not None:
                r = result.of(m.id)
                color = {"Kéo": theme.TENSION, "Nén": theme.COMPRESSION}.get(r.kind, theme.ZERO)
                lw = 2.4 + 3.2 * abs(r.force) / max_force
                if not r.ok:
                    ls = (0, (4, 2))
                if opts.show_values:
                    label = f"T{m.id}: {r.force:+.2f}" + (" ✗" if not r.ok else "")
            ax.plot([m.start.x, m.end.x], [m.start.y, m.end.y], color=color, lw=lw,
                    ls=ls, solid_capstyle="round", zorder=2)
            # nhãn đặt lệch khỏi thanh theo phương pháp tuyến để không đè lên thanh
            mx, my = (m.start.x + m.end.x) / 2, (m.start.y + m.end.y) / 2
            nx, ny = -m.dy / m.length, m.dx / m.length
            off = span * 0.032
            ax.text(mx + nx * off, my + ny * off, label, fontsize=8, ha="center", va="center",
                    color=color if result is not None else theme.MUTED, fontweight="bold", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

    def _draw_deformed(self, truss, result, opts, span) -> None:
        umax = float(np.max(np.abs(result.displacements)))
        if umax < 1e-12:
            return
        scale = 0.08 * span / umax * opts.deform_factor
        for m in truss.members:
            p = result.displacements
            x1 = m.start.x + p[m.start.id - 1, 0] * scale
            y1 = m.start.y + p[m.start.id - 1, 1] * scale
            x2 = m.end.x + p[m.end.id - 1, 0] * scale
            y2 = m.end.y + p[m.end.id - 1, 1] * scale
            self.ax.plot([x1, x2], [y1, y2], color=theme.DEFORM, lw=1.8, ls="--", zorder=3)

    # ---------- gối ----------
    def _draw_support(self, x: float, y: float, stype: SupportType, w: float) -> None:
        ax = self.ax
        green_f, green_e = "#D1FAE5", theme.REACTION
        rolling = stype is not SupportType.PIN
        h = w * (0.8 if rolling else 1.0)
        r = w * 0.16
        # hình học trong hệ cục bộ: thân gối hướng xuống dưới nút
        tri = [(0, 0), (-0.7 * w, -h), (0.7 * w, -h)]
        ground_y = -h - (2 * r if rolling else 0)
        circles = [(-0.38 * w, -h - r), (0.38 * w, -h - r)] if rolling else []
        hatch = [((xx, ground_y), (xx - 0.28 * w, ground_y - 0.28 * w))
                 for xx in np.linspace(-0.95 * w, 0.95 * w, 6)]
        ground = ((-1.05 * w, ground_y), (1.05 * w, ground_y))

        if stype is SupportType.ROLLER_Y:      # trượt đứng: xoay thân gối sang bên trái nút
            rot = lambda p: (p[1], -p[0])
        else:
            rot = lambda p: p
        G = lambda p: (x + rot(p)[0], y + rot(p)[1])

        ax.add_patch(Polygon([G(p) for p in tri], closed=True, fc=green_f, ec=green_e, lw=1.6, zorder=3))
        for c in circles:
            cx, cy = G(c)
            ax.add_patch(Circle((cx, cy), r, fc="white", ec=green_e, lw=1.4, zorder=3))
        ax.plot(*zip(G(ground[0]), G(ground[1])), color=green_e, lw=1.8, zorder=3)
        for a, b in hatch:
            ax.plot(*zip(G(a), G(b)), color=green_e, lw=1.0, zorder=3)

    # ---------- tải, phản lực ----------
    def _arrow(self, x, y, dx, dy, length, color, label, label_color=None) -> None:
        """
        Vẽ mũi tên lực tại nút (x, y). Có hai cách đặt: đầu mũi tên chạm vào nút (đến từ phía sau)
        hoặc mũi tên đi ra khỏi nút. Chọn cách nào đưa mũi tên ra xa tâm giàn hơn để không đè lên thanh.
        """
        norm = math.hypot(dx, dy)
        if norm < 1e-12:
            return
        ux, uy = dx / norm, dy / norm
        cx, cy = self._centroid
        ax_, ay_ = x - ux * length, y - uy * length      # phương án 1: đến từ phía sau
        bx_, by_ = x + ux * length, y + uy * length      # phương án 2: đi ra khỏi nút
        if math.hypot(bx_ - cx, by_ - cy) > math.hypot(ax_ - cx, ay_ - cy) + 1e-9:
            self.ax.annotate("", xy=(bx_, by_), xytext=(x, y), zorder=7,
                             arrowprops=dict(arrowstyle="-|>", color=color, lw=2.2,
                                             shrinkA=9, shrinkB=0, mutation_scale=16))
            lx, ly = bx_ + ux * length * 0.14, by_ + uy * length * 0.14
        else:
            self.ax.annotate("", xy=(x, y), xytext=(ax_, ay_), zorder=7,
                             arrowprops=dict(arrowstyle="-|>", color=color, lw=2.2,
                                             shrinkA=0, shrinkB=9, mutation_scale=16))
            lx, ly = ax_ - ux * length * 0.14, ay_ - uy * length * 0.14
        self.ax.text(lx, ly, label, fontsize=8.5, color=label_color or color, fontweight="bold",
                     zorder=8, ha="center", va="center",
                     bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

    def _draw_loads(self, truss: Truss, span: float) -> None:
        fmax = max([math.hypot(l.fx, l.fy) for l in truss.loads] + [1e-9])
        for ld in truss.loads:
            f = math.hypot(ld.fx, ld.fy)
            if f < 1e-12:
                continue
            length = span * (0.08 + 0.10 * f / fmax)
            self._arrow(ld.node.x, ld.node.y, ld.fx, ld.fy, length, theme.LOAD,
                        f"({ld.fx:g}; {ld.fy:g}) kN", "#B45309")

    def _draw_reactions(self, truss: Truss, result: TrussResult, span: float) -> None:
        comps: List[Tuple[int, float, float]] = []
        for nid, (rx, ry) in result.reactions.items():
            if abs(rx) > 1e-6:
                comps.append((nid, rx, 0.0))
            if abs(ry) > 1e-6:
                comps.append((nid, 0.0, ry))
        rmax = max([math.hypot(a, b) for _, a, b in comps] + [1e-9])
        for nid, rx, ry in comps:
            node = truss.node(nid)
            length = span * (0.08 + 0.10 * math.hypot(rx, ry) / rmax)
            name = f"Rx = {rx:+.2f}" if abs(rx) > 0 else f"Ry = {ry:+.2f}"
            self._arrow(node.x, node.y, rx, ry, length, theme.REACTION, name + " kN", "#047857")

    def _draw_nodes(self, truss: Truss) -> None:
        ax = self.ax
        ax.scatter([n.x for n in truss.nodes], [n.y for n in truss.nodes], s=330, c="white",
                   edgecolors=theme.NAVY, linewidths=1.8, zorder=9)
        for n in truss.nodes:
            ax.text(n.x, n.y, str(n.id), fontsize=8.5, fontweight="bold", color=theme.NAVY,
                    ha="center", va="center", zorder=10)

    # ---------- khung ----------
    def _finish_axes(self, truss, result, opts, span) -> None:
        ax = self.ax
        xs = [n.x for n in truss.nodes]
        ys = [n.y for n in truss.nodes]
        pad = span * 0.30
        ax.set_xlim(min(xs) - pad, max(xs) + pad)
        ax.set_ylim(min(ys) - pad, max(ys) + pad)
        ax.set_aspect("equal")
        ax.grid(True, color="#E5E9F2", lw=0.8)
        ax.set_axisbelow(True)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(labelsize=8, colors=theme.MUTED, length=0)
        ax.set_xlabel("x (m)", fontsize=8, color=theme.MUTED)
        ax.set_ylabel("y (m)", fontsize=8, color=theme.MUTED)

        handles = []
        if result is not None:
            handles += [Line2D([0], [0], color=theme.TENSION, lw=3, label="Thanh kéo"),
                        Line2D([0], [0], color=theme.COMPRESSION, lw=3, label="Thanh nén"),
                        Line2D([0], [0], color=theme.ZERO, lw=3, label="Không chịu lực")]
            if result.failed:
                handles.append(Line2D([0], [0], color="#374151", lw=3, ls=(0, (4, 2)), label="Không đạt bền ✗"))
            handles.append(Line2D([0], [0], color=theme.REACTION, lw=3, label="Phản lực"))
            if opts.show_deformed:
                handles.append(Line2D([0], [0], color=theme.DEFORM, lw=2, ls="--", label="Hình biến dạng (phóng đại)"))
        if truss.loads:
            handles.append(Line2D([0], [0], color=theme.LOAD, lw=3, label="Tải trọng"))
        if handles:
            ax.legend(handles=handles, loc="upper right", fontsize=8, frameon=True,
                      framealpha=0.92, edgecolor=theme.BORDER)

    # ---------------------------------------------------------------
    @staticmethod
    def pick_member(truss: Truss, x: float, y: float) -> Optional[int]:
        """Trả về id thanh gần điểm (x, y) nhất (trong ngưỡng), dùng cho rê chuột."""
        tol = truss.span * 0.03
        best, best_d = None, tol
        for m in truss.members:
            L2 = m.dx ** 2 + m.dy ** 2
            if L2 < 1e-12:
                continue
            t = max(0.0, min(1.0, ((x - m.start.x) * m.dx + (y - m.start.y) * m.dy) / L2))
            d = math.hypot(x - (m.start.x + t * m.dx), y - (m.start.y + t * m.dy))
            if d < best_d:
                best, best_d = m.id, d
        return best
