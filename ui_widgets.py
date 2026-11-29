import tkinter as tk
from tkinter import ttk

from config import (
    ACCENT, AMBER_GLOW, BG, BG2, BG3, BTN_H, BTN_W, FG,
    GLASS_BG, GLASS_BORDER, GLASS_HOVER, GLASS_TEXT, GLASS_TOP,
    MUTED, PLAYHEAD, VU_MIN_DB, db_to_amp,
)


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    """Linearly blend two hex colors (#rrggbb) by t in [0, 1]."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02x}{g:02x}{b:02x}"


def apply_theme():
    """Configure dark gunmetal & amber ttk widget styles."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=FG, font=("TkDefaultFont", 9))
    style.configure("TFrame", background=BG)
    style.configure("Bar.TFrame", background=BG2)
    style.configure("TLabel", background=BG2, foreground=FG)
    style.configure("TCheckbutton", background=BG2, foreground=FG)
    style.configure("TButton", background=BG3, foreground=FG, padding=(10, 6), borderwidth=0)
    style.map("TButton", background=[("active", "#363e4a")])
    style.configure("Accent.TButton", background=ACCENT, foreground="#111317", padding=(10, 6))
    style.map("Accent.TButton", background=[("active", AMBER_GLOW)])
    style.configure(
        "Horizontal.TScrollbar",
        background="#323944",
        troughcolor="#12151a",
        bordercolor="#1b2028",
        arrowcolor=ACCENT,
    )


def draw_brushed_gunmetal(canvas: tk.Canvas, w: int, h: int, tag: str = "metal_bg"):
    """Paint a realistic brushed gunmetal gradient with subtle horizontal grain and corner screws."""
    canvas.delete(tag)
    if w < 10 or h < 10:
        return

    # Vertical metallic sheen (cool brushed steel top -> deep anodized gunmetal bottom)
    bands = max(8, min(h, 48))
    step = h / float(bands)
    for i in range(bands):
        t = i / float(max(1, bands - 1))
        if t < 0.22:
            col = _lerp_hex("#2f353f", "#232830", t / 0.22)
        elif t < 0.78:
            col = _lerp_hex("#232830", "#1a1e24", (t - 0.22) / 0.56)
        else:
            col = _lerp_hex("#1a1e24", "#13161b", (t - 0.78) / 0.22)
        y0 = int(i * step)
        y1 = int((i + 1) * step) + 1
        canvas.create_rectangle(0, y0, w, y1, fill=col, outline="", tags=tag)

    # Fine horizontal brushed grain lines
    for y in range(3, h - 3, 4):
        grain_col = "#363d48" if (y % 8 == 3) else "#16191f"
        canvas.create_line(0, y, w, y, fill=grain_col, stipple="gray25", tags=tag)

    # Top machined bevel highlight & bottom shadow
    canvas.create_line(0, 0, w, 0, fill="#4c5564", tags=tag)
    canvas.create_line(0, 1, w, 1, fill="#343b46", tags=tag)
    canvas.create_line(0, h - 2, w, h - 2, fill="#0d0f13", tags=tag)
    canvas.create_line(0, h - 1, w, h - 1, fill="#07080a", tags=tag)

    # 4 corner machined hex/slotted chassis screws
    for sx, sy in ((9, 10), (9, h - 10), (w - 9, 10), (w - 9, h - 10)):
        canvas.create_oval(sx - 5, sy - 5, sx + 5, sy + 5, fill="#0c0e12", outline="#3c4450", width=1, tags=tag)
        canvas.create_oval(sx - 3.5, sy - 3.5, sx + 3.5, sy + 3.5, fill="#2e343e", outline="#4d5766", width=1, tags=tag)
        canvas.create_line(sx - 2.5, sy - 1.5, sx + 2.5, sy + 1.5, fill="#111418", width=1.4, tags=tag)

    canvas.tag_lower(tag)


