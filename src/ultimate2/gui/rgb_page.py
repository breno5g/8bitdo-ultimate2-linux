"""Mixin: the RGB tab, laid out like the official app's (measured on its screens; see DESIGN.md).

A panel with two tabs. **Default** lists the effects (off, Tracing RGB = the controller's "hotwheel" theme, Background
RGB = its "dynamic" theme); the rings of the picture show the effect's colour and the panel edits it (its colour and,
unlike the official app, its background colour too). **Custom** gives each LED its own colour: a click on a ring picks
one LED, Ctrl adds or removes one, "Sync left/right RGB" picks the matching LED of the other ring too, and the panel
edits the picked LEDs; the rings show each LED's colour, the picked ones with a light blue rim (the official app shows
two blues instead, which previews nothing). The colour editor is the official one: preset colours, a hue/saturation
wheel, hex / R / G / B fields and a Dark-Light bar; dragging on the wheel or the bar previews the colour and the
controller gets it when the button is released. Choosing a tab or an effect switches the controller at once, like the
official tabs.
"""
import math
import tkinter as tk

from . import theme
from .drawing import hex_to_hsv, hsv_to_hex, mix, rounded, set_color, smooth_image
from .i18n import _
from .theme import ACCENT, ACCENT_DEEP, BG, FG, PANEL, RGB_FG, RGB_LABEL, SKINS, THEME_NAMES
from .widgets import Dropdown, Slider

LEFT, TOP, WIDTH = 48, 196, 300       # the panel (official px)
VIEW, VIEW_X = 270, 54                # its scrolling part: top (the tabs stay), left (clear of the round corners)
SHORT, TALL = 300, 496                # its height without and with the colour editor
PRESETS = ("#a70e0e", "#610ea7", "#0e0ea7", "#0e5aa7", "#0ea70e", "#a7a70e", "#a7710e")   # the official row
EFFECTS = (5, 3, 2)                   # the Default tab's list: off, Tracing RGB, Background RGB (LED themes)
KEYS = {2: "dyn", 3: "hot"}           # an effect's colours in self.colors: <key>_color, <key>_bg
EDITOR_AT = {4: 322, 2: 345, 3: 435}  # y of the editor's first line ("Default") per theme
WHEEL_R, KNOB_R = 88, 78              # the wheel's radius; how far from its middle its handle goes
BAR_X, BAR_W, BAR_H = 72, 252, 24     # the Dark-Light bar
FIELDS = {"hex": ("#", 241, 166.5, 258, 70, 324), "r": ("R", 269, 208.5, 295, 30, 321),  # label, its x, y from the
          "g": ("G", 269, 251.5, 295, 30, 321), "b": ("B", 269, 294.5, 295, 30, 321)}    # editor, underline, text end


class SpeedSlider(Slider):
    """The official RGB speed slider: a 6 px light blue track and a round blue thumb with a white rim."""

    def __init__(self, *args):
        super().__init__(*args)
        self.configure(height=int(30 * self.s))

    def track(self, x1, x2):
        s, y, pad = self.s, self.TRACK_Y * self.s, self.PAD * self.s
        self.create_line(pad, y, self.winfo_width() - pad, y, fill=theme.TRACK, width=6 * s)
        self.create_line(x1, y, x2, y, fill=ACCENT, width=6 * s)

    def thumb(self, x):
        s, y = self.s, self.TRACK_Y * self.s

        def paint(d, k):
            d.ellipse((0, 0, 24 * s * k - 1, 24 * s * k - 1), fill=FG)
            d.ellipse((2 * s * k, 2 * s * k, 22 * s * k - 1, 22 * s * k - 1), fill=theme.RGB_KNOB)
        img = smooth_image(self, ("rgb-knob", s), 24 * s, 24 * s, paint)
        if img is not None:
            self.create_image(x, y, image=img)
        else:
            self.create_oval(x - 11 * s, y - 11 * s, x + 11 * s, y + 11 * s, fill=theme.RGB_KNOB, outline=FG,
                             width=2 * s)


