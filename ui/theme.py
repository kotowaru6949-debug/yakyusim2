from __future__ import annotations

import ctypes
import math
import re
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple


# Dark sports-analytics color palette
BG_ROOT = "#0b1120"
BG_PANEL = "#131c31"
BG_CARD = "#1b263d"
BG_ELEVATED = "#24324e"
BORDER = "#2f405f"
TEXT_MAIN = "#f1f5f9"
TEXT_MUTED = "#94a3b8"
TEXT_DIM = "#64748b"

ACCENT_BLUE = "#38bdf8"
ACCENT_GOLD = "#f59e0b"
ACCENT_GREEN = "#10b981"
ACCENT_RED = "#f43f5e"
ACCENT_PURPLE = "#a78bfa"
ACCENT_CYAN = "#22d3ee"

RANK_COLORS = {
    "S": "#facc15",
    "A": "#f43f5e",
    "B": "#fb923c",
    "C": "#38bdf8",
    "D": "#4ade80",
    "E": "#cbd5e1",
    "F": "#94a3b8",
    "G": "#64748b",
}


def enable_high_dpi() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_dpi_scale(root: tk.Misc) -> float:
    try:
        scaling = float(root.tk.call("tk", "scaling"))
        return max(1.0, min(1.75, scaling / (96.0 / 72.0)))
    except Exception:
        return 1.0


def _pick_font_family(root: tk.Tk) -> str:
    try:
        import tkinter.font as tkfont

        fams = set(tkfont.families(root))
        for cand in ("Yu Gothic UI", "Meiryo UI", "Meiryo", "MS UI Gothic"):
            if cand in fams:
                return cand
    except Exception:
        pass
    return "TkDefaultFont"


