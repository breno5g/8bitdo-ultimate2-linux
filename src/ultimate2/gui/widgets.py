"""Reusable rounded widgets drawn on canvases: Pill, panel, field, Slider, Toggle and the ColorPicker."""
import math
import tkinter as tk
import tkinter.font as tkfont

from . import theme
from .drawing import hex_to_hsv, hsv_to_hex, mix, rounded, rr_points, smooth_image
from .i18n import _
from .theme import ACCENT, BG, FG, LINE, MUTED, TILE, TILE_HI


class Tooltip:
    """One delayed, non-focusing popup shared by a group of widgets, including disabled canvases."""

    def __init__(self, parent, scale, enabled):
        self.parent, self.scale, self.enabled = parent, scale, enabled
        self.job = self.window = None

    def bind(self, widget, text):
        def enter(event):
            self.hide()
            if self.enabled():
                self.job = self.parent.after(theme.TOOLTIP_MS, self._show, widget, text, event.x_root)

        widget.bind("<Enter>", enter, add="+")
        for seq in ("<Leave>", "<Unmap>", "<Button-1>"):
            widget.bind(seq, self.hide, add="+")

    def _show(self, widget, text, x):
        self.job = None
        if not widget.winfo_viewable() or not self.enabled():
            return
        tip = self.window = tk.Toplevel(self.parent)
        tip.withdraw()
        tip.overrideredirect(True)
        tk.Label(tip, text=text, bg=TILE_HI, fg=FG, font=theme.font(9), justify="left", wraplength=int(320 * self.scale),
                 padx=10, pady=6, highlightbackground=LINE, highlightthickness=1).pack()
        tip.update_idletasks()
        x = max(0, min(x, widget.winfo_screenwidth() - tip.winfo_reqwidth()))
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        if y + tip.winfo_reqheight() > widget.winfo_screenheight():
            y = max(0, widget.winfo_rooty() - tip.winfo_reqheight() - 4)
        tip.geometry(f"+{x}+{y}")
        tip.deiconify()

    def hide(self, event=None):
        if self.job is not None:
            self.parent.after_cancel(self.job)
            self.job = None
        if self.window is not None:
            self.window.destroy()
            self.window = None


class Pill(tk.Canvas):
    """Rounded button/chip: fill, hover, optional colour dot (canvas tag ``"dot"``); stretches with its cell."""

    def __init__(self, parent, text, s, cmd=None, fill=TILE_HI, fg=FG, hover=LINE, font=None, radius=None,
                 padx=16, pady=8, dot=False):
        font = font or (theme.FAMILY, 10)
        f = tkfont.Font(root=parent, font=font)
        self.dot_w = int(22 * s) if dot else 0
        w, h = f.measure(text) + int(2 * padx * s) + self.dot_w, f.metrics("linespace") + int(2 * pady * s)
        super().__init__(parent, width=w, height=h, bg=parent["bg"], highlightthickness=0, cursor="hand2" if cmd else "")
        self.text, self.font_, self.s, self.radius = text, font, s, radius
        self.fill, self.fg, self.hover, self.base, self.dot = fill, fg, hover, fill, dot
        self.dot_fill = "#000000"
        self.cmd = cmd
        self.bind("<Configure>", lambda e: self.draw())
        if cmd:
            self.bind("<Button-1>", lambda e: cmd())
        if hover:
            self.bind("<Enter>", lambda e: self._hover(True))
            self.bind("<Leave>", lambda e: self._hover(False))
        self.draw()

    def _hover(self, on):
        self.fill = self.hover if on else self.base
        self.draw()

    def set(self, fill=None, fg=None, text=None):
        if fill:
            self.base = self.fill = fill
        self.fg = fg or self.fg
        self.text = text if text is not None else self.text
        self.draw()

    def draw(self):
        if self.find_withtag("dot"):
            self.dot_fill = self.itemcget("dot", "fill") or self.dot_fill
        w = max(self.winfo_width(), int(self["width"])) if self.winfo_width() > 1 else int(self["width"])
        h = int(self["height"])
        r = min(self.radius * self.s if self.radius else h / 2, h / 2)
        self.delete("all")
        fill = self.fill
        img = smooth_image(self, ("pill", w, h, r, fill), w, h,
                           lambda d, k: d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), r * k, fill=fill))
        if img is not None:
            self.create_image(0, 0, image=img, anchor="nw")
        else:
            rounded(self, 1, 1, w - 1, h - 1, r, fill=fill, outline="")
        cx = (w + self.dot_w) / 2
        if self.dot:
            d = 7 * self.s
            x = cx - tkfont.Font(root=self, font=self.font_).measure(self.text) / 2 - 12 * self.s
            self.create_oval(x - d, h / 2 - d, x + d, h / 2 + d, fill=self.dot_fill, outline=LINE, tags="dot")
        self.create_text(cx, h / 2, text=self.text, fill=self.fg, font=self.font_)


