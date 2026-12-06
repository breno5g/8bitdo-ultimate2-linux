"""Reusable rounded widgets drawn on canvases: Pill, panel, field, Slider, Toggle, Popup and more."""
import tkinter as tk
import tkinter.font as tkfont

from . import theme
from .drawing import mix, rounded, smooth_image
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


class Popup(tk.Toplevel):
    """A menu drawn like the official app's (Tk's own menus have short rows): a rounded panel of ``row`` px rows, each
    a label with its icon on the ``icons`` side, ``pad`` px of panel above and below, at root position ``(x, y)``.
    ``rows``: ``(label, image or None, command)``, optionally a fourth item, the icon under the pointer; ``under``:
    the colour behind its corners. The row under the pointer is lit, its label white. A click outside it or Escape
    closes it."""

    def __init__(self, master, s, rows, x, y, width, under, icons="right", row=44, pad=0, fg=None, on_close=None):
        super().__init__(master)
        self.overrideredirect(True)
        self.rows, self.on_close = rows, on_close
        w, h = round(width * s), round((row * len(rows) + 2 * pad) * s)
        c = self.canvas = tk.Canvas(self, width=w, height=h, bg=under, highlightthickness=0)
        c.pack()
        img = smooth_image(c, ("popup", w, h, s), w, h,
                           lambda d, k: d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), 4 * s * k, fill=TILE_HI), box=True)
        if img is not None:
            c.create_image(0, 0, image=img, anchor="nw")
        else:
            rounded(c, 0, 0, w, h, 4 * s, fill=TILE_HI, outline="")
        self.fg, self.s, self.row, self.pad = fg or theme.SUBTLE, s, row, pad
        self.labels, self.icons, self.hits = [], [], []
        for i, (label, img, _cmd, *_lit) in enumerate(rows):
            top, mid, tag = (pad + i * row) * s, (pad + (i + .5) * row) * s, f"row{i}"
            self.hits.append(c.create_rectangle(0, top, w, top + row * s, fill="", outline="", tags=tag))
            self.labels.append(c.create_text((54 if icons == "left" else 20) * s, mid, text=label, anchor="w",
                                             fill=self.fg, font=theme.px(14), tags=tag))
            self.icons.append(c.create_image(10 * s if icons == "left" else w - 20 * s, mid, image=img or "",
                                             anchor="w" if icons == "left" else "e", tags=tag))
            c.tag_bind(tag, "<Button-1>", lambda e, i=i: self.choose(i))
            c.tag_bind(tag, "<Enter>", lambda e, i=i: self.light(i, True))
            c.tag_bind(tag, "<Leave>", lambda e, i=i: self.light(i, False))
        self.geometry(f"+{x}+{y}")
        self.bind("<Button-1>", lambda e: self.close() if e.widget is self else None)   # grabbed: a click elsewhere
        self.bind("<Escape>", lambda e: self.close())
        self.update_idletasks()
        try:
            self.grab_set()
        except tk.TclError:                         # not viewable (a withdrawn main window): nothing to grab
            pass
        self.focus_set()

    def light(self, i, on):
        """Row ``i`` under the pointer: the official lighter box 4 px in from the sides, white label and icon."""
        c, s = self.canvas, self.s
        c.delete("lit")
        label, img, _cmd, *lit = self.rows[i]
        c.itemconfigure(self.labels[i], fill=FG if on else self.fg)
        c.itemconfigure(self.icons[i], image=(lit[0] if on and lit and lit[0] else img) or "")
        if not on:
            return
        w, h, top = int(c.cget("width")) - 8 * s, self.row * s, (self.pad + i * self.row) * s
        box = smooth_image(c, ("popup-lit", w, h), w, h,
                           lambda d, k: d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), 3 * s * k, fill=theme.MENU_HOVER),
                           box=True)
        item = (c.create_image(4 * s, top, image=box, anchor="nw", tags="lit") if box is not None else
                rounded(c, 4 * s, top, 4 * s + w, top + h, 3 * s, fill=theme.MENU_HOVER, outline="", tags="lit"))
        c.tag_lower(item, self.hits[i])             # under the row's hit area: the pointer stays on the row

    def choose(self, i):
        self.close()
        self.rows[i][2]()

    def close(self):
        self.grab_release()
        self.destroy()
        if self.on_close:
            self.on_close()