class FrostedDropdown(tk.Toplevel):
    """Translucent frosted-glass popup menu with amber hover highlights."""

    def __init__(self, root: tk.Tk, x: int, y: int, items: list, on_close=None):
        super().__init__(root)
        self.root = root
        self.on_close_cb = on_close
        self.overrideredirect(True)
        self.configure(bg=GLASS_BORDER)

        try:
            self.attributes("-topmost", True)
            self.attributes("-alpha", 0.93)
        except Exception:
            pass

        # Outer 1px bright frosted rim + inner frost panel
        inner = tk.Frame(self, bg=GLASS_BG, padx=1, pady=1)
        inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        # Top specular glass sheen strip
        sheen = tk.Frame(inner, bg=GLASS_TOP, height=2)
        sheen.pack(fill=tk.X)

        body = tk.Frame(inner, bg=GLASS_BG, padx=5, pady=5)
        body.pack(fill=tk.BOTH, expand=True)

        for item in items:
            if item == "---":
                sep = tk.Frame(body, bg="#3a4657", height=1)
                sep.pack(fill=tk.X, padx=6, pady=4)
                continue

            label = item.get("label", "")
            accel = item.get("accel", "")
            cmd = item.get("command")
            disabled = item.get("disabled", False)

            row = tk.Frame(body, bg=GLASS_BG, padx=10, pady=5, cursor="" if disabled else "hand2")
            row.pack(fill=tk.X)

            fg_main = "#677485" if disabled else GLASS_TEXT
            fg_acc = "#586575" if disabled else "#93a3b8"

            lbl_l = tk.Label(row, text=label, bg=GLASS_BG, fg=fg_main, font=("TkDefaultFont", 9), anchor="w")
            lbl_l.pack(side=tk.LEFT, padx=(0, 26))

            lbl_r = None
            if accel:
                lbl_r = tk.Label(row, text=accel, bg=GLASS_BG, fg=fg_acc, font=("TkDefaultFont", 8), anchor="e")
                lbl_r.pack(side=tk.RIGHT)

            if not disabled and cmd is not None:
                def _enter(e, r=row, ll=lbl_l, lr=lbl_r):
                    r.configure(bg=GLASS_HOVER)
                    ll.configure(bg=GLASS_HOVER, fg=ACCENT)
                    if lr is not None:
                        lr.configure(bg=GLASS_HOVER, fg=AMBER_GLOW)

                def _leave(e, r=row, ll=lbl_l, lr=lbl_r):
                    r.configure(bg=GLASS_BG)
                    ll.configure(bg=GLASS_BG, fg=GLASS_TEXT)
                    if lr is not None:
                        lr.configure(bg=GLASS_BG, fg="#93a3b8")

                def _click(e, c=cmd):
                    self.close()
                    c()

                for w in (row, lbl_l) + ((lbl_r,) if lbl_r else ()):
                    w.bind("<Enter>", _enter)
                    w.bind("<Leave>", _leave)
                    w.bind("<Button-1>", _click)

        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        mw = self.winfo_reqwidth()
        mh = self.winfo_reqheight()
        px = min(max(4, x), max(4, sw - mw - 4))
        py = min(max(4, y), max(4, sh - mh - 4))
        self.geometry(f"+{px}+{py}")

        self.bind("<Escape>", lambda e: self.close())
        self.bind("<FocusOut>", lambda e: self.after(10, self._check_focus))
        self.focus_set()

    def _check_focus(self):
        try:
            focused = self.focus_get()
            if focused is None or focused.winfo_toplevel() != self:
                self.close()
        except Exception:
            self.close()

    def close(self):
        cb = self.on_close_cb
        self.on_close_cb = None
        try:
            self.destroy()
        except Exception:
            pass
        if cb:
            cb()