def setup_theme(root: tk.Tk) -> str:
    family = _pick_font_family(root)
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(bg=BG_ROOT)
    root.option_add("*Font", (family, 9))

    style.configure(".", background=BG_PANEL, foreground=TEXT_MAIN, font=(family, 9))
    style.configure("TFrame", background=BG_PANEL)
    style.configure("Root.TFrame", background=BG_ROOT)
    style.configure("Card.TFrame", background=BG_CARD, relief="flat")
    style.configure("Header.TFrame", background="#0e1729")
    style.configure("Sidebar.TFrame", background="#0f172a")

    style.configure("TLabel", background=BG_PANEL, foreground=TEXT_MAIN, font=(family, 9))
    style.configure("Card.TLabel", background=BG_CARD, foreground=TEXT_MAIN)
    style.configure("Header.TLabel", background="#0e1729", foreground=TEXT_MAIN)
    style.configure("Muted.TLabel", background=BG_PANEL, foreground=TEXT_MUTED, font=(family, 8))
    style.configure("CardMuted.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=(family, 8))
    style.configure("SectionTitle.TLabel", background=BG_PANEL, foreground=ACCENT_BLUE, font=(family, 11, "bold"))
    style.configure("CardTitle.TLabel", background=BG_CARD, foreground=ACCENT_BLUE, font=(family, 10, "bold"))
    style.configure("BigTitle.TLabel", background=BG_ROOT, foreground=TEXT_MAIN, font=(family, 14, "bold"))

    style.configure(
        "TButton",
        background=BG_ELEVATED,
        foreground=TEXT_MAIN,
        borderwidth=1,
        bordercolor=BORDER,
        padding=(10, 5),
        font=(family, 9, "bold"),
    )
    style.map("TButton", background=[("active", "#33476e"), ("disabled", "#172033")], foreground=[("disabled", TEXT_DIM)])

    style.configure("Primary.TButton", background="#0284c7", foreground="#ffffff", bordercolor=ACCENT_BLUE, padding=(12, 6))
    style.map("Primary.TButton", background=[("active", "#0369a1"), ("disabled", "#1e3a5f")])

    style.configure("Success.TButton", background="#059669", foreground="#ffffff", bordercolor=ACCENT_GREEN, padding=(12, 6))
    style.map("Success.TButton", background=[("active", "#047857"), ("disabled", "#1c3830")])

    style.configure("Warn.TButton", background="#d97706", foreground="#ffffff", bordercolor=ACCENT_GOLD, padding=(12, 6))
    style.map("Warn.TButton", background=[("active", "#b45309")])

    style.configure("Danger.TButton", background="#be123c", foreground="#ffffff", bordercolor=ACCENT_RED, padding=(10, 5))
    style.map("Danger.TButton", background=[("active", "#9f1239")])

    style.configure(
        "Nav.TButton",
        background="#0f172a",
        foreground=TEXT_MUTED,
        anchor="w",
        borderwidth=0,
        padding=(14, 10),
        font=(family, 10, "bold"),
    )
    style.map("Nav.TButton", background=[("active", "#1e293b")], foreground=[("active", TEXT_MAIN)])

    style.configure(
        "NavActive.TButton",
        background="#1d4ed8",
        foreground="#ffffff",
        anchor="w",
        borderwidth=0,
        padding=(14, 10),
        font=(family, 10, "bold"),
    )
    style.map("NavActive.TButton", background=[("active", "#2563eb")])

    style.configure("TCheckbutton", background="#0e1729", foreground=TEXT_MUTED, font=(family, 8))
    style.map("TCheckbutton", background=[("active", "#0e1729")], foreground=[("selected", TEXT_MAIN)])

    style.configure("Panel.TCheckbutton", background=BG_PANEL, foreground=TEXT_MAIN, font=(family, 9))
    style.map("Panel.TCheckbutton", background=[("active", BG_PANEL)])

    style.configure("TCombobox", fieldbackground=BG_ELEVATED, background=BG_ELEVATED, foreground=TEXT_MAIN, arrowcolor=TEXT_MAIN)
    style.map("TCombobox", fieldbackground=[("readonly", BG_ELEVATED)], foreground=[("readonly", TEXT_MAIN)])

    style.configure("TNotebook", background=BG_PANEL, borderwidth=0)
    style.configure("TNotebook.Tab", background=BG_CARD, foreground=TEXT_MUTED, padding=(14, 7), font=(family, 9, "bold"))
    style.map("TNotebook.Tab", background=[("selected", "#1d4ed8"), ("active", BG_ELEVATED)], foreground=[("selected", "#ffffff")])

    # Treeview + Tk 8.6 tag color fix
    dpi_scale = get_dpi_scale(root)
    row_h = int(round(26 * dpi_scale))
    style.configure(
        "Treeview",
        background=BG_CARD,
        fieldbackground=BG_CARD,
        foreground=TEXT_MAIN,
        bordercolor=BORDER,
        rowheight=row_h,
        font=(family, 9),
    )
    style.configure(
        "Treeview.Heading",
        background="#0f172a",
        foreground=ACCENT_BLUE,
        bordercolor=BORDER,
        relief="flat",
        font=(family, 9, "bold"),
        padding=(6, 5),
    )
    style.map("Treeview.Heading", background=[("active", "#1e293b")])

    def _fixed_map(option: str) -> List[Tuple[Any, ...]]:
        return [elm for elm in style.map("Treeview", query_opt=option) if elm[:2] != ("!disabled", "!selected")]

    style.map(
        "Treeview",
        foreground=_fixed_map("foreground") + [("selected", "#ffffff")],
        background=_fixed_map("background") + [("selected", "#1d4ed8")],
    )

    style.configure("Horizontal.TScale", background=BG_CARD, troughcolor=BG_ROOT)
    style.configure("TScrollbar", background=BG_ELEVATED, troughcolor=BG_CARD, bordercolor=BORDER)
    style.configure("TLabelframe", background=BG_PANEL, foreground=ACCENT_BLUE, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG_PANEL, foreground=ACCENT_BLUE, font=(family, 9, "bold"))
    return family


def make_kpi_card(parent: tk.Widget, title: str, value: str, sub: str = "", value_color: str = TEXT_MAIN, font_family: str = "Yu Gothic UI") -> Dict[str, Any]:
    frame = tk.Frame(parent, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=7)
    lbl_t = tk.Label(frame, text=title, bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 8))
    lbl_t.pack(anchor="w")
    lbl_v = tk.Label(frame, text=value, bg=BG_CARD, fg=value_color, font=(font_family, 12, "bold"))
    lbl_v.pack(anchor="w", pady=(2, 1))
    lbl_s = tk.Label(frame, text=sub, bg=BG_CARD, fg=TEXT_DIM, font=(font_family, 8))
    lbl_s.pack(anchor="w")
    return {"frame": frame, "title": lbl_t, "value": lbl_v, "sub": lbl_s}


class ScrollableFrame(tk.Frame):
    """Vertical scrollable container whose inner frame tracks the canvas width."""

    def __init__(self, parent: tk.Widget, bg: str = BG_PANEL) -> None:
        super().__init__(parent, bg=bg)
        self._last_canvas_w = -1
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, borderwidth=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure, add="+")
        self.canvas.bind("<Configure>", self._on_canvas_configure, add="+")
        self.canvas.bind("<Enter>", self._bind_wheel, add="+")
        self.canvas.bind("<Leave>", self._unbind_wheel, add="+")
        self.inner.bind("<Enter>", self._bind_wheel, add="+")
        self.inner.bind("<Leave>", self._unbind_wheel, add="+")
        self.bind("<Destroy>", self._on_destroy, add="+")

    def _on_inner_configure(self, _event: tk.Event) -> None:
        if self.canvas.winfo_exists():
            bbox = self.canvas.bbox("all")
            if bbox:
                self.canvas.configure(scrollregion=bbox)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        if event.width <= 1 or abs(event.width - self._last_canvas_w) < 2:
            return
        self._last_canvas_w = event.width
        self.canvas.itemconfigure(self._win_id, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if not self.canvas.winfo_exists():
            return
        w = event.widget
        if isinstance(w, (ttk.Treeview, tk.Text, tk.Listbox, ttk.Combobox)):
            return
        if event.delta:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_wheel(self, _event: tk.Event) -> None:
        if self.canvas.winfo_exists():
            self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _event: tk.Event) -> None:
        try:
            self.canvas.unbind_all("<MouseWheel>")
        except Exception:
            pass

    def _on_destroy(self, _event: tk.Event) -> None:
        self._unbind_wheel(_event)