class Pill(tk.Canvas):
    """Rounded button/chip: fill, hover, optional colour dot (canvas tag ``"dot"``); stretches with its cell."""

    def __init__(self, parent, text, s, cmd=None, fill=TILE_HI, fg=FG, hover=LINE, font=None, radius=None,
                 padx=16, pady=8, dot=False, dy=0, hover_fg=None):
        font = font or (theme.FAMILY, 10)
        f = tkfont.Font(root=parent, font=font)
        self.dot_w = int(22 * s) if dot else 0
        w, h = f.measure(text) + int(2 * padx * s) + self.dot_w, f.metrics("linespace") + int(2 * pady * s)
        super().__init__(parent, width=w, height=h, bg=parent["bg"], highlightthickness=0, cursor="hand2" if cmd else "")
        self.text, self.font_, self.s, self.radius = text, font, s, radius
        self.fill, self.fg, self.hover, self.base, self.dot = fill, fg, hover, fill, dot
        self.dot_fill = "#000000"
        self.cmd, self.dy = cmd, dy                 # dy: the label this much lower (official dialog buttons: up)
        self.hover_fg, self.hovered = hover_fg, False   # hover_fg: the label's colour under the pointer
        self.bind("<Configure>", lambda e: self.draw())
        if cmd:
            self.bind("<Button-1>", lambda e: cmd())
        if hover:
            self.bind("<Enter>", lambda e: self._hover(True))
            self.bind("<Leave>", lambda e: self._hover(False))
        self.draw()

    def _hover(self, on):
        self.hovered = on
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
        fg = self.hover_fg if self.hovered and self.hover_fg else self.fg
        self.create_text(cx, h / 2 + self.dy * self.s, text=self.text, fill=fg, font=self.font_)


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
    firmware's limits; ``fmt`` turns a value into the number shown. ``labels``: fixed texts under the two thumbs
    instead (the official trigger ranges always show 0 and 100); ``tip``: the dragged thumb's value then shows in a
    white box above it, through this format."""

    def __init__(self, parent, start, end, lo, hi, s, fmt=str, start_min=None, start_max=None, end_min=None,
                 labels=None, tip=None):
        self.start, self.end, self.fmt, self.labels, self.tip_fmt, self.tip = start, end, fmt, labels, tip, None
        self.start_min = lo if start_min is None else start_min
        self.start_max = hi if start_max is None else start_max
        self.end_min = lo if end_min is None else end_min
        self.grab = None
        super().__init__(parent, start, lo, hi, s)
        self.configure(height=int(54 * s))
        end.trace_add("write", lambda *_: self.draw())
        self.bind("<ButtonRelease-1>", lambda e: self.release())

    def release(self):
        self.grab = None
        if self.tip is not None:
            self.tip.place_forget()

    def show_tip(self):
        """The dragged thumb's value in the official white box, 41 px above the track."""
        if self.tip_fmt is None or self.grab is None:
            return
        s = self.s
        if self.tip is None:
            self.tip = tk.Label(self.master, bg=FG, fg=TILE_HI, font=theme.px(14))
        self.tip.configure(text=self.tip_fmt(self.grab.get()))
        self.tip.place(x=self.winfo_x() + self.x_of(self.grab.get()), y=self.winfo_y() + (self.TRACK_Y - 41) * s,
                       anchor="s", width=int(38 * s), height=int(23 * s))
        self.tip.lift()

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
        self.show_tip()

    def draw(self):
        self.delete("all")
        if self.winfo_width() <= 2 * self.PAD * self.s:
            return
        s = self.s
        xa, xb = self.x_of(self.start.get()), self.x_of(self.end.get())
        self.track(xa, xb)
        for i, (x, var) in enumerate(((xa, self.start), (xb, self.end))):
            self.thumb(x)
            text = self.labels[i] if self.labels else self.fmt(var.get())
            self.create_text(x, (self.TRACK_Y + 27.5) * s, text=text, fill=MUTED, font=theme.px(16))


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