def panel(parent, s, fill=TILE, radius=14, padx=18, pady=14):
    """Rounded panel: a canvas with a rounded background and an inner frame that holds the content.

    Returns ``(canvas, inner_frame)``; pack the canvas, put widgets in the frame.
    """
    c = tk.Canvas(parent, bg=parent["bg"], highlightthickness=0, height=1, width=1)
    inner = tk.Frame(c, bg=fill)
    px, py = int(padx * s), int(pady * s)
    # starts at y=0 so Tk maps it inside the 1px-tall canvas; moved to (px, py) once its size is known
    win = c.create_window(px, 0, window=inner, anchor="nw")

    def redraw(e=None):
        w, h = c.winfo_width(), c.winfo_height()
        c.delete("bg")
        rounded(c, 0, 0, w, h, radius * s, fill=fill, outline="", tags="bg")
        c.tag_lower("bg")
        c.itemconfigure(win, width=max(w - 2 * px, 1))

    def fit(e=None):
        c.coords(win, px, py)
        c.configure(height=inner.winfo_reqheight() + 2 * py, width=inner.winfo_reqwidth() + 2 * px)
    inner.bind("<Configure>", fit)
    c.bind("<Configure>", redraw)
    return c, inner


def field(parent, var, width, font, s):
    """Rounded text field; returns the Entry (its master is the rounded canvas to pack)."""
    probe = tkfont.Font(root=parent, font=font)
    w, h = probe.measure("0" * width) + int(28 * s), probe.metrics("linespace") + int(16 * s)
    c = tk.Canvas(parent, width=w, height=h, bg=parent["bg"], highlightthickness=0)
    rounded(c, 1, 1, w - 1, h - 1, h / 2, fill=TILE_HI, outline="")
    e = tk.Entry(c, textvariable=var, width=width, bg=TILE_HI, fg=FG, insertbackground=FG, relief="flat",
                 font=font, highlightthickness=0, borderwidth=0)
    c.create_window(w / 2, h / 2, window=e)
    return e


