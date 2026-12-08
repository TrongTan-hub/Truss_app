"""
Cửa sổ chính (View + Controller): nối bảng nhập liệu -> Truss -> TrussSolver -> hiển thị.

    TrussApp
      ├─ EditableTable x4  (Nút, Thanh, Liên kết, Tải trọng)
      ├─ TrussCanvas       (vẽ mô hình/kết quả)
      └─ 2 bảng kết quả    (phản lực, ứng lực từng thanh) + biểu ngữ kết luận
"""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional

from . import theme
from .canvas import TrussCanvas
from .examples import EXAMPLES
from .models import SupportType, Truss, TrussError
from .solver import TrussResult, TrussSolver
from .widgets import EditableTable

DEFAULT_STATUS = "Rê chuột lên một thanh để xem thông tin · F5: tính toán · Ctrl+S: lưu · Ctrl+O: mở"


class TrussApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Phân tích giàn phẳng")
        self.geometry("1400x860")
        self.minsize(1150, 700)
        theme.apply_theme(self)

        self.truss: Optional[Truss] = None
        self.result: Optional[TrussResult] = None
        self.truss_name = ""
        self._loading = False
        self._preview_job = None
        self.var_E = tk.StringVar(value="200")
        self.var_status = tk.StringVar(value=DEFAULT_STATUS)
        self.var_example = tk.StringVar()

        self._build_header()
        self._build_toolbar()
        self._build_status()
        self._build_body()
        self.var_E.trace_add("write", lambda *a: self._on_data_change())

        self.bind_all("<F5>", lambda e: self.calculate())
        self.bind_all("<Control-s>", lambda e: self.save_file())
        self.bind_all("<Control-o>", lambda e: self.open_file())

        first = next(iter(EXAMPLES))
        self.var_example.set(first)
        self.load_truss(EXAMPLES[first]())

    # =================== dựng giao diện ===================
    def _build_header(self) -> None:
        bar = tk.Frame(self, bg=theme.NAVY, padx=18, pady=10)
        bar.pack(fill="x")
        tk.Label(bar, text="PHÂN TÍCH GIÀN PHẲNG", bg=theme.NAVY, fg="white",
                 font=theme.FONT_TITLE).pack(side="left")
        tk.Label(bar, text="  Phương pháp ma trận độ cứng  ·  Bài tập lớn HK261", bg=theme.NAVY,
                 fg="#93A4C3", font=("Segoe UI", 10)).pack(side="left", pady=(6, 0))

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self, padding=(14, 10, 14, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="Mở file", style="Tool.TButton", command=self.open_file).pack(side="left")
        ttk.Button(bar, text="Lưu file", style="Tool.TButton", command=self.save_file).pack(side="left", padx=6)
        ttk.Button(bar, text="Xuất ảnh PNG", style="Tool.TButton", command=self.export_png).pack(side="left")
        ttk.Label(bar, text="   Ví dụ mẫu:").pack(side="left")
        cb = ttk.Combobox(bar, textvariable=self.var_example, values=list(EXAMPLES), state="readonly", width=26)
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self.load_truss(EXAMPLES[self.var_example.get()]()))
        ttk.Button(bar, text="▶  TÍNH TOÁN  (F5)", style="Accent.TButton", command=self.calculate).pack(side="right")

    def _build_status(self) -> None:
        ttk.Label(self, textvariable=self.var_status, style="Status.TLabel", anchor="w").pack(side="bottom", fill="x")

    def _build_body(self) -> None:
        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=14, pady=(4, 10))

        left = ttk.Frame(pane, width=450)
        left.pack_propagate(False)
        right = ttk.Frame(pane)
        pane.add(left, weight=0)
        pane.add(right, weight=1)

        # ---- bên trái: các bảng nhập ----
        nb = ttk.Notebook(left)
        nb.pack(fill="both", expand=True)
        ch = self._on_data_change
        self.t_nodes = EditableTable(nb, [
            {"key": "id", "title": "Nút", "width": 50},
            {"key": "x", "title": "x (m)", "width": 100, "default": "0"},
            {"key": "y", "title": "y (m)", "width": 100, "default": "0"},
        ], auto_index=True, on_change=ch, height=12)
        self.t_members = EditableTable(nb, [
            {"key": "id", "title": "Thanh", "width": 50},
            {"key": "a", "title": "Nút đầu", "width": 60, "default": "1"},
            {"key": "b", "title": "Nút cuối", "width": 60, "default": "2"},
            {"key": "A", "title": "A (cm²)", "width": 70, "default": "10"},
            {"key": "s", "title": "[σ] (MPa)", "width": 75, "default": "160"},
        ], auto_index=True, on_change=ch, height=12)
        self.t_supports = EditableTable(nb, [
            {"key": "n", "title": "Nút", "width": 50, "default": "1"},
            {"key": "t", "title": "Loại liên kết", "width": 230, "choices": [t.label for t in SupportType]},
        ], on_change=ch, height=12)
        self.t_loads = EditableTable(nb, [
            {"key": "n", "title": "Nút", "width": 50, "default": "1"},
            {"key": "fx", "title": "Fx (kN)", "width": 100, "default": "0"},
            {"key": "fy", "title": "Fy (kN)", "width": 100, "default": "-10"},
        ], on_change=ch, height=12)
        for tab, name in [(self.t_nodes, "① Nút"), (self.t_members, "② Thanh"),
                          (self.t_supports, "③ Liên kết"), (self.t_loads, "④ Tải trọng")]:
            nb.add(tab, text=name)

        mat = ttk.Frame(left, style="Card.TFrame", padding=10)
        mat.pack(fill="x", pady=(8, 0))
        ttk.Label(mat, text="Vật liệu", style="Section.TLabel").pack(side="left")
        ttk.Label(mat, text="Mô đun đàn hồi E (GPa):", style="Card.TLabel").pack(side="left", padx=(16, 6))
        ttk.Entry(mat, textvariable=self.var_E, width=9, justify="center").pack(side="left")
        ttk.Label(mat, text="(thép ≈ 200)", style="Hint.TLabel").pack(side="left", padx=8)

        # ---- bên phải: hình + kết quả ----
        vpane = ttk.PanedWindow(right, orient="vertical")
        vpane.pack(fill="both", expand=True)
        self.canvas = TrussCanvas(vpane, on_hover=self._on_hover)
        vpane.add(self.canvas, weight=3)
        vpane.add(self._build_results(vpane), weight=1)

    def _build_results(self, parent) -> ttk.Frame:
        box = ttk.Frame(parent, style="Card.TFrame", padding=10)
        self.banner = tk.Label(box, anchor="w", padx=12, pady=7, font=theme.FONT_BOLD)
        self.banner.pack(fill="x")
        row = ttk.Frame(box, style="Card.TFrame")
        row.pack(fill="both", expand=True, pady=(8, 0))

        # phản lực
        rbox = ttk.Frame(row, style="Card.TFrame")
        rbox.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(rbox, text="Phản lực", style="Section.TLabel").pack(anchor="w", pady=(0, 3))
        self.tree_react = ttk.Treeview(rbox, columns=("n", "rx", "ry"), show="headings", height=5)
        for k, t, w in [("n", "Nút", 50), ("rx", "Rx (kN)", 85), ("ry", "Ry (kN)", 85)]:
            self.tree_react.heading(k, text=t)
            self.tree_react.column(k, width=w, anchor="center", stretch=False)
        self.tree_react.pack(fill="y", expand=True)

        # ứng lực
        mbox = ttk.Frame(row, style="Card.TFrame")
        mbox.pack(side="left", fill="both", expand=True)
        ttk.Label(mbox, text="Ứng lực và kiểm tra bền", style="Section.TLabel").pack(anchor="w", pady=(0, 3))
        cols = [("id", "Thanh", 55), ("nodes", "Nút", 60), ("N", "N (kN)", 85), ("kind", "Loại", 110),
                ("sigma", "σ (MPa)", 80), ("allow", "[σ] (MPa)", 80), ("util", "Sử dụng", 75), ("ok", "Kết luận", 90)]
        wrap = ttk.Frame(mbox, style="Card.TFrame")
        wrap.pack(fill="both", expand=True)
        self.tree_mem = ttk.Treeview(wrap, columns=[c[0] for c in cols], show="headings", height=5,
                                     selectmode="browse")
        for k, t, w in cols:
            self.tree_mem.heading(k, text=t)
            self.tree_mem.column(k, width=w, anchor="center", stretch=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree_mem.yview)
        self.tree_mem.configure(yscrollcommand=sb.set)
        self.tree_mem.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree_mem.tag_configure("tension", foreground=theme.TENSION)
        self.tree_mem.tag_configure("comp", foreground=theme.COMPRESSION)
        self.tree_mem.tag_configure("zero", foreground=theme.MUTED)
        self.tree_mem.tag_configure("fail", background=theme.BAD_BG, foreground=theme.BAD_FG)
        self.tree_mem.bind("<<TreeviewSelect>>", self._on_select_member)
        self._clear_results()
        return box

    # =================== dữ liệu <-> bảng ===================
    @staticmethod
    def _num(text: str, what: str) -> float:
        s = str(text).strip().replace(",", ".")
        if not s:
            raise TrussError(f"Chưa nhập {what}.")
        try:
            return float(s)
        except ValueError:
            raise TrussError(f"“{text}” ở {what} không phải là số.") from None

    @classmethod
    def _int(cls, text: str, what: str) -> int:
        v = cls._num(text, what)
        if v != int(v):
            raise TrussError(f"{what} phải là số nguyên (đang là {text}).")
        return int(v)

    def _collect_truss(self) -> Truss:
        t = Truss(E=self._num(self.var_E.get(), "mô đun E"), name=self.truss_name)
        for r in self.t_nodes.rows():
            t.add_node(self._num(r[1], f"x của nút {r[0]}"), self._num(r[2], f"y của nút {r[0]}"))
        for r in self.t_members.rows():
            t.add_member(self._int(r[1], f"nút đầu của thanh {r[0]}"),
                         self._int(r[2], f"nút cuối của thanh {r[0]}"),
                         self._num(r[3], f"diện tích của thanh {r[0]}"),
                         self._num(r[4], f"[σ] của thanh {r[0]}"))
        for r in self.t_supports.rows():
            t.add_support(self._int(r[0], "nút của liên kết"), SupportType.from_label(r[1]))
        for r in self.t_loads.rows():
            t.add_load(self._int(r[0], "nút chịu tải"), self._num(r[1], f"Fx tại nút {r[0]}"),
                       self._num(r[2], f"Fy tại nút {r[0]}"))
        return t

    def load_truss(self, truss: Truss) -> None:
        self._loading = True
        self.truss_name = truss.name
        self.var_E.set(f"{truss.E:g}")
        self.t_nodes.set_rows([[n.id, f"{n.x:g}", f"{n.y:g}"] for n in truss.nodes])
        self.t_members.set_rows([[m.id, m.start.id, m.end.id, f"{m.area:g}", f"{m.allowable:g}"]
                                 for m in truss.members])
        self.t_supports.set_rows([[s.node.id, s.type.label] for s in truss.supports])
        self.t_loads.set_rows([[l.node.id, f"{l.fx:g}", f"{l.fy:g}"] for l in truss.loads])
        self._loading = False
        self.truss, self.result = truss, None
        self._clear_results()
        self.canvas.show(truss)
        self.title("Phân tích giàn phẳng" + (f" — {truss.name}" if truss.name else ""))
        self._status(f"Đã nạp: {truss.name or 'bài toán'} ({len(truss.nodes)} nút, {len(truss.members)} thanh). "
                     "Bấm TÍNH TOÁN (F5) để giải.")

    # =================== sự kiện ===================
    def _on_data_change(self) -> None:
        if self._loading:
            return
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(150, self._preview)

    def _preview(self) -> None:
        """Vẽ lại mô hình ngay khi dữ liệu đổi (kết quả cũ bị hủy)."""
        self._preview_job = None
        try:
            t = self._collect_truss()
        except TrussError as e:
            self._status(f"⚠ {e}")
            return
        self.truss, self.result = t, None
        self._clear_results()
        self.canvas.show(t)
        self._status(f"Mô hình: {len(t.nodes)} nút, {len(t.members)} thanh, "
                     f"{len(t.supports)} liên kết, {len(t.loads)} tải. Bấm TÍNH TOÁN (F5) để giải.")

    def _on_hover(self, member_id: Optional[int]) -> None:
        if member_id is None or self.truss is None or member_id > len(self.truss.members):
            self._status(DEFAULT_STATUS)
            return
        m = self.truss.members[member_id - 1]
        txt = f"Thanh {m.id} (nút {m.start.id}–{m.end.id}): L = {m.length:.3f} m, A = {m.area:g} cm², [σ] = {m.allowable:g} MPa"
        if self.result is not None:
            r = self.result.of(m.id)
            txt += (f"  |  N = {r.force:+.3f} kN ({r.kind}), σ = {r.stress:+.2f} MPa, "
                    f"sử dụng {r.utilization * 100:.1f}% → {'ĐẠT' if r.ok else 'KHÔNG ĐẠT'}")
        self._status(txt)

    def _on_select_member(self, event=None) -> None:
        sel = self.tree_mem.selection()
        if sel:
            self.canvas.set_highlight(int(self.tree_mem.item(sel[0], "values")[0]))

    def _status(self, text: str) -> None:
        self.var_status.set(text)

    # =================== tính toán ===================
    def calculate(self) -> None:
        if self._preview_job:
            self.after_cancel(self._preview_job)
            self._preview_job = None
        try:
            truss = self._collect_truss()
            result = TrussSolver(truss).solve()
        except TrussError as e:
            self._status(f"✘ {e}")
            messagebox.showerror("Không thể tính toán", str(e))
            return
        self.truss, self.result = truss, result
        self.canvas.show(truss, result)
        self._fill_results(result)
        self._status(f"Đã tính xong · chuyển vị nút lớn nhất {result.max_displacement * 1000:.3f} mm.")

    def _clear_results(self) -> None:
        for tree in (self.tree_react, self.tree_mem):
            tree.delete(*tree.get_children())
        self.banner.configure(text="Chưa có kết quả — nhập dữ liệu rồi bấm TÍNH TOÁN (F5).",
                              bg="#E8EDF7", fg=theme.NAVY)

    def _fill_results(self, res: TrussResult) -> None:
        self._clear_results()
        for nid, (rx, ry) in sorted(res.reactions.items()):
            self.tree_react.insert("", "end", values=(nid, f"{rx:+.3f}", f"{ry:+.3f}"))
        for r in res.members:
            m = r.member
            tag = "fail" if not r.ok else {"Kéo": "tension", "Nén": "comp"}.get(r.kind, "zero")
            self.tree_mem.insert("", "end", tags=(tag,), values=(
                m.id, f"{m.start.id}–{m.end.id}", f"{r.force:+.3f}", r.kind, f"{r.stress:+.2f}",
                f"{m.allowable:g}", f"{r.utilization * 100:.1f}%", "ĐẠT" if r.ok else "KHÔNG ĐẠT"))
        if res.all_ok:
            w = res.worst
            self.banner.configure(
                text=f"✔  Tất cả {len(res.members)} thanh đạt điều kiện bền  ·  thanh T{w.member.id} làm việc "
                     f"nặng nhất ({w.utilization * 100:.1f}% ứng suất cho phép)",
                bg=theme.OK_BG, fg=theme.OK_FG)
        else:
            ids = ", ".join(f"T{r.member.id}" for r in res.failed)
            self.banner.configure(
                text=f"✘  {len(res.failed)} thanh KHÔNG đạt bền: {ids}  ·  cần tăng tiết diện hoặc giảm tải",
                bg=theme.BAD_BG, fg=theme.BAD_FG)

    # =================== file ===================
    def open_file(self) -> None:
        path = filedialog.askopenfilename(title="Mở bài toán", filetypes=[("Bài toán giàn (JSON)", "*.json")])
        if not path:
            return
        try:
            self.load_truss(Truss.load(path))
        except TrussError as e:
            messagebox.showerror("Không mở được file", str(e))

    def save_file(self) -> None:
        try:
            t = self._collect_truss()
        except TrussError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        path = filedialog.asksaveasfilename(title="Lưu bài toán", defaultextension=".json",
                                            filetypes=[("Bài toán giàn (JSON)", "*.json")])
        if path:
            t.save(path)
            self._status(f"Đã lưu: {path}")

    def export_png(self) -> None:
        path = filedialog.asksaveasfilename(title="Xuất ảnh", defaultextension=".png",
                                            filetypes=[("Ảnh PNG", "*.png")])
        if path:
            self.canvas.save_png(path)
            self._status(f"Đã xuất ảnh: {path}")


def run() -> None:
    TrussApp().mainloop()
