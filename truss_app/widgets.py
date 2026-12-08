"""Widget dùng lại: bảng nhập liệu cho phép nhấp đúp để sửa trực tiếp từng ô."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional


class EditableTable(ttk.Frame):
    """
    columns: danh sách dict {key, title, width, default, choices(tùy chọn)}.
    auto_index=True: cột đầu là số thứ tự tự đánh, người dùng không sửa.
    on_change: hàm được gọi mỗi khi dữ liệu bảng thay đổi.
    """

    def __init__(self, master, columns: List[Dict], auto_index: bool = False,
                 on_change: Optional[Callable[[], None]] = None, height: int = 9):
        super().__init__(master, style="Card.TFrame", padding=10)
        self.columns = columns
        self.auto_index = auto_index
        self.on_change = on_change
        self._editor: Optional[tk.Widget] = None

        wrap = ttk.Frame(self, style="Card.TFrame")
        wrap.pack(fill="both", expand=True)
        keys = [c["key"] for c in columns]
        self.tree = ttk.Treeview(wrap, columns=keys, show="headings", height=height, selectmode="browse")
        for c in columns:
            self.tree.heading(c["key"], text=c["title"])
            self.tree.column(c["key"], width=c.get("width", 70), anchor="center", stretch=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        bar = ttk.Frame(self, style="Card.TFrame")
        bar.pack(fill="x", pady=(8, 0))
        ttk.Button(bar, text="+ Thêm dòng", style="Tool.TButton", command=self.add_row).pack(side="left")
        ttk.Button(bar, text="− Xóa dòng", style="Tool.TButton", command=self.delete_selected).pack(side="left", padx=6)
        ttk.Label(bar, text="Nhấp đúp vào ô để sửa", style="Hint.TLabel").pack(side="right")

        self.tree.bind("<Double-1>", self._begin_edit)
        self.tree.bind("<Delete>", lambda e: self.delete_selected())
        self.tree.bind("<Button-1>", lambda e: self._close_editor(), add="+")

    # ---------- thao tác dòng ----------
    def add_row(self, values: Optional[List] = None, notify: bool = True) -> None:
        if values is None:
            values = []
            for c in self.columns:
                ch = c.get("choices")
                values.append(c.get("default", ch[0] if ch else ""))
        iid = self.tree.insert("", "end", values=[str(v) for v in values])
        self._renumber()
        self.tree.selection_set(iid)
        self.tree.see(iid)
        if notify:
            self._notify()

    def delete_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            children = self.tree.get_children()
            if not children:
                return
            sel = (children[-1],)
        self._close_editor()
        for iid in sel:
            self.tree.delete(iid)
        self._renumber()
        self._notify()

    def clear(self) -> None:
        self._close_editor()
        for iid in self.tree.get_children():
            self.tree.delete(iid)

    def set_rows(self, rows: List[List]) -> None:
        self.clear()
        for r in rows:
            self.add_row(r, notify=False)

    def rows(self) -> List[List[str]]:
        """Các dòng dưới dạng chuỗi; bảng không tự đánh số thì bỏ qua dòng trống hoàn toàn."""
        out = []
        for iid in self.tree.get_children():
            vals = [str(v).strip() for v in self.tree.item(iid, "values")]
            data = vals[1:] if self.auto_index else vals
            if self.auto_index or any(data):
                out.append(vals)
        return out

    def _renumber(self) -> None:
        if not self.auto_index:
            return
        key = self.columns[0]["key"]
        for k, iid in enumerate(self.tree.get_children(), 1):
            self.tree.set(iid, key, str(k))

    def _notify(self) -> None:
        if self.on_change:
            self.on_change()

    # ---------- sửa trực tiếp trong ô ----------
    def _begin_edit(self, event) -> None:
        self._close_editor()
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        idx = int(col[1:]) - 1
        if self.auto_index and idx == 0:
            return
        bbox = self.tree.bbox(iid, col)
        if not bbox:
            return
        x, y, w, h = bbox
        spec = self.columns[idx]
        value = str(self.tree.set(iid, spec["key"]))

        if spec.get("choices"):
            ed = ttk.Combobox(self.tree, values=spec["choices"], state="readonly")
            ed.set(value)
            ed.bind("<<ComboboxSelected>>", lambda e: commit())
        else:
            ed = ttk.Entry(self.tree, justify="center")
            ed.insert(0, value)
            ed.select_range(0, "end")
            ed.bind("<FocusOut>", lambda e: commit())

        def commit() -> None:
            if self._editor is not ed:
                return
            self.tree.set(iid, spec["key"], ed.get())
            self._close_editor()
            self._notify()

        ed.bind("<Return>", lambda e: commit())
        ed.bind("<Escape>", lambda e: self._close_editor())
        ed.place(x=x, y=y, width=w, height=h)
        ed.focus_set()
        self._editor = ed

    def _close_editor(self) -> None:
        if self._editor is not None:
            ed, self._editor = self._editor, None
            ed.destroy()
