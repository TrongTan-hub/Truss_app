"""Bảng màu và kiểu (style) chung cho giao diện."""
from __future__ import annotations

from tkinter import ttk

# ----- bảng màu -----
BG = "#F1F4F9"        # nền cửa sổ
CARD = "#FFFFFF"      # nền khung nội dung
NAVY = "#14213D"      # thanh tiêu đề
ACCENT = "#2563EB"    # nút chính
ACCENT_DARK = "#1D4ED8"
TEXT = "#1F2937"
MUTED = "#6B7280"
BORDER = "#D5DBE6"

TENSION = "#DC2626"       # thanh kéo
COMPRESSION = "#2563EB"   # thanh nén
ZERO = "#9CA3AF"          # thanh không chịu lực
LOAD = "#F59E0B"          # tải trọng
REACTION = "#059669"      # phản lực / gối
DEFORM = "#7C3AED"        # hình biến dạng
OK_BG, OK_FG = "#DCFCE7", "#166534"
BAD_BG, BAD_FG = "#FEE2E2", "#991B1B"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 17, "bold")


def apply_theme(root) -> ttk.Style:
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=BG)

    style.configure(".", background=BG, foreground=TEXT, font=FONT)
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Card.TLabel", background=CARD)
    style.configure("Hint.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9, "italic"))
    style.configure("Section.TLabel", background=CARD, foreground=NAVY, font=FONT_BOLD)
    style.configure("Status.TLabel", background=NAVY, foreground="#CBD5E1", padding=(10, 4))
    style.configure("TCheckbutton", background=CARD)

    # nút
    style.configure("Tool.TButton", background=CARD, foreground=TEXT, bordercolor=BORDER,
                    padding=(10, 5), focusthickness=0, relief="flat")
    style.map("Tool.TButton", background=[("active", "#E8EEFB")])
    style.configure("Accent.TButton", background=ACCENT, foreground="white", font=FONT_BOLD,
                    padding=(16, 6), bordercolor=ACCENT, focusthickness=0)
    style.map("Accent.TButton", background=[("active", ACCENT_DARK)])

    # tab
    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", background="#DDE4F0", foreground=MUTED, padding=(14, 7), font=FONT_BOLD)
    style.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", ACCENT)])

    # bảng
    style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                    rowheight=27, bordercolor=BORDER, borderwidth=1)
    style.configure("Treeview.Heading", background="#E8EDF7", foreground=NAVY, font=FONT_BOLD,
                    padding=(4, 5), relief="flat")
    style.map("Treeview", background=[("selected", "#DBE7FF")], foreground=[("selected", NAVY)])

    style.configure("TEntry", fieldbackground="white", bordercolor=BORDER, padding=4)
    style.configure("TCombobox", fieldbackground="white", bordercolor=BORDER, padding=4)
    style.configure("Horizontal.TScale", background=CARD)
    return style