class Slider(tk.Canvas):
    """Flat slider in the official app's style: 4 px track, accent fill, white pill thumb; bound to an IntVar.
    ``ticks`` adds a white mark and a number under every step (the official vibration sliders)."""

    PAD = 20                     # room for the numbers under the thumbs at both ends
    TRACK_Y = 15.5               # centre of the track; the widget is placed int(TRACK_Y) above it

    def __init__(self, parent, var, lo, hi, s, ticks=False):
        super().__init__(parent, height=int((48 if ticks else 26) * s), bg=parent["bg"], highlightthickness=0,
                         cursor="hand2")
        self.var, self.lo, self.hi, self.s, self.ticks = var, lo, hi, s, ticks
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._at)
        self.bind("<B1-Motion>", self._at)
        var.trace_add("write", lambda *_: self.draw())

    def value_at(self, x):
        pad = self.PAD * self.s
        w = max(self.winfo_width() - 2 * pad, 1)
        return self.lo + round(min(max(x - pad, 0), w) / w * (self.hi - self.lo))

    def x_of(self, v):
        pad = self.PAD * self.s
        return pad + (min(max(v, self.lo), self.hi) - self.lo) / (self.hi - self.lo) * (self.winfo_width() - 2 * pad)

    def _at(self, e):
        v = self.value_at(e.x)
        if v != self.var.get():
            self.var.set(v)

    def track(self, x1, x2):
        """Track, accent span from ``x1`` to ``x2`` and, with ``ticks``, the step marks and numbers."""
        s, w, y = self.s, self.winfo_width(), self.TRACK_Y * self.s
        pad = self.PAD * s
        if self.ticks:                              # its track sits between pixels: half-lit edges, like the official
            self.create_line(pad, y, w - pad, y, fill=mix(BG, theme.TRACK, .5), width=5 * s)
            self.create_line(x1, y, x2, y, fill=mix(BG, ACCENT, .5), width=5 * s)
        self.create_line(pad, y, w - pad, y, fill=theme.TRACK, width=(3 if self.ticks else 4) * s)
        self.create_line(x1, y, x2, y, fill=ACCENT, width=(3 if self.ticks else 4) * s)
        if self.ticks:
            for v in range(self.lo, self.hi + 1):
                x = self.x_of(v)
                self.create_line(x, y - 7 * s, x, y + 8 * s, fill=FG, width=max(1, round(s)))
                self.create_text(x, y + 22.5 * s, text=str(v), fill=theme.SUBTLE, font=theme.px(11))

    def thumb(self, x):
        """White pill, 9 x 23 px, a little above the track's centre (antialiased when Pillow is there)."""
        s, y = self.s, (self.TRACK_Y - 2) * self.s
        w, h = 9 * s, 23 * s
        img = smooth_image(self, ("thumb", w, h), w, h,
                           lambda d, k: d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), w * k / 2, fill=FG))
        if img is not None:
            self.create_image(x, y, image=img)
        else:
            rounded(self, x - w / 2, y - h / 2, x + w / 2, y + h / 2, w / 2, fill=FG, outline="")

    def draw(self):
        self.delete("all")
        if self.winfo_width() <= 2 * self.PAD * self.s:
            return
        x = self.x_of(self.var.get())
        self.track(self.PAD * self.s, x)
        self.thumb(x)


class RangeSlider(Slider):
    """Two thumbs on one track (start and end of a range, ``start <= end``) with their values under them, like the
    official stick and trigger ranges. ``start_min`` / ``start_max`` / ``end_min`` keep the thumbs inside the
    firmware's limits; ``fmt`` turns a value into the number shown."""

    def __init__(self, parent, start, end, lo, hi, s, fmt=str, start_min=None, start_max=None, end_min=None):
        self.start, self.end, self.fmt = start, end, fmt
        self.start_min = lo if start_min is None else start_min
        self.start_max = hi if start_max is None else start_max
        self.end_min = lo if end_min is None else end_min
        self.grab = None
        super().__init__(parent, start, lo, hi, s)
        self.configure(height=int(54 * s))
        end.trace_add("write", lambda *_: self.draw())
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "grab", None))

    def _at(self, e):
        v = self.value_at(e.x)
        if self.grab is None:                       # the thumb nearest to the click moves
            a, b = self.start.get(), self.end.get()
            self.grab = self.start if abs(v - a) < abs(v - b) or (v < a and a == b) else self.end
        if self.grab is self.start:
            v = max(self.start_min, min(v, self.end.get(), self.start_max))
        else:
            v = min(self.hi, max(v, self.start.get(), self.end_min))
        if v != self.grab.get():
            self.grab.set(v)

    def draw(self):
        self.delete("all")
        if self.winfo_width() <= 2 * self.PAD * self.s:
            return
        s = self.s
        xa, xb = self.x_of(self.start.get()), self.x_of(self.end.get())
        self.track(xa, xb)
        for x, var in ((xa, self.start), (xb, self.end)):
            self.thumb(x)
            self.create_text(x, (self.TRACK_Y + 27.5) * s, text=self.fmt(var.get()), fill=MUTED, font=theme.px(16))