class RgbPage:
    """Builds and paints the RGB tab (see :class:`ultimate2.gui.app.App`)."""

    def _p_leds(self, p):
        s = self.s
        self.led_sel, self.led_last, self.led_hover = set(), None, None
        self.led_sync = False
        self.led_effect = tk.IntVar(value=3)         # the Default tab's effect, kept while Custom is shown
        self.led_row = "color"                       # the effect colour being edited: color or bg
        self.rgb_hsv = (0.0, 0.0, 1.0)               # the editor's colour (keeps hue and saturation when black)
        self._rgb_imgs = []
        self.rgb_dragging = None                     # wheel_at / bar_at while the button is held on them
        self.rgb_panel = self.put(tk.Canvas(p, bg=BG, highlightthickness=0, width=int(WIDTH * s),
                                            height=int(SHORT * s)), LEFT, TOP - 170)
        for tab in (False, True):
            tag = f"tab{int(tab)}"
            self.rgb_panel.tag_bind(tag, "<Enter>", lambda e, t=tab: self.light_tab(t, True))
            self.rgb_panel.tag_bind(tag, "<Leave>", lambda e, t=tab: self.light_tab(t, False))
            self.rgb_panel.tag_bind(tag, "<Button-1>", lambda e, t=tab: (self.light_tab(t, False), self.show_tab(t)))
        self.rgb_view = v = tk.Canvas(self.rgb_panel, bg=PANEL, highlightthickness=0)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            v.bind(seq, self.scroll_rgb)
        v.bind("<Button-1>", self.rgb_press)       # on the widget: a drag repaints the items under the pointer
        v.bind("<B1-Motion>", self.rgb_drag)
        v.bind("<ButtonRelease-1>", self.rgb_release)
        for tag in ("wheel", "bar"):
            self.hand(v, tag)
        self.effect_box = Dropdown(v, self.led_effect, [(t, _(THEME_NAMES[t])) for t in EFFECTS], s, 253, 37,
                                   theme.px(16), fg=RGB_FG, line=RGB_FG, fill=theme.DISABLED_FILL, radius=3, pad=20,
                                   arrow=7)
        self.speed = SpeedSlider(v, self.v["hot_speed"], 1, 15, s)
        self.rgb_fields = {k: tk.StringVar() for k in FIELDS}
        self.rgb_entries = {}
        for k, var in self.rgb_fields.items():
            e = self.rgb_entries[k] = tk.Entry(v, textvariable=var, bg=PANEL, fg=FG, insertbackground=FG,
                                               selectbackground=ACCENT_DEEP, relief="flat", highlightthickness=0,
                                               borderwidth=0, justify="right", font=theme.px(16))
            e.bind("<Return>", lambda ev, k=k: (self.focus_set(), self.typed_color(k)))
            e.bind("<FocusOut>", lambda ev, k=k: self.typed_color(k))
        self.led_effect.trace_add("write", lambda *_a: self.effect_chosen())
        self.v["theme"].trace_add("write", lambda *_a: (self.theme_changed(), self.apply_theme()))
        self.v["hot_speed"].trace_add("write", lambda *_a: self.paint_speed())
        self.bind("<Escape>", lambda e: self.led_clear() if self.page == "leds" else None, add="+")
        self.text(p, _("Segure Ctrl para escolher vários"), 1033, 667 - 170, 14, theme.RGB_HINT, "e")
        self.page_picture(p, "leds", "leds")
        self.paint_rgb()

    def light_tab(self, custom, on):
        """A tab under the pointer: the other tab brightens, with the hand cursor (the open one stays as it is)."""
        if custom != self.rgb_custom():
            self.rgb_panel.itemconfigure(f"tab{int(custom)}-text", fill=FG if on else RGB_FG)
            self.rgb_panel.configure(cursor="hand2" if on else "")

    def hand(self, c, tag):
        """The hand cursor over the items tagged ``tag`` (the user's rule for anything clickable); a drag keeps it
        (the handle moving under the pointer sends a Leave)."""
        c.tag_bind(tag, "<Enter>", lambda e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda e: None if self.rgb_dragging else c.configure(cursor=""))

    # ------------------------------------------------------------ state
    def rgb_custom(self):
        return self.v["theme"].get() == 4

    def theme_changed(self):
        """A theme from the controller or a tab: the Default tab's list follows a theme it lists."""
        t = self.v["theme"].get()
        if t in EFFECTS and self.led_effect.get() != t:
            self.led_effect.set(t)                   # effect_chosen paints
        else:
            self.paint_rgb()

    def effect_chosen(self):
        t = self.led_effect.get()
        if self.rgb_custom() or self.v["theme"].get() == t:
            self.paint_rgb()
        else:
            self.v["theme"].set(t)

    def show_tab(self, custom):
        """Custom is the per-LED theme; Default the effect chosen in its list."""
        self.v["theme"].set(4 if custom else self.led_effect.get())

    def rgb_key(self):
        """The ``self.colors`` key the editor shows, or None (nothing to edit: off, or no LED picked)."""
        if self.rgb_custom():
            return None if self.led_last is None else f"single{self.led_last}"
        t = self.led_effect.get()
        return f"{KEYS[t]}_{self.led_row}" if t in KEYS else None

    def rgb_color(self, key=None):
        return self.colors.get(key or self.rgb_key(), "#000000")[:7]

    # ------------------------------------------------------------ LEDs on the picture
    def bind_led(self, c, item, i):
        """Make arc ``item`` of the RGB tab's picture LED ``i`` (called by the controller drawing)."""
        c.tag_bind(item, "<Button-1>", lambda e: self.led_click(i, bool(e.state & 4)))
        c.tag_bind(item, "<Enter>", lambda e: self.led_lit(i))
        c.tag_bind(item, "<Leave>", lambda e: self.led_lit(None))

    def led_targets(self, i):
        """LED ``i`` and, with Sync left/right, the same LED of the other ring."""
        return {i, (i + 12) % 24} if self.led_sync else {i}

    def led_click(self, i, ctrl=False):
        """A click on LED ``i``: it alone is picked; with Ctrl it is added, or removed if it was picked. From the
        Default tab the panel turns to Custom."""
        if not self.rgb_custom():
            self.led_sel, self.led_last = set(), None
            self.show_tab(True)
        targets = self.led_targets(i)
        if ctrl and i in self.led_sel:
            self.led_sel -= targets
            if self.led_last in targets:
                self.led_last = min(self.led_sel, default=None)
        else:
            self.led_sel = self.led_sel | targets if ctrl else targets
            self.led_last = i
        self.paint_rgb()

    def led_clear(self):
        self.led_sel, self.led_last = set(), None
        self.paint_rgb()

    def led_lit(self, i):
        """The LED under the pointer (None: none): brighter on Custom, and the hand cursor."""
        self.led_hover = i
        self.page_canvas["leds"].configure(cursor="" if i is None else "hand2")
        self.paint_rings()

    def paint_rings(self):
        """The rings of the RGB tab's picture: on Custom 12 segments in the LEDs' colours (the picked ones with a
        light blue rim, the one under the pointer lighter); on Default one ring in the effect's colour (black when off)."""
        c = self.page_canvas["leds"]
        items = next(l for cv, l in self.led_items if cv is c)
        custom, t = self.rgb_custom(), self.led_effect.get()
        effect = self.rgb_color(f"{KEYS[t]}_color") if t in KEYS else theme.RGB_OFF
        extent = 27.5 if custom else 30.5
        colors = [effect] * len(items)
        marks = self.led_sel if custom else set()
        if custom:
            colors = [self.rgb_color(f"single{i}") for i in range(len(items))]
            if self.led_hover is not None:
                colors[self.led_hover] = mix(colors[self.led_hover], FG, .3)
        for i, item in enumerate(items):
            c.itemconfigure(item, start=90 - 30 * (i % 12) - extent / 2, extent=extent)
        smooth = self.ring_images(c, items, colors, extent, marks)
        for i, (item, color) in enumerate(zip(items, colors)):       # the arcs take the clicks; seen without Pillow
            set_color(c, item, "" if smooth else ACCENT if i in marks else color)
        halo = mix(SKINS[self.skin]["body"][1], "#000000", .35)
        for g, color in zip(self.led_glow[c], colors):
            set_color(c, g, mix(color, halo, .7))

    def ring_images(self, c, items, colors, extent, marks):
        """The rings drawn antialiased (Tk draws thick arcs jagged), one picture per ring, just under the arcs; the
        LEDs in ``marks`` get a light blue rim. False without Pillow."""
        state = (tuple(colors), extent, frozenset(marks), tuple(c.coords(items[0])) if items else ())
        if state == getattr(self, "_rings_state", None) and c.find_withtag("rings"):
            return True
        self._rings_state, self._rings_imgs = state, []
        for ring in range(len(items) // 12):
            arcs = items[ring * 12:ring * 12 + 12]
            x1, y1, x2, y2 = c.coords(arcs[0])
            w, rim = float(c.itemcget(arcs[0], "width")), 3 * self.s
            out = w / 2 + rim + 1
            left, top = math.floor(x1 - out), math.floor(y1 - out)
            size = math.ceil(x2 + out) - left, math.ceil(y2 + out) - top

            def paint(d, k, x1=x1, y1=y1, x2=x2, y2=y2, w=w, rim=rim, left=left, top=top, ring=ring):
                def band(i, half, more, fill):       # Pillow: clockwise degrees, the stroke inside the box
                    box = ((x1 - half - left) * k, (y1 - half - top) * k, (x2 + half - left) * k, (y2 + half - top) * k)
                    start = 90 - 30 * i - extent / 2 - more
                    d.arc(box, -start - extent - 2 * more, -start, fill=fill, width=round(2 * half * k))
                for i in range(12):                  # the rims first: the segments beside cover what spills over
                    if ring * 12 + i in marks:
                        band(i, w / 2 + rim, 1.2, ACCENT)
                for i in range(12):
                    band(i, w / 2, 0, colors[ring * 12 + i])
            img = smooth_image(c, None, *size, paint)
            if img is None:
                c.delete("rings")
                return False
            self._rings_imgs.append(img)
            if c.find_withtag(f"ring{ring}"):         # changed in place: nothing blinks while dragging
                c.itemconfigure(f"ring{ring}", image=img)
            else:
                c.tag_lower(c.create_image(left, top, image=img, anchor="nw", tags=("rings", f"ring{ring}")), arcs[0])
        return True

    # ------------------------------------------------------------ the panel
    def at(self, x, y):
        """Point of the scrolling part for the official ``(x, y)``."""
        return (x - VIEW_X) * self.s, (y - VIEW) * self.s

    def label(self, text, x, y, size=18, fg=RGB_FG, anchor="w", **kw):
        return self.rgb_view.create_text(*self.at(x, y), text=text, anchor=anchor, fill=fg, font=theme.px(size), **kw)

    def disc_image(self, color, d):
        """An antialiased disc ``d`` px across, not cached (colours change while dragging), or None without Pillow."""
        s = self.s
        return smooth_image(self, None, d * s, d * s,
                            lambda dr, k: dr.ellipse((0, 0, d * s * k - 1, d * s * k - 1), fill=color))

    def disc(self, x, y, color, d, tag):
        """A disc ``d`` px across centred on the official ``(x, y)`` (kept until the next paint)."""
        s, (cx, cy) = self.s, self.at(x, y)
        img = self.disc_image(color, d)
        if img is None:
            r = d / 2 * s
            return self.rgb_view.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, outline="", tags=tag)
        self._rgb_imgs.append(img)
        return self.rgb_view.create_image(cx, cy, image=img, tags=tag)

    def paint_rgb(self):
        """The panel for the current state (tab, effect, picked LEDs), then the rings. Built again only when its
        layout changes; else only its colours change (a rebuild remaps its fields and list: they blink)."""
        s, c, v = self.s, self.rgb_panel, self.rgb_view
        custom = self.rgb_custom()
        editing = self.rgb_key() is not None
        layout = (custom, self.led_effect.get(), editing, self.led_row, self.led_sync)
        old, self._rgb_layout = getattr(self, "_rgb_layout", None), layout
        if layout == old:
            if editing:
                self.paint_colour()
            self.paint_rings()
            return
        h = TALL if editing else SHORT
        self._rgb_imgs = []
        c.configure(height=int(h * s))
        c.delete("all")
        bg = smooth_image(c, ("rgb-panel", h, s), WIDTH * s, h * s, lambda d, k: d.rounded_rectangle(
            (0, 0, WIDTH * s * k - 1, h * s * k - 1), 6 * s * k, fill=PANEL))
        if bg is not None:
            c.create_image(0, 0, image=bg, anchor="nw")
        else:
            rounded(c, 0, 0, WIDTH * s, h * s, 6 * s, fill=PANEL, outline="")
        for tab, x0, text in ((False, 72, _("Padrão")), (True, 222, _("Personalizado"))):
            on, tag = tab == custom, f"tab{int(tab)}"
            c.create_rectangle((x0 - 24 - LEFT) * s, 0, (x0 + 126 - LEFT) * s, 66 * s, fill="", outline="", tags=tag)
            c.create_text((x0 + 50 - LEFT) * s, 29 * s, text=text, font=theme.px(20), tags=(tag, f"{tag}-text"),
                          fill=ACCENT if on else RGB_FG)
            if on:
                c.create_line((x0 - LEFT) * s, 58 * s, (x0 + 102 - LEFT) * s, 58 * s, fill=ACCENT,
                              width=max(1, round(2 * s)))
        view_w, view_h = 290 - (VIEW_X - LEFT), h - (VIEW - TOP)
        c.create_window((VIEW_X - LEFT) * s, (VIEW - TOP) * s, window=v, anchor="nw", width=int(view_w * s),
                        height=int(view_h * s))
        v.delete("all")
        bottom = self.paint_rgb_top(custom)
        if editing:
            bottom = self.paint_editor(EDITOR_AT[4 if custom else self.led_effect.get()], custom)
        self.rgb_region = (max(bottom - VIEW, view_h), view_h)
        v.configure(scrollregion=(0, 0, view_w * s, self.rgb_region[0] * s))
        if old is None or layout[:3] != old[:3]:     # another tab, effect or editor starts at its top
            v.yview_moveto(0)
        self.paint_scrollbar()
        self.paint_rings()

    def paint_rgb_top(self, custom):
        """Custom: the Sync row. Default: the effect list (and Tracing's speed). Returns the bottom of what it drew."""
        s, v = self.s, self.rgb_view
        if custom:
            self.label(_("Sincronizar RGB esquerdo/direito"), 72, 289, tags="sync")
            on = self.led_sync

            def box(d, k):
                d.rectangle((0, 0, 18 * s * k - 1, 18 * s * k - 1), outline=FG, width=round(s * k))
                if on:
                    d.line([(4 * s * k, 9.5 * s * k), (7.5 * s * k, 13 * s * k), (14 * s * k, 5 * s * k)], fill=FG,
                           width=round(2 * s * k), joint="curve")
            img = smooth_image(v, ("rgb-sync", s, on), 18 * s, 18 * s, box, box=True)
            x, y = self.at(306, 279)
            if img is not None:
                v.create_image(x, y, image=img, anchor="nw", tags="sync")
            else:
                v.create_rectangle(x, y, x + 17 * s, y + 17 * s, outline=FG, fill=ACCENT if on else PANEL, tags="sync")
            v.create_rectangle(*self.at(66, 276), *self.at(330, 306), fill="", outline="", tags="sync")
            v.tag_bind("sync", "<Button-1>", lambda e: self.toggle_sync())
            self.hand(v, "sync")
            return 322
        v.create_window(*self.at(71, 288), window=self.effect_box, anchor="nw")
        if self.led_effect.get() != 3:
            return 326
        self.label(_("Velocidade"), 72, 360)
        self.label(self.v["hot_speed"].get(), 323, 362, 13, fg=RGB_LABEL, anchor="e", tags="speed")
        v.create_window(*self.at(52, 394 - Slider.TRACK_Y), window=self.speed, anchor="nw", width=int(292 * s))
        return 410

    def paint_speed(self):
        self.rgb_view.itemconfigure("speed", text=self.v["hot_speed"].get())

    def toggle_sync(self):
        """Sync left/right RGB: from now on a picked LED brings the matching one of the other ring; the LEDs picked
        so far bring theirs at once (their colours change with the next edit)."""
        self.led_sync = not self.led_sync
        if self.led_sync:
            self.led_sel = {j for i in self.led_sel for j in self.led_targets(i)}
        self.paint_rgb()

    def paint_editor(self, d, custom):
        """The official colour editor, its first line at ``d``: preset colours, the colour row(s), the wheel with its
        fields, the Dark-Light bar. Returns its bottom."""
        s, v = self.s, self.rgb_view
        self.label(_("Padrão"), 72, d - 1)
        for k, preset in enumerate(PRESETS):
            tag = f"preset{k}"
            self.disc(84 + 38 * k, d + 42.5, preset, 22, tag)
            v.tag_bind(tag, "<Button-1>", lambda e, c=preset: self.pick_rgb(c))
            self.hand(v, tag)
        rows = [("color", _("Cor"))] if custom else [("color", _("Cor")), ("bg", _("Fundo"))]
        self.rgb_other = None                        # the colour of the row the wheel does not edit
        for n, (row, text) in enumerate(rows):
            y, tag = d + 117 + 40 * n, f"row-{row}" if len(rows) > 1 else "swatch"
            chosen, live = len(rows) > 1 and row == self.led_row, custom or row == self.led_row
            if not live:
                self.rgb_other = f"{KEYS[self.led_effect.get()]}_{row}"
            self.label(text, 72, y - 1, fg=FG if chosen else RGB_FG, tags=tag)
            self.disc(310, y + 3.5, PANEL, 27, (tag, "live-disc" if live else "other-disc"))   # paint_colour fills it
            if len(rows) > 1:                        # ours: two rows, a ring on the one the wheel edits
                x, cy = self.at(310, y + 3.5)
                v.create_oval(x - 16.5 * s, cy - 16.5 * s, x + 16.5 * s, cy + 16.5 * s, width=max(1, round(s)),
                              outline=FG if chosen else "", tags=tag)
                v.create_rectangle(*self.at(66, y - 18), *self.at(330, y + 22), fill="", outline="", tags=tag)
                v.tag_bind(tag, "<Button-1>", lambda e, r=row: self.choose_row(r))
                self.hand(v, tag)
        d += 40 * (len(rows) - 1)
        cx, cy = self.at(160, d + 232)
        wheel = self.wheel_image()
        if wheel is not None:
            v.create_image(cx, cy, image=wheel, tags="wheel")
        else:
            v.create_oval(cx - WHEEL_R * s, cy - WHEEL_R * s, cx + WHEEL_R * s, cy + WHEEL_R * s, fill=RGB_FG,
                          outline="", tags="wheel")
        self.handle_ring(cx, cy, 9, ("wheel", "knob"))
        self.wheel_centre = (cx, cy)
        for k, (text, lx, dy, line_x, line_w, end) in FIELDS.items():
            self.label(text, lx, d + dy, 16, fg=RGB_LABEL)
            e = self.rgb_entries[k]
            v.create_window(*self.at(end + 2, d + dy + 2), window=e, anchor="e", width=int((line_w + 4) * s),
                            height=int(20 * s))
            v.create_line(*self.at(line_x, d + dy + 12.5), *self.at(line_x + line_w, d + dy + 12.5), fill=FG,
                          width=max(1, round(s)))
        self.label(_("Escuro"), 72, d + 343, 10, fg=FG)
        self.label(_("Claro"), 331, d + 343, 10, fg=FG, anchor="e")
        self.bar_x0, self.bar_y0 = x0, y0 = self.at(BAR_X, d + 355)
        if wheel is not None:                        # paint_colour draws the bar (a plain box without Pillow)
            v.create_image(x0, y0, anchor="nw", tags=("bar", "barimg"))
        else:
            v.create_rectangle(x0, y0, x0 + BAR_W * s, y0 + BAR_H * s, outline="", tags=("bar", "barimg"))
        self.handle_ring(x0, y0, 8, ("bar", "barknob"))
        self.paint_colour()
        return d + 402

    def paint_colour(self):
        """The colour being edited on the editor's live parts: the swatches, the handles, the bar and the fields.
        Changed in place, not drawn again: nothing blinks or loses the pointer while dragging."""
        s, v = self.s, self.rgb_view
        color = self.rgb_color()
        if color != hsv_to_hex(*self.rgb_hsv):       # another colour than the one the editor was left on
            self.rgb_hsv = hex_to_hsv(color)
        hue, sat, val = self.rgb_hsv
        self._rgb_live = {}
        for tag, fill in (("live-disc", color), ("other-disc", self.rgb_color(self.rgb_other))):
            for item in v.find_withtag(tag):
                if v.type(item) == "image":
                    v.itemconfigure(item, image=self._rgb_live.setdefault(tag, self.disc_image(fill, 27)))
                else:
                    v.itemconfigure(item, fill=fill)
        cx, cy = self.wheel_centre
        a, r = 2 * math.pi * hue, sat * KNOB_R * s
        self.move_ring("knob", cx + r * math.sin(a), cy - r * math.cos(a), 9)
        top = hsv_to_hex(hue, sat, 1)
        bar = self._rgb_live["bar"] = self.bar_image(top)
        v.itemconfigure("barimg", **({"fill": top} if bar is None else {"image": bar}))
        self.move_ring("barknob", self.bar_x0 + val * BAR_W * s, self.bar_y0 + BAR_H / 2 * s, 8)
        values = {"hex": color[1:].upper(), "r": int(color[1:3], 16), "g": int(color[3:5], 16), "b": int(color[5:], 16)}
        typing = str(self.tk.call("focus"))          # (focus_get fails while a drop-down menu is open)
        for k, e in self.rgb_entries.items():
            if typing != str(e):                     # what is being typed stays
                self.rgb_fields[k].set(values[k])

    def move_ring(self, tag, x, y, r):
        """Move a handle (:meth:`handle_ring`) to the view point ``(x, y)``."""
        s, v = self.s, self.rgb_view
        if v.type(tag) == "image":
            v.coords(tag, x, y)
        else:
            v.coords(tag, x - (r - 1) * s, y - (r - 1) * s, x + (r - 1) * s, y + (r - 1) * s)

    def handle_ring(self, x, y, r, tag):
        """The official handle: a white ring ``r`` px out, 2 px thick, centred on the view point ``(x, y)``."""
        s = self.s
        img = smooth_image(self, ("rgb-ring", r, s), 2 * r * s, 2 * r * s, lambda d, k: d.ellipse(
            (0, 0, 2 * r * s * k - 1, 2 * r * s * k - 1), outline=FG, width=round(2 * s * k)))
        if img is None:
            return self.rgb_view.create_oval(x - (r - 1) * s, y - (r - 1) * s, x + (r - 1) * s, y + (r - 1) * s,
                                             outline=FG, width=max(1, round(2 * s)), tags=tag)
        return self.rgb_view.create_image(x, y, image=img, tags=tag)

    def choose_row(self, row):
        self.led_row = row
        self.paint_rgb()

    def wheel_image(self):
        """The official hue/saturation wheel: red at the top, the hues clockwise, white in the middle (cached)."""
        s = self.s

        def paint(d, k):
            from PIL import Image
            n = round(2 * WHEEL_R * s * k)
            for deg in range(360):                   # hue slices; PIL's angles start at 3 o'clock
                d.pieslice((0, 0, n - 1, n - 1), deg - 90.6, deg - 89.4, fill=hsv_to_hex(deg / 360, 1, 1))
            fade = Image.radial_gradient("L").resize((n, n)).point(lambda x: max(0, 255 - x * 255 // 128))
            d._image.paste((255, 255, 255, 255), (0, 0), fade)       # white fading out to the rim
        return smooth_image(self, ("rgb-wheel", s), 2 * WHEEL_R * s, 2 * WHEEL_R * s, paint, k=2)

    def bar_image(self, top):
        """The Dark-Light bar: a pill from black to ``top`` (None without Pillow)."""
        try:
            from PIL import Image, ImageDraw, ImageTk
        except ImportError:
            return None
        k, s = 4, self.s
        w, h = round(BAR_W * s * k), round(BAR_H * s * k)
        ramp = Image.linear_gradient("L").rotate(90).resize((w, h))      # black at the left
        im = Image.composite(Image.new("RGBA", (w, h), top), Image.new("RGBA", (w, h), "#000000"), ramp)
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), h / 2, fill=255)
        im.putalpha(mask)
        return ImageTk.PhotoImage(im.resize((round(BAR_W * s), round(BAR_H * s)), Image.LANCZOS), master=self)

    def paint_scrollbar(self):
        """The official thin white bar at the panel's right: as long as the part shown, where it is shown."""
        s, c = self.s, self.rgb_panel
        c.delete("scroll")
        region, shown = self.rgb_region
        top = min(self.rgb_view.canvasy(0) / s, region - shown)       # (yview: wrong until the view is laid out)
        track = int(c.cget("height")) / s - 94       # from y 285 to 5 px above the panel's bottom
        y0, y1 = 89 + track * top / region, 89 + track * (top + shown) / region
        rounded(c, 293 * s, y0 * s, 296 * s, y1 * s, 1.5 * s, fill=FG, outline="", tags="scroll")

    def scroll_rgb(self, e):
        self.rgb_view.yview_scroll(-1 if e.num == 4 or getattr(e, "delta", 0) > 0 else 1, "units")
        self.paint_scrollbar()

    # ------------------------------------------------------------ editing a colour
    def rgb_press(self, e):
        """The button pressed in the panel: on the wheel or the bar it starts a drag (other items have their own
        clicks)."""
        tags = self.rgb_view.gettags("current")
        self.rgb_dragging = self.wheel_at if "wheel" in tags else self.bar_at if "bar" in tags else None
        self.rgb_drag(e)

    def rgb_drag(self, e):
        if self.rgb_dragging:
            self.rgb_dragging(e)

    def rgb_release(self, _e):
        """The end of a drag: the colour previewed goes to the controller."""
        if self.rgb_dragging:
            self.rgb_dragging = None
            self.changed()

    def wheel_at(self, e):
        """The wheel: the angle gives the hue, the distance from the middle the saturation."""
        cx, cy = self.wheel_centre
        x, y = self.rgb_view.canvasx(e.x) - cx, self.rgb_view.canvasy(e.y) - cy
        hue = math.atan2(x, -y) / (2 * math.pi) % 1
        self.set_hsv(hue, min(1.0, math.hypot(x, y) / (KNOB_R * self.s)), self.rgb_hsv[2])

    def bar_at(self, e):
        x = (self.rgb_view.canvasx(e.x) - self.bar_x0) / (BAR_W * self.s)
        self.set_hsv(self.rgb_hsv[0], self.rgb_hsv[1], min(1.0, max(0.0, x)))

    def set_hsv(self, hue, sat, val):
        """A colour from a drag: previewed only, saved on release."""
        self.rgb_hsv = (hue, sat, val)
        self.apply_color(hsv_to_hex(hue, sat, val), save=False)

    def pick_rgb(self, color):
        """A preset colour, or one typed in the fields."""
        self.rgb_hsv = hex_to_hsv(color)
        self.apply_color(color)

    def typed_color(self, k):
        """Field ``k`` left or confirmed: its colour if it holds one, else the field shows the colour again."""
        color, text = self.rgb_color(), self.rgb_fields[k].get().strip().lstrip("#")
        try:
            if k == "hex":
                new = "#" + f"{int(text, 16):06x}" if len(text) == 6 else color
            else:
                i = {"r": 1, "g": 3, "b": 5}[k]
                new = color[:i] + f"{max(0, min(255, int(text))):02x}" + color[i + 2:]
        except ValueError:
            new = color
        if new == color:
            self.paint_colour()
        else:
            self.pick_rgb(new)

    def apply_color(self, color, save=True):
        """``color`` on what the editor shows: the picked LEDs, or the effect's colour; ``save`` sends it."""
        key = self.rgb_key()
        if key is None:
            return
        for k in [f"single{i}" for i in self.led_sel] if self.rgb_custom() else [key]:
            self.colors[k] = color
        self.paint_colour()
        self.paint_rings()
        if save:
            self.changed()