_NUM_RE = re.compile(r"^-?[\d,]+(?:\.\d+)?")


def _sort_key(val: Any) -> Tuple[int, Any]:
    s = str(val).strip()
    if s in ("", "-", "—"):
        return (2, 0)
    cleaned = s.replace("%", "").replace("+", "").replace("万円", "").replace("億円", "")
    m = _NUM_RE.match(cleaned)
    if m:
        try:
            num = float(m.group(0).replace(",", ""))
            return (0, num)
        except ValueError:
            pass
    return (1, s)


class SortableTreeview(tk.Frame):
    """Treeview with automatic vertical/horizontal scrollbars, click-to-sort, zebra tags & double-click callback."""

    def __init__(
        self,
        parent: tk.Widget,
        columns: List[Tuple[str, str, int, str]],  # (key, header, width, anchor)
        height: int = 12,
        on_double_click: Optional[Callable[[str], None]] = None,
        on_select: Optional[Callable[[str], None]] = None,
        selectmode: str = "browse",
        stretch_columns: bool = False,
    ) -> None:
        super().__init__(parent, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        self._col_keys = [c[0] for c in columns]
        self._col_headers = {c[0]: c[1] for c in columns}
        self._sort_col: Optional[str] = None
        self._sort_rev = False
        self._on_double_click = on_double_click
        self._on_select = on_select

        self.tree = ttk.Treeview(self, columns=self._col_keys, show="headings", height=height, selectmode=selectmode)
        dpi_scale = get_dpi_scale(parent)
        for key, header, width, anchor in columns:
            scaled_w = int(round(width * min(1.3, max(1.0, dpi_scale * 0.92))))
            self.tree.heading(key, text=header, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=scaled_w, minwidth=max(42, int(scaled_w * 0.7)), anchor=anchor, stretch=stretch_columns)

        self.tree.tag_configure("odd", background="#182238", foreground=TEXT_MAIN)
        self.tree.tag_configure("even", background="#1e2a45", foreground=TEXT_MAIN)
        self.tree.tag_configure("player_team", background="#16324f", foreground="#7dd3fc")
        self.tree.tag_configure("two_way", background="#362811", foreground="#fde047")
        self.tree.tag_configure("injured", background="#3b1922", foreground="#fda4af")
        self.tree.tag_configure("gold", background="#2d2614", foreground="#facc15")
        self.tree.tag_configure("green", background="#112f26", foreground="#6ee7b7")
        self.tree.tag_configure("red", background="#331820", foreground="#fda4af")
        self.tree.tag_configure("muted", background="#141c2e", foreground=TEXT_DIM)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        if not stretch_columns:
            hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
            self.tree.configure(xscrollcommand=hsb.set)
            hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        if self._on_double_click:
            self.tree.bind("<Double-1>", self._handle_dbl)
        if self._on_select:
            self.tree.bind("<<TreeviewSelect>>", self._handle_sel)

    def _handle_dbl(self, _event: tk.Event) -> None:
        sel = self.tree.selection()
        if sel and self._on_double_click:
            self._on_double_click(sel[0])

    def _handle_sel(self, _event: tk.Event) -> None:
        sel = self.tree.selection()
        if sel and self._on_select:
            self._on_select(sel[0])

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())

    def set_rows(self, rows: List[Tuple[str, Tuple[Any, ...], Tuple[str, ...]]]) -> None:
        self.clear()
        for idx, (iid, values, tags) in enumerate(rows):
            if not tags:
                tags = ("even" if idx % 2 == 0 else "odd",)
            self.tree.insert("", "end", iid=iid, values=values, tags=tags)

    def selected_id(self) -> Optional[str]:
        sel = self.tree.selection()
        return sel[0] if sel else None

    def selected_ids(self) -> List[str]:
        return list(self.tree.selection())

    def sort_by(self, col: str) -> None:
        if self._sort_col == col:
            self._sort_rev = not self._sort_rev
        else:
            self._sort_col = col
            self._sort_rev = True

        items = [(self.tree.set(iid, col), iid) for iid in self.tree.get_children("")]
        items.sort(key=lambda pair: _sort_key(pair[0]), reverse=self._sort_rev)
        for idx, (_, iid) in enumerate(items):
            self.tree.move(iid, "", idx)

        for k in self._col_keys:
            base = self._col_headers[k]
            if k == col:
                arrow = " ▼" if self._sort_rev else " ▲"
                self.tree.heading(k, text=base + arrow)
            else:
                self.tree.heading(k, text=base)