class Toggle(tk.Canvas):
    """Switch bound to a BooleanVar, in the official app's colours and size: a 62 x 28 px track and a 20 px knob."""

    def __init__(self, parent, var, s):
        super().__init__(parent, width=int(64 * s), height=int(30 * s), bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.var, self.s = var, s
        self.bind("<Button-1>", lambda e: var.set(not var.get()))
        var.trace_add("write", lambda *_: self.draw())
        self.draw()

    def draw(self):
        s, on = self.s, self.var.get()
        self.delete("all")
        track, knob = (theme.ACCENT_DEEP, FG) if on else (theme.SWITCH_OFF, theme.KNOB_OFF)
        w, h, x = 62 * s, 28 * s, (46 if on else 16) * s           # knob centre, from the track's left end

        def paint(d, k):
            d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), h * k / 2, fill=track)
            d.ellipse(((x - 10 * s) * k, (h / 2 - 10 * s) * k, (x + 10 * s) * k, (h / 2 + 10 * s) * k), fill=knob)
        img = smooth_image(self, ("toggle", on, w), w, h, paint)
        if img is not None:
            self.create_image(s, s, image=img, anchor="nw")
        else:
            rounded(self, s, s, s + w, s + h, h / 2, fill=track, outline="")
            self.create_oval(s + x - 10 * s, s + h / 2 - 10 * s, s + x + 10 * s, s + h / 2 + 10 * s, fill=knob,
                             outline="")


class Dropdown(tk.Canvas):
    """The official app's drop-down list: an outlined box (``line``, filled with ``fill``, corners of ``radius``) with
    the choice ``pad`` px from its left and a ▼; clicking opens a menu of ``(value, label)`` options that sets ``var``."""

    def __init__(self, parent, var, options, s, width, height, font, fg=theme.SUBTLE, line=theme.SUBTLE, fill="",
                 radius=0, pad=18, arrow=6):
        super().__init__(parent, width=int(width * s), height=int(height * s), bg=parent["bg"], highlightthickness=0,
                         cursor="hand2")
        self.var, self.labels, self.s, self.font_ = var, dict(options), s, font
        self.fg, self.line, self.fill, self.radius, self.pad, self.arrow = fg, line, fill, radius, pad, arrow
        self.menu = tk.Menu(self, tearoff=0, bg=theme.PANEL, fg=FG, activebackground=TILE_HI, activeforeground=FG,
                            relief="flat", borderwidth=0, font=font)
        for value, label in options:
            self.menu.add_radiobutton(label=label, value=value, variable=var)
        self.bind("<Button-1>", lambda e: self.menu.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height()))
        var.trace_add("write", lambda *_: self.draw())
        self.draw()

    def draw(self):
        s, w, h = self.s, int(self["width"]), int(self["height"])
        self.delete("all")
        if self.radius:
            rounded(self, 1, 1, w - 1, h - 1, self.radius * s, fill=self.fill, outline=self.line)
        else:
            self.create_rectangle(1, 1, w - 1, h - 1, fill=self.fill, outline=self.line, width=1)
        self.create_text(self.pad * s, h / 2, text=self.labels.get(self.var.get(), self.var.get()), anchor="w",
                         fill=self.fg, font=self.font_)
        x, y, a = w - (12 + self.arrow) * s, h / 2, self.arrow * s       # the ▼, ``arrow`` px wide each side
        self.create_polygon(x - a, y - a * .7, x + a, y - a * .7, x, y + a * .8, fill=self.fg, outline="")


