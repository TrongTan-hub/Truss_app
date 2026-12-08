"""TrussCanvas: khung vẽ matplotlib nhúng trong Tkinter, có tùy chọn hiển thị và rê chuột xem thanh."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from . import theme
from .models import Truss
from .plotting import PlotOptions, TrussPlotter
from .solver import TrussResult


class TrussCanvas(ttk.Frame):
    def __init__(self, master, on_hover: Optional[Callable[[Optional[int]], None]] = None):
        super().__init__(master, style="Card.TFrame")
        self.on_hover = on_hover
        self.truss: Optional[Truss] = None
        self.result: Optional[TrussResult] = None
        self.highlight: Optional[int] = None
        self._hover_id: Optional[int] = None

        # thanh tùy chọn phía trên hình
        bar = ttk.Frame(self, style="Card.TFrame", padding=(10, 6))
        bar.pack(fill="x")
        ttk.Label(bar, text="Mô hình & kết quả", style="Section.TLabel").pack(side="left")
        self.var_values = tk.BooleanVar(value=True)
        self.var_deform = tk.BooleanVar(value=False)
        self.var_scale = tk.DoubleVar(value=1.0)
        self.scale = ttk.Scale(bar, from_=0.3, to=3.0, variable=self.var_scale, length=110,
                               command=lambda v: self._redraw_if_deformed())
        self.scale.pack(side="right")
        ttk.Label(bar, text="Phóng đại:", style="Card.TLabel").pack(side="right", padx=(10, 4))
        ttk.Checkbutton(bar, text="Hình biến dạng", variable=self.var_deform,
                        command=self.redraw).pack(side="right", padx=8)
        ttk.Checkbutton(bar, text="Giá trị lực", variable=self.var_values,
                        command=self.redraw).pack(side="right", padx=8)

        self.fig = Figure(figsize=(7, 4.6), dpi=100, facecolor=theme.CARD)
        self.ax = self.fig.add_subplot(111)
        self.fig.subplots_adjust(left=0.06, right=0.985, top=0.97, bottom=0.10)
        self.plotter = TrussPlotter(self.ax)
        self.mpl = FigureCanvasTkAgg(self.fig, master=self)
        self.mpl.get_tk_widget().pack(fill="both", expand=True)
        self.mpl.mpl_connect("motion_notify_event", self._on_motion)
        self.redraw()

    # ---------------------------------------------------------------
    def show(self, truss: Optional[Truss], result: Optional[TrussResult] = None) -> None:
        self.truss, self.result = truss, result
        self.highlight = None
        self.redraw()

    def set_highlight(self, member_id: Optional[int]) -> None:
        self.highlight = member_id
        self.redraw()

    def options(self) -> PlotOptions:
        return PlotOptions(show_values=self.var_values.get(), show_deformed=self.var_deform.get(),
                           deform_factor=float(self.var_scale.get()), highlight=self.highlight)

    def redraw(self) -> None:
        self.plotter.draw(self.truss, self.result, self.options())
        self.mpl.draw_idle()

    def _redraw_if_deformed(self) -> None:
        if self.var_deform.get() and self.result is not None:
            self.redraw()

    def save_png(self, path: str) -> None:
        self.fig.savefig(path, dpi=200, facecolor=theme.CARD)

    # ---------------------------------------------------------------
    def _on_motion(self, event) -> None:
        if self.truss is None or event.inaxes is not self.ax or event.xdata is None:
            new = None
        else:
            new = TrussPlotter.pick_member(self.truss, event.xdata, event.ydata)
        if new != self._hover_id:
            self._hover_id = new
            if self.on_hover:
                self.on_hover(new)