class FrostedMenuBar(tk.Canvas):
    """Pure-Python frosted-glass top menu bar replacing flat native Tkinter menus."""

    def __init__(self, root: tk.Tk, height: int = 32):
        super().__init__(root, height=height, bg=GLASS_BG, highlightthickness=0)
        self.root = root
        self.h = height
        self.menus: list[dict] = []
        self.active_menu: str | None = None
        self.hover_menu: str | None = None
        self.popup: FrostedDropdown | None = None
        self.brand_text = "AUDIO EDITOR  //  GUNMETAL MK-II"

        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def add_menu(self, title: str, items_provider):
        """Register a top-level menu. items_provider can be a list or a zero-arg callable returning a list."""
        self.menus.append({"title": title, "provider": items_provider, "box": (0, 0, 0, 0)})
        self._redraw()

    def close_popup(self):
        if self.popup is not None:
            p = self.popup
            self.popup = None
            p.close()
        self.active_menu = None
        self._redraw()

    def open_menu_by_name(self, title: str, x: int | None = None, y: int | None = None):
        for m in self.menus:
            if m["title"] == title:
                items = m["provider"]() if callable(m["provider"]) else m["provider"]
                if x is None or y is None:
                    x0 = m["box"][0]
                    x = self.winfo_rootx() + x0
                    y = self.winfo_rooty() + self.h
                self.close_popup()
                self.active_menu = title
                self._redraw()
                self.popup = FrostedDropdown(self.root, x, y, items, on_close=self._on_popup_closed)
                return

    def _on_popup_closed(self):
        self.popup = None
        self.active_menu = None
        self._redraw()

    def _hit_menu(self, x: int, y: int):
        for m in self.menus:
            x0, y0, x1, y1 = m["box"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return m
        return None

    def _on_motion(self, event):
        hit = self._hit_menu(event.x, event.y)
        name = hit["title"] if hit else None
        if name != self.hover_menu:
            self.hover_menu = name
            self.config(cursor="hand2" if name else "")
            self._redraw()
            if self.popup is not None and name is not None and name != self.active_menu:
                self.open_menu_by_name(name)

    def _on_leave(self, event):
        if self.hover_menu is not None:
            self.hover_menu = None
            self.config(cursor="")
            self._redraw()

    def _on_click(self, event):
        hit = self._hit_menu(event.x, event.y)
        if not hit:
            self.close_popup()
            return
        if self.active_menu == hit["title"] and self.popup is not None:
            self.close_popup()
        else:
            self.open_menu_by_name(hit["title"])

    def _redraw(self):
        self.delete("all")
        w = max(10, self.winfo_width())
        h = self.h

        # Frosted glass vertical gradient
        for y in range(h):
            t = y / float(max(1, h - 1))
            if t < 0.45:
                col = _lerp_hex("#35404f", "#252e3a", t / 0.45)
            else:
                col = _lerp_hex("#222a35", "#192029", (t - 0.45) / 0.55)
            self.create_line(0, y, w, y, fill=col)

        # Subtle frosted diffusion stipple
        self.create_rectangle(0, 0, w, h // 2, fill="#506075", stipple="gray12", outline="")

        # Specular glass rims
        self.create_line(0, 0, w, 0, fill="#6e7f96")
        self.create_line(0, 1, w, 1, fill="#455366")
        self.create_line(0, h - 1, w, h - 1, fill="#4c5a6e")

        # Menu pills
        x = 12
        for m in self.menus:
            title = m["title"]
            pad_w = max(54, len(title) * 9 + 22)
            x0, y0, x1, y1 = x, 4, x + pad_w, h - 4
            m["box"] = (x0, y0, x1, y1)

            is_active = self.active_menu == title
            is_hover = self.hover_menu == title

            if is_active:
                self.create_rectangle(x0, y0, x1, y1, fill="#2e3a4a", outline=ACCENT, width=1)
                self.create_line(x0 + 2, y0 + 1, x1 - 2, y0 + 1, fill=AMBER_GLOW)
                txt_col = AMBER_GLOW
            elif is_hover:
                self.create_rectangle(x0, y0, x1, y1, fill="#344152", outline="#687a92", width=1)
                self.create_line(x0 + 2, y0 + 1, x1 - 2, y0 + 1, fill="#7c90ab")
                txt_col = "#ffffff"
            else:
                txt_col = GLASS_TEXT

            self.create_text((x0 + x1) / 2, h / 2, text=title, fill=txt_col, font=("TkDefaultFont", 9, "bold"))
            x = x1 + 6

        # Right-aligned etched hardware nameplate
        self.create_text(
            w - 16, h / 2, text=self.brand_text, fill="#8ea0b5",
            anchor="e", font=("TkDefaultFont", 8, "bold"),
        )


class RubberButton(tk.Canvas):
    """Tactile dark matte silicone/rubber hardware pad with recessed well & amber/crimson LED slit."""

    def __init__(
        self,
        parent,
        icon: str,
        command=None,
        on_press=None,
        on_release=None,
        glow_color=ACCENT,
        width=BTN_W,
        height=BTN_H,
    ):
        super().__init__(parent, width=width, height=height, bg="#191d23", highlightthickness=0, cursor="hand2")
        self.icon = icon
        self.command = command
        self.on_press_cb = on_press
        self.on_release_cb = on_release
        self.glow_color = glow_color
        self.w = width
        self.h = height
        self.pressed = False
        self.lit = False
        self.hovered = False

        self.bind("<ButtonPress-1>", self._down)
        self.bind("<ButtonRelease-1>", self._up)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self._render()

    def set_lit(self, state: bool):
        if self.lit != state:
            self.lit = state
            self._render()

    def _enter(self, event):
        self.hovered = True
        self._render()

    def _down(self, event):
        self.pressed = True
        self._render()
        if self.on_press_cb:
            self.on_press_cb()

    def _up(self, event):
        was_pressed = self.pressed
        self.pressed = False
        self._render()
        if self.on_release_cb:
            self.on_release_cb()
        if was_pressed and self.command:
            self.command()

    def _leave(self, event):
        self.hovered = False
        if self.pressed:
            self.pressed = False
            if self.on_release_cb:
                self.on_release_cb()
        self._render()

    def _render(self):
        self.delete("all")
        active = self.pressed or self.lit
        w, h = self.w, self.h

        # Machined gunmetal recessed bezel well
        self.create_rectangle(0, 0, w - 1, h - 1, fill="#090b0e", outline="#101318", width=1)
        self.create_line(0, 0, w - 1, 0, fill="#0c0e12")
        self.create_line(0, h - 1, w - 1, h - 1, fill="#3c4450")
        self.create_line(w - 1, 0, w - 1, h - 1, fill="#353d48")

        # Rubber cap geometry (sinks slightly when pressed)
        inset = 6 if self.pressed else 4
        y_shift = 2 if self.pressed else 0
        x0, y0 = inset, inset + y_shift
        x1, y1 = w - inset, h - inset + (0 if self.pressed else -1)

        # Drop shadow under raised rubber cap
        if not self.pressed:
            self.create_rectangle(x0 + 1, y1, x1 - 1, y1 + 3, fill="#050608", outline="")

        # Matte silicone rubber vertical gradient fill
        top_c = "#23262c" if active else ("#323740" if self.hovered else "#2b2f37")
        bot_c = "#17191e" if active else ("#21252c" if self.hovered else "#1c1f25")
        cap_h = max(4, y1 - y0)
        steps = min(cap_h, 24)
        dy = cap_h / float(steps)
        for i in range(steps):
            c = _lerp_hex(top_c, bot_c, i / float(max(1, steps - 1)))
            sy0 = int(y0 + i * dy)
            sy1 = int(y0 + (i + 1) * dy) + 1
            self.create_rectangle(x0, sy0, x1, min(y1, sy1), fill=c, outline="")

        # Subtle rubber grain texture
        self.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#000000", stipple="gray12", outline="")

        # Soft rubber rim bevel
        rim_col = self.glow_color if active else ("#4d5664" if self.hovered else "#3b424d")
        self.create_rectangle(x0, y0, x1, y1, outline=rim_col, width=1)
        self.create_line(x0 + 2, y0 + 1, x1 - 2, y0 + 1, fill=self.glow_color if active else "#49515e")
        self.create_line(x0 + 2, y1 - 1, x1 - 2, y1 - 1, fill="#101216")

        # Recessed LED lens slit with layered glow halo
        lx0, lx1 = w // 2 - 15, w // 2 + 15
        ly0, ly1 = y0 + 5, y0 + 9
        self.create_rectangle(lx0 - 1, ly0 - 1, lx1 + 1, ly1 + 1, fill="#0b0d10", outline="#262b33")
        if active:
            self.create_rectangle(lx0 - 3, ly0 - 2, lx1 + 3, ly1 + 2, fill=self.glow_color, stipple="gray25", outline="")
            self.create_rectangle(lx0, ly0, lx1, ly1, fill=self.glow_color, outline="")
            self.create_line(lx0 + 2, ly0 + 1, lx1 - 2, ly0 + 1, fill="#fff3d6")
        else:
            unlit = "#2b161a" if self.glow_color == PLAYHEAD else "#2a2012"
            self.create_rectangle(lx0, ly0, lx1, ly1, fill=unlit, outline="")

        # Silkscreened / Backlit Vector Icon
        ic = self.glow_color if active else ("#f0f3f8" if self.hovered else "#cfd6e0")
        cx, cy = w // 2, (y0 + y1) // 2 + 5
        if self.icon == "start":
            self.create_rectangle(cx - 13, cy - 9, cx - 9, cy + 9, fill=ic, outline="")
            self.create_polygon(cx - 7, cy, cx + 12, cy - 9, cx + 12, cy + 9, fill=ic, outline="")
        elif self.icon == "jog_l":
            self.create_polygon(cx - 15, cy, cx - 2, cy - 9, cx - 2, cy + 9, fill=ic, outline="")
            self.create_polygon(cx, cy, cx + 13, cy - 9, cx + 13, cy + 9, fill=ic, outline="")
        elif self.icon == "play":
            self.create_polygon(cx - 8, cy - 10, cx + 13, cy, cx - 8, cy + 10, fill=ic, outline="")
        elif self.icon == "stop":
            self.create_rectangle(cx - 9, cy - 9, cx + 9, cy + 9, fill=ic, outline="")
        elif self.icon == "rec":
            rec_col = self.glow_color if active else "#d94358"
            self.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill=rec_col, outline="#ff8a98" if active else "")
        elif self.icon == "jog_r":
            self.create_polygon(cx - 13, cy - 9, cx, cy, cx - 13, cy + 9, fill=ic, outline="")
            self.create_polygon(cx + 2, cy - 9, cx + 15, cy, cx + 2, cy + 9, fill=ic, outline="")
        elif self.icon == "loop":
            self.create_text(cx, cy, text="LOOP", fill=ic, font=("TkDefaultFont", 10, "bold"))
        elif self.icon == "fx":
            self.create_text(cx, cy, text="FX", fill=ic, font=("TkDefaultFont", 12, "bold"))
        elif self.icon == "zoom_in":
            self.create_text(cx, cy, text="+", fill=ic, font=("TkDefaultFont", 16, "bold"))
        elif self.icon == "zoom_out":
            self.create_text(cx, cy, text="-", fill=ic, font=("TkDefaultFont", 18, "bold"))
        elif self.icon == "fit":
            self.create_text(cx, cy, text="FIT", fill=ic, font=("TkDefaultFont", 11, "bold"))


class DbAxis(tk.Canvas):
    """Left-hand math-accurate dBFS scale in a recessed gunmetal bezel."""

    def __init__(self, parent):
        super().__init__(parent, width=48, bg=BG2, highlightthickness=1, highlightbackground="#363e4a")
        self.bind("<Configure>", lambda e: self.redraw())

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 40:
            return

        ruler_h = 24
        wave_h = max(10, h - ruler_h)
        mid_y = ruler_h + wave_h / 2.0
        amp = (wave_h / 2.0) * 0.92

        self.create_rectangle(0, 0, w, ruler_h, fill="#242932", outline="")
        self.create_text(w / 2, ruler_h / 2, text="dBFS", fill=ACCENT, font=("TkDefaultFont", 8, "bold"))
        self.create_line(0, ruler_h, w, ruler_h, fill="#3c4554")

        self.create_line(w - 7, mid_y, w, mid_y, fill=ACCENT)
        self.create_text(w - 9, mid_y, text="-∞", fill=ACCENT, anchor="e", font=("TkDefaultFont", 7, "bold"))

        for db in (0, -3, -6, -12, -24):
            a = db_to_amp(db)
            col = PLAYHEAD if db == 0 else (ACCENT if db == -3 else MUTED)
            label = "0" if db == 0 else f"{db}"
            for sign in (-1, 1):
                y = mid_y + sign * a * amp
                self.create_line(w - 6, y, w, y, fill=col)
                self.create_text(w - 8, y, text=label, fill=col, anchor="e", font=("TkDefaultFont", 7))


class VUMeter(tk.Canvas):
    """Right-hand segmented dBFS VU meter with recessed amber/crimson LED bar."""

    def __init__(self, parent):
        super().__init__(parent, width=70, bg=BG2, highlightthickness=1, highlightbackground="#363e4a")
        self.vu_db = VU_MIN_DB
        self.peak_db = VU_MIN_DB
        self.bind("<Configure>", lambda e: self.redraw())

    def set_levels(self, vu_db: float, peak_db: float):
        self.vu_db = vu_db
        self.peak_db = peak_db
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 20 or h < 60:
            return

        top_pad = 26
        bot_pad = 24
        meter_h = max(10, h - top_pad - bot_pad)

        self.create_rectangle(0, 0, w, top_pad - 2, fill="#242932", outline="")
        self.create_text(w / 2, 12, text="VU dBFS", fill=ACCENT, font=("TkDefaultFont", 8, "bold"))
        self.create_line(0, top_pad - 2, w, top_pad - 2, fill="#3c4554")

        bar_x0 = 33
        bar_x1 = w - 7

        # Recessed dark glass meter channel
        self.create_rectangle(bar_x0 - 2, top_pad - 1, bar_x1 + 2, top_pad + meter_h + 1, fill="#0b0d10", outline="#323a46")

        for db in (0, -3, -6, -12, -18, -24, -36, -48, -60):
            frac = (db - VU_MIN_DB) / (0.0 - VU_MIN_DB)
            y = top_pad + meter_h * (1.0 - frac)
            col = PLAYHEAD if db >= -3 else (ACCENT if db >= -12 else MUTED)
            self.create_text(bar_x0 - 6, y, text=f"{db}", fill=col, anchor="e", font=("TkDefaultFont", 7))
            self.create_line(bar_x0 - 4, y, bar_x0 - 2, y, fill=col)

        n_segs = 36
        seg_h = meter_h / n_segs
        gap = 1.5
        level_norm = max(0.0, min(1.0, (self.vu_db - VU_MIN_DB) / (0.0 - VU_MIN_DB)))
        peak_norm = max(0.0, min(1.0, (self.peak_db - VU_MIN_DB) / (0.0 - VU_MIN_DB)))

        for i in range(n_segs):
            seg_db = VU_MIN_DB + ((i + 1) / n_segs) * (0.0 - VU_MIN_DB)
            y1 = top_pad + meter_h - i * seg_h
            y0 = y1 - seg_h + gap

            if seg_db > -3.0:
                on_col, off_col = "#ff3b4e", "#36161c"
            elif seg_db > -12.0:
                on_col, off_col = "#ff9f1c", "#382610"
            else:
                on_col, off_col = "#ffb84d", "#261f14"

            lit = level_norm >= ((i + 0.5) / n_segs) and self.vu_db > VU_MIN_DB + 0.5
            self.create_rectangle(bar_x0, y0, bar_x1, y1, fill=on_col if lit else off_col, outline="")

        if self.peak_db > VU_MIN_DB + 0.5:
            py = top_pad + meter_h * (1.0 - peak_norm)
            self.create_line(bar_x0 - 1, py, bar_x1 + 1, py, fill="#fff4db", width=2)

        # Recessed bottom readout
        self.create_rectangle(4, h - 20, w - 4, h - 3, fill="#0c0e12", outline="#323a46")
        readout = "-∞ dB" if self.vu_db <= VU_MIN_DB + 0.5 else f"{self.vu_db:+.1f}dB"
        r_col = PLAYHEAD if self.vu_db > -3.0 else (AMBER_GLOW if self.vu_db > -12.0 else ACCENT)
        self.create_text(w / 2, h - 11, text=readout, fill=r_col, font=("TkDefaultFont", 8, "bold"))