class ScrollColumn(tk.Frame):
    """Column whose content scrolls with the mouse wheel when it is taller than the window, with a slim scroll
    bar drawn only then (like the official app's settings column). Fill ``self.inner``."""

    def __init__(self, parent, width, s):
        super().__init__(parent, bg=parent["bg"], width=width)
        self.s = s
        self.view = tk.Canvas(self, bg=self["bg"], highlightthickness=0, width=width - int(10 * s))
        self.view.pack(side="left", fill="both", expand=True)
        self.bar = tk.Canvas(self, bg=self["bg"], highlightthickness=0, width=int(5 * s))
        self.bar.pack(side="right", fill="y")
        self.inner = tk.Frame(self.view, bg=self["bg"])
        self.win = self.view.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.refresh())
        self.view.bind("<Configure>", lambda e: (self.view.itemconfigure(self.win, width=e.width), self.refresh()))
        for w in (self, self.view, self.inner):
            w.bind("<Enter>", lambda e: self._wheel(True), add="+")
            w.bind("<Leave>", lambda e: self._wheel(False), add="+")

    def _wheel(self, on):
        for seq, step in (("<Button-4>", -1), ("<Button-5>", 1), ("<MouseWheel>", 0)):
            if on:
                self.bind_all(seq, lambda e, step=step: self.scroll(step or (-1 if e.delta > 0 else 1)))
            else:
                self.unbind_all(seq)

    def scroll(self, step):
        if self.inner.winfo_reqheight() > self.view.winfo_height():
            self.view.yview_scroll(step * 3, "units")
            self.refresh()

    def refresh(self):
        """Scroll region from the content and the bar's thumb (hidden when everything fits)."""
        h, total = self.view.winfo_height(), max(self.inner.winfo_reqheight(), 1)
        self.view.configure(scrollregion=(0, 0, 0, total), yscrollincrement=int(10 * self.s))
        self.bar.delete("all")
        if total > h > 1:                           # the official app's thin white bar
            top, bottom = self.view.yview()
            self.bar.create_line(.5 * self.s, top * h, .5 * self.s, bottom * h, fill=FG, width=max(1, round(3 * self.s)))