def draw_radar_chart(
    canvas: tk.Canvas,
    labels: List[str],
    values: List[float],
    max_val: float = 100.0,
    color: str = ACCENT_BLUE,
    font_family: str = "Yu Gothic UI",
) -> None:
    canvas.delete("all")
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w <= 1:
        w = int(canvas.cget("width"))
    if h <= 1:
        h = int(canvas.cget("height"))
    cx, cy = w / 2.0, h / 2.0 + 2
    radius = max(24.0, min(w, h) * 0.29)
    n = len(labels)
    if n < 3:
        return

    # Concentric grid polygons
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts: List[float] = []
        for i in range(n):
            ang = -math.pi / 2.0 + (2.0 * math.pi * i / n)
            pts.extend([cx + math.cos(ang) * radius * ring, cy + math.sin(ang) * radius * ring])
        canvas.create_polygon(*pts, outline=BORDER, fill="", width=1)

    # Spokes & labels
    data_pts: List[float] = []
    for i, (lbl, val) in enumerate(zip(labels, values)):
        ang = -math.pi / 2.0 + (2.0 * math.pi * i / n)
        ex = cx + math.cos(ang) * radius
        ey = cy + math.sin(ang) * radius
        canvas.create_line(cx, cy, ex, ey, fill=BORDER, width=1)

        lx = cx + math.cos(ang) * (radius + 26)
        ly = cy + math.sin(ang) * (radius + 22)
        canvas.create_text(lx, ly, text=f"{lbl}\n{int(round(val))}", fill=TEXT_MAIN, font=(font_family, 8, "bold"), justify="center")

        r = max(0.05, min(1.0, val / max(1.0, max_val))) * radius
        data_pts.extend([cx + math.cos(ang) * r, cy + math.sin(ang) * r])

    canvas.create_polygon(*data_pts, outline=color, fill="#1d4ed8", stipple="gray50", width=2)


def draw_demand_curve(
    canvas: tk.Canvas,
    points: List[Tuple[int, int]],  # (ticket_price, total_rev_man)
    current_price: int,
    font_family: str = "Yu Gothic UI",
) -> None:
    canvas.delete("all")
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w <= 1:
        w = int(canvas.cget("width"))
    if h <= 1:
        h = int(canvas.cget("height"))
    pad_l, pad_r, pad_t, pad_b = 58, 22, 16, 30
    pw = max(10, w - pad_l - pad_r)
    ph = max(10, h - pad_t - pad_b)
    if not points:
        return
    min_x = min(p[0] for p in points)
    max_x = max(p[0] for p in points)
    max_y = max(max(p[1] for p in points), 1) * 1.12

    canvas.create_rectangle(pad_l, pad_t, pad_l + pw, pad_t + ph, outline=BORDER, fill="#0e1729")
    canvas.create_text(pad_l - 8, pad_t + 6, text=f"{max_y / 10000:.1f}億", anchor="e", fill=TEXT_MUTED, font=(font_family, 7))
    canvas.create_text(pad_l - 8, pad_t + ph, text="0", anchor="e", fill=TEXT_MUTED, font=(font_family, 7))

    coords: List[float] = []
    cur_pt: Optional[Tuple[float, float]] = None
    best_dist = 10**9
    for price, rev in points:
        x = pad_l + (price - min_x) / max(1, max_x - min_x) * pw
        y = pad_t + ph - (rev / max_y) * ph
        coords.extend([x, y])
        if abs(price - current_price) < best_dist:
            best_dist = abs(price - current_price)
            cur_pt = (x, y)

    if len(coords) >= 4:
        canvas.create_line(*coords, fill=ACCENT_BLUE, width=2, smooth=True)
    if cur_pt:
        cx, cy = cur_pt
        canvas.create_line(cx, pad_t, cx, pad_t + ph, fill=ACCENT_GOLD, dash=(3, 3))
        canvas.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill=ACCENT_GOLD, outline="#ffffff", width=1)

    canvas.create_text(pad_l, h - 10, text=f"{min_x:,}円", anchor="w", fill=TEXT_MUTED, font=(font_family, 7))
    canvas.create_text(pad_l + pw, h - 10, text=f"{max_x:,}円", anchor="e", fill=TEXT_MUTED, font=(font_family, 7))
    canvas.create_text(pad_l + pw / 2, h - 10, text="チケット価格 vs 1試合予想売上", fill=TEXT_DIM, font=(font_family, 7))