class ColorPicker(tk.Frame):
    """Inline HSV picker in the style of iro.js: hue/saturation wheel, brightness bar, hex field, presets, recents.

    ``on_change(color)`` is called for every user change (dragging calls it repeatedly).
    """
    PRESETS = ["#ff0000", "#ff7a00", "#ffd400", "#4cd964", "#00e5ff", "#0066ff", "#7a00ff", "#ff2bd6", "#ffffff", "#000000"]

    def __init__(self, parent, s, on_change):
        bg = parent["bg"]
        super().__init__(parent, bg=bg)
        self.s, self.on_change = s, on_change
        self.h, self.sat, self.val = 0.0, 1.0, 1.0
        self.recent = []
        d = self.d = int(170 * s)
        top = tk.Frame(self, bg=bg)
        top.pack(anchor="w")
        self.wheel = tk.Canvas(top, width=d, height=d, bg=bg, highlightthickness=0, cursor="crosshair")
        self.wheel.pack(side="left")
        self.img = tk.PhotoImage(master=self, width=d, height=d)
        self._render_wheel(bg)
        self.wheel.create_image(0, 0, image=self.img, anchor="nw")
        self.knob = self.wheel.create_oval(0, 0, 0, 0, outline="#ffffff", width=max(2, round(2 * s)))
        self.bar = tk.Canvas(top, width=int(22 * s), height=d, bg=bg, highlightthickness=0, cursor="hand2")
        self.bar.pack(side="left", padx=int(14 * s))
        self.bar_rects = [self.bar.create_rectangle(0, d * i / 48, 22 * s, d * (i + 1) / 48 + 1, outline="") for i in range(48)]
        # mask the gradient's corners with the background so the bar reads as a rounded pill
        self.bar.create_polygon(rr_points(-3 * s, -3 * s, 25 * s, d + 3 * s, 14 * s), smooth=True, fill="",
                                outline=bg, width=int(7 * s))
        self.bar_knob = self.bar.create_polygon(rr_points(0, 0, 1, 1, 0), smooth=True, fill="",
                                                outline="#ffffff", width=max(2, round(2 * s)))
        for w, fn in ((self.wheel, self._wheel_at), (self.bar, self._bar_at)):
            w.bind("<Button-1>", fn)
            w.bind("<B1-Motion>", fn)
            w.bind("<ButtonRelease-1>", lambda e: self._remember())
        info = tk.Frame(top, bg=bg)
        info.pack(side="left", fill="y")
        self.preview = tk.Canvas(info, width=int(64 * s), height=int(64 * s), bg=bg, highlightthickness=0)
        self.preview.pack(anchor="w")
        self.preview_dot = self.preview.create_oval(2, 2, 62 * s, 62 * s, outline=LINE, width=2)
        self.hex = tk.StringVar()
        e = field(info, self.hex, 8, ("Monospace", 11), s)
        e.master.pack(anchor="w", pady=int(10 * s))
        e.bind("<Return>", lambda ev: self._typed())
        e.bind("<FocusOut>", lambda ev: self._typed())
        tk.Label(info, text=_("Recentes"), bg=bg, fg=MUTED, font=(theme.FAMILY, 8)).pack(anchor="w")
        self.recent_row = tk.Canvas(info, width=int(110 * s), height=int(40 * s), bg=bg, highlightthickness=0)
        self.recent_row.pack(anchor="w")
        presets = tk.Canvas(self, width=int(26 * s * len(self.PRESETS)), height=int(30 * s), bg=bg, highlightthickness=0)
        presets.pack(anchor="w", pady=(int(10 * s), 0))
        for i, c in enumerate(self.PRESETS):
            x = (13 + 26 * i) * s
            dot = presets.create_oval(x - 10 * s, 5 * s, x + 10 * s, 25 * s, fill=c, outline=LINE, width=1)
            presets.tag_bind(dot, "<Button-1>", lambda e, c=c: self.choose(c))
        self._update()

    def _render_wheel(self, bg):
        d, r0 = self.d, self.d / 2
        rows = []
        for y in range(d):
            dy = y - r0 + .5
            row = []
            for x in range(d):
                dx = x - r0 + .5
                r = math.hypot(dx, dy)
                row.append(bg if r > r0 else hsv_to_hex((math.atan2(-dy, dx) / (2 * math.pi)) % 1, r / r0, 1))
            rows.append("{" + " ".join(row) + "}")
        self.img.put(" ".join(rows))

    def color(self):
        return hsv_to_hex(self.h, self.sat, self.val)

    def set(self, c):
        """Show colour ``c`` (``#rrggbb``) without notifying."""
        self.h, self.sat, self.val = hex_to_hsv(c[:7])
        self._update()

    def choose(self, c):
        """Pick colour ``c`` as if the user did it."""
        self.set(c)
        self.on_change(self.color())
        self._remember()

    def _wheel_at(self, e):
        r0 = self.d / 2
        dx, dy = e.x - r0, e.y - r0
        self.h = (math.atan2(-dy, dx) / (2 * math.pi)) % 1
        self.sat = min(math.hypot(dx, dy) / r0, 1.0)
        if self.val < .05:
            self.val = 1.0            # picking a hue while black would show nothing
        self._update()
        self.on_change(self.color())

    def _bar_at(self, e):
        self.val = 1 - min(max(e.y / self.d, 0.0), 1.0)
        self._update()
        self.on_change(self.color())

    def _typed(self):
        t = self.hex.get().strip().lower()
        t = t if t.startswith("#") else "#" + t
        if len(t) == 7 and all(ch in "0123456789abcdef" for ch in t[1:]):
            if t != self.color():
                self.choose(t)
        else:
            self.hex.set(self.color())

    def _remember(self):
        c = self.color()
        self.recent = [c] + [x for x in self.recent if x != c][:5]
        self.recent_row.delete("all")
        s = self.s
        for i, c in enumerate(self.recent):
            x, y = (12 + 24 * (i % 3)) * s, (10 + 20 * (i // 3)) * s
            dot = self.recent_row.create_oval(x - 8 * s, y - 8 * s, x + 8 * s, y + 8 * s, fill=c, outline=LINE)
            self.recent_row.tag_bind(dot, "<Button-1>", lambda e, c=c: self.choose(c))

    def _update(self):
        s, d, r0 = self.s, self.d, self.d / 2
        a, rr = self.h * 2 * math.pi, self.sat * (r0 - 2)
        x, y, k = r0 + rr * math.cos(a), r0 - rr * math.sin(a), 7 * s
        self.wheel.coords(self.knob, x - k, y - k, x + k, y + k)
        for i, item in enumerate(self.bar_rects):
            self.bar.itemconfigure(item, fill=hsv_to_hex(self.h, self.sat, 1 - i / 47))
        y = (1 - self.val) * d
        self.bar.coords(self.bar_knob, *rr_points(2 * s, max(2, y - 4 * s), 20 * s, min(d - 2, y + 4 * s), 4 * s))
        self.preview.itemconfigure(self.preview_dot, fill=self.color())
        self.hex.set(self.color())
