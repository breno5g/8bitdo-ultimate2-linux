"""Mixin: the controller picture (official render or vector drawing), LED rings, the Buttons page callouts, the
per-frame animation and the section icons."""
import time

from . import theme
from .catalog import DISPLAY, GLYPHS
from .drawing import gradient_fill, led_frame, mix, rounded, rr_points, set_color, smooth_outline, stadium
from .geometry import (BACK_ANCHORS, BACK_LEFT, BACK_RIGHT, BEHIND, BODY, DECOR, DECOR_SQUARE, DETAILS, DPAD_ARM,
                       DPAD_CENTER, DPAD_CROSS, DPAD_HALF, HEART, HEART_PX, HEIGHT, ROLES, STICK_WELLS, WIDTH, anchor,
                       drawing, inside)
from .i18n import _
from .theme import ACCENT, BG, BODY_FILL, FG, SEL_FILL, SKINS

# official renders posed like the traced drawing (front view): the drawing's parts are laid over them
FRONT_PICTURES = ("home", "front", "sticks", "rumble", "leds")
# parts the front render does not show (the back view of the Buttons page has them)
PHOTO_HIDDEN = ("LT", "RT", "P1", "P2", "P3", "P4")
BACK_BUTTONS = BACK_LEFT + BACK_RIGHT
# not labelled on the front render (Home and Star, like the official app; they stay clickable on it)
UNLABELLED = BACK_BUTTONS + ("Home", "Star")


class ControllerView:
    """Needs from the App: ``s``, ``skin``, ``model``, ``pictures``, ``ctrl``, ``ctrl_spec``, ``led_items``,
    ``led_glow``, ``_imgs``, ``_photos``, ``swatches``, ``pad_down``, ``pad_axes``, ``press_t``, ``sel_btn``,
    ``_remapped``, ``colors``, ``v`` and the ``select_button``/``show``/``pick_color``/``paint`` methods."""

    # ------------------------------------------------------------ drawing
    def draw_controller(self, c, mode, ox=0, picture=None, zoom=1.0):
        """Draw the controller on canvas ``c``: the official render ``picture`` when it is available
        (:mod:`ultimate2.gui.official`), else the vector drawing.

        mode: ``"home"`` (click opens the Buttons page), ``"map"`` (click selects a button; adds the callouts),
        ``"leds"`` (LEDs are clickable colour targets) or ``"view"`` (live preview only). ``ox`` shifts the drawing
        right and ``zoom`` scales it (logical units of :mod:`ultimate2.gui.geometry`).
        """
        self.ctrl_spec[c] = (ox, picture, zoom)
        photo = self.photo(picture, zoom)
        if mode == "back":                                  # Buttons page, back view: official back render only
            parts = {}
            self.led_items.append((c, []))
            self.led_glow[c] = []
            if photo:
                c.create_image(ox * self.s * zoom + photo["dx"], photo["dy"], image=photo["img"], anchor="nw",
                               tags="photo")
                self.labels(c, zoom, [(BACK_LEFT, BACK_RIGHT)], lambda b: self.render_point(c, photo, *BACK_ANCHORS[b]))
        elif photo is None:
            parts = self._draw_vector(c, mode, ox, zoom)
        else:
            parts = self._draw_photo(c, mode, ox, zoom, picture, photo)
        if mode == "map":
            PARTS, _rings = drawing(self.model.key)
            shown = [b for b in self.buttons if photo is None or b not in UNLABELLED]
            spots = {b: anchor(*PARTS[b][:2]) for b in shown}
            left = sorted((b for b in shown if spots[b][0] < WIDTH / 2), key=lambda b: spots[b][1])
            right = sorted((b for b in shown if spots[b][0] >= WIDTH / 2), key=lambda b: spots[b][1])
            s = self.s * zoom
            self.labels(c, zoom, [(left, right)], lambda b: ((spots[b][0] + ox) * s, spots[b][1] * s))
        if picture == "sticks":
            self.stick_ranges(c)
        elif picture == "triggers" and photo:
            self.trigger_arcs(c, photo)
        self.ctrl[c] = (parts, mode)
        return parts

    def render_point(self, c, photo, x, y):
        """Canvas point of pixel ``(x, y)`` of an official render drawn on ``c``."""
        ox, _picture, zoom = self.ctrl_spec[c]
        return ox * self.s * zoom + photo["ax"] + x * photo["f"], photo["ay"] + y * photo["f"]

    def photo(self, picture, zoom):
        """An official render sized for the drawing at ``zoom``, or None (no render, not the Ultimate 2, or no
        Pillow): ``img`` (PhotoImage) drawn at ``(dx, dy)``, and the transform of the render's own pixels, canvas =
        ``(ax + x * f, ay + y * f)``. Front views are placed so the traced drawing's outline lands on them; other
        views are fitted in the drawing's box (the top view sits low, with room for the trigger arcs above it)."""
        path = self.pictures.get(picture) if picture and self.model.key == "ultimate2" else None
        if path is None:
            return None
        key = (picture, zoom)
        if key not in self._photos:
            try:
                from PIL import Image, ImageTk
                im = Image.open(path).convert("RGBA")
            except (ImportError, OSError):
                return None
            s = self.s * zoom
            x0, y0, x1, y1 = im.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()
            if picture in FRONT_PICTURES:
                f = WIDTH * s / (x1 - x0)
                dx, dy = -x0 * f, 18 * s - y0 * f        # the drawing's outline starts 18 units down
                ax, ay = dx, dy
            else:
                im = im.crop((x0, y0, x1, y1))
                f = min(WIDTH * s / im.width, (HEIGHT - 10) * s / im.height)
                dx = (WIDTH * s - im.width * f) / 2
                dy = (HEIGHT - 16) * s - im.height * f if picture == "triggers" else (HEIGHT * s - im.height * f) / 2
                ax, ay = dx - x0 * f, dy - y0 * f
            im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
            self._photos[key] = dict(img=ImageTk.PhotoImage(im, master=self), dx=dx, dy=dy, ax=ax, ay=ay, f=f)
        return self._photos[key]

    def _draw_photo(self, c, mode, ox, zoom, picture, photo):
        """Official render with the interactive layer on top: invisible parts that light up when pressed, and the
        LED rings."""
        s = self.s * zoom
        c.create_image(ox * s + photo["dx"], photo["dy"], image=photo["img"], anchor="nw", tags="photo")
        self.led_glow[c] = []
        if picture not in FRONT_PICTURES:
            self.led_items.append((c, []))
            return {}
        PARTS, RINGS = drawing(self.model.key)
        P = lambda *xy: [(v + (ox if i % 2 == 0 else 0)) * s for i, v in enumerate(xy)]
        w = max(2, round(2.5 * s))
        leds = []
        if mode == "leds":
            for ring, (x, y, r) in enumerate(RINGS):
                for i in range(12):
                    item = c.create_arc(P(x - r, y - r, x + r, y + r), start=90 - 30 * i - 13, extent=26, style="arc",
                                        outline=SKINS[self.skin]["led_off"], width=5 * s)
                    key = f"single{ring * 12 + i}"
                    c.tag_bind(item, "<Button-1>", lambda e, k=key: self.pick_color(k))
                    self.swatches[key] = (c, item)
                    leds.append(item)
        self.led_items.append((c, leds))
        parts = {}
        for name, (shape, xy, _label) in PARTS.items():
            if name in PHOTO_HIDDEN:
                continue
            base = ("", "", "")
            tag = f"b:{name}"
            if shape == "circle":
                x, y, r = xy
                box = P(x - r - 2, y - r - 2, x + r + 2, y + r + 2)
                glow = c.create_oval(box, outline="", width=w, state="hidden")
                part = c.create_oval(box, fill="", outline="", width=w, tags=tag)
                pts = None
            else:                                           # polygons: bumpers and d-pad arms
                pts = P(*[v for pt in xy[0] for v in pt])
                box = (min(pts[::2]), min(pts[1::2]), max(pts[::2]), max(pts[1::2]))
                glow = c.create_polygon(pts, smooth=True, fill="", outline="", width=w, state="hidden")
                part = c.create_polygon(pts, smooth=True, fill="", outline="", width=w, tags=tag)
            cx, cy = (v * s for v in anchor(shape, xy))
            cx += ox * s
            bx, by = (cx + 14 * s, cy - 6 * s) if shape == "poly" else (box[2], box[1])
            badge = c.create_oval(bx - 3 * s, by - 3 * s, bx + 3 * s, by + 3 * s, fill=ACCENT, outline=BG, state="hidden")
            extra = []
            if name in ("L3", "R3") and mode == "view":     # position dot: the stick test of the Sticks page
                extra = [c.create_oval(cx - 4 * s, cy - 4 * s, cx + 4 * s, cy + 4 * s, fill=ACCENT, outline=BG, tags=tag)]
            parts[name] = dict(body=part, text=None, icon=[], glow=glow, badge=badge, extra=extra, box=box, shape=shape,
                               off=(0.0, 0.0), st=None, glowing=False, base=base, pts=pts, photo=True)
            if mode in ("map", "home"):
                c.tag_bind(tag, "<Button-1>", lambda e, n=name: self.part_clicked(n, mode))
        if mode in ("map", "home"):
            c.tag_bind("photo", "<Button-1>", lambda e: self.photo_clicked(c, e.x, e.y))
        for item in leds:
            c.tag_raise(item)
        return parts

    def photo_clicked(self, c, x, y):
        """Click on the render itself: the part under the pointer, if any, as if it was clicked."""
        ox, _picture, zoom = self.ctrl_spec[c]
        s = self.s * zoom
        parts, mode = self.ctrl[c]
        PARTS, _rings = drawing(self.model.key)
        for name in parts:
            shape, xy, _label = PARTS[name]
            if inside(shape, xy, x / s - ox, y / s):
                return self.part_clicked(name, mode)

    def part_clicked(self, name, mode):
        """A part of a home or Buttons page drawing was clicked: the home page opens the Buttons page, the Buttons
        page the function picker of that button."""
        if mode == "home" and self.preview_only:
            return
        self.flash(name)
        if mode == "home":
            self.select_button(name)
            self.show("buttons")
        else:
            self.open_picker(name)

    def _draw_vector(self, c, mode, ox, zoom):
        s, sk = self.s * zoom, SKINS[self.skin]
        PARTS, RINGS = drawing(self.model.key)                    # this controller's buttons and LED rings
        line = sk.get("line_art", False)                  # outline drawing (no fills, shading or shadows)
        w = max(1, round((2 if line else 1.5) * s))
        P = lambda *xy: [(v + (ox if i % 2 == 0 else 0)) * s for i, v in enumerate(xy)]
        body = P(*[v for pt in BODY for v in pt])
        if mode == "home" and not line:                     # soft glow under the controller
            for k in range(10):
                t = k / 9
                rx, ry = 250 - 140 * t, 46 - 26 * t
                c.create_oval(P(220 - rx, 286 - ry, 220 + rx, 286 + ry), outline="", fill=mix(BG, sk["glow"], .15 + .55 * t))
        if not line:
            c.create_polygon([v + (4 if i % 2 else 0) * s for i, v in enumerate(body)], smooth=True,
                             fill=mix(BG, "#000000", .45), outline="")
        parts = {}
        shadow = mix(sk["body"][1], "#000000", .38)

        def make(name):
            shape, xy, label = PARTS[name]
            tag = f"b:{name}"
            base = sk[ROLES.get(name, "btn")]
            pts = None
            if name in ("L3", "R3"):
                xy = (xy[0], xy[1], xy[2] - 7)          # the cap moves inside its well
            # round face/centre buttons stand out of the body (the d-pad casts one shadow under its whole cross)
            raised = not line and shape == "circle" and ROLES.get(name, "btn") in ("face", "btn", "home")
            if raised:                                      # soft drop shadow on the body below the button
                x, y, r = xy
                c.create_oval(P(x - r + 1.2, y - r + 2.2, x + r + 1.2, y + r + 2.2), fill=shadow, outline="")
            if shape == "circle":
                x, y, r = xy
                box = P(x - r, y - r, x + r, y + r)
                glow = c.create_oval(box, outline="", width=max(2, round(2 * s)), state="hidden")
                part = c.create_oval(box, fill=base[0], outline=base[1], width=w, tags=tag)
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            elif shape == "poly":
                outline, (lx, ly) = xy
                pts = P(*[v for pt in outline for v in pt])
                box = (min(pts[::2]), min(pts[1::2]), max(pts[::2]), max(pts[1::2]))
                glow = c.create_polygon(pts, smooth=True, fill="", outline="", width=max(2, round(2 * s)), state="hidden")
                part = c.create_polygon(pts, smooth=True, fill=base[0], outline=base[1], width=w, tags=tag)
                cx, cy = (lx + ox) * s, ly * s
            else:
                box = P(*xy)
                glow = c.create_polygon(rr_points(*box, 6 * s), smooth=True, fill="", outline="",
                                        width=max(2, round(2 * s)), state="hidden")
                rad = min(4 * s if shape == "rect" else 7 * s, (box[3] - box[1]) / 2)
                part = rounded(c, *box, rad, fill=base[0], outline=base[1], width=w, tags=tag)
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            extra = [c.create_oval(cx - 7 * s, cy - 7 * s, cx + 7 * s, cy + 7 * s, outline=base[1], tags=tag),
                     c.create_arc(cx - 15 * s, cy - 15 * s, cx + 15 * s, cy + 15 * s, start=100, extent=80,
                                  style="arc", outline=mix(base[0], "#ffffff", .25), width=2 * s, tags=tag)] \
                if name in ("L3", "R3") else []
            if shape == "circle" and raised:                # dome: darker lower rim and a small specular spot
                x1, y1, x2, y2 = box
                rr = (x2 - x1) / 2
                extra += [c.create_arc(x1 + 1, y1 + 1, x2 - 1, y2 - 1, start=200, extent=140, style="arc",
                                       outline=mix(base[0], "#000000", .22), width=max(1, round(1.6 * s)), tags=tag),
                          c.create_oval(x1 + rr * .45, y1 + rr * .28, x1 + rr * 1.05, y1 + rr * .7,
                                        fill=mix(base[0], "#ffffff", .7), outline="", tags=tag)]
            size = 10 if ROLES.get(name) == "face" else 7
            text = c.create_text(cx, cy, text=label, fill=base[2], font=theme.font(size, "bold"), tags=tag) if label else None
            icon = []
            if name == "Home":                              # pixel heart, recoloured like a label
                k = HEART_PX * s
                x0, y0 = cx - len(HEART[0]) * k / 2, cy - len(HEART) * k / 2
                icon = [c.create_rectangle(x0 + i * k, y0 + j * k, x0 + (i + 1) * k, y0 + (j + 1) * k, fill=base[2],
                                           outline="", tags=tag)
                        for j, row in enumerate(HEART) for i, px in enumerate(row) if px == "X"]
            bx, by = (cx + 14 * s, cy - 6 * s) if shape == "poly" else (box[2], box[1])
            badge = c.create_oval(bx - 3 * s, by - 3 * s, bx + 3 * s, by + 3 * s, fill=ACCENT, outline=BODY_FILL, state="hidden")
            parts[name] = dict(body=part, text=text, icon=icon, glow=glow, badge=badge, extra=extra, box=box, shape=shape,
                               off=(0.0, 0.0), st=None, glowing=False, base=base, pts=pts)
            if mode in ("map", "home"):
                c.tag_bind(tag, "<Button-1>", lambda e, n=name: self.part_clicked(n, mode))

        for name in BEHIND:
            make(name)
        dx0, dy0 = DPAD_CENTER
        if line:
            c.create_polygon(body, smooth=True, fill=BG, outline=sk["line"], width=max(2, round(2.6 * s)))
            self.line_details(c, P, sk, s)
            for x, y, r in STICK_WELLS:
                c.create_oval(P(x - r, y - r, x + r, y + r), fill=BG, outline=sk["line"], width=w)
        else:
            self._imgs[c] = gradient_fill(c, smooth_outline([(x * s, y * s) for x, y in BODY]),
                                          int(WIDTH * s), int(HEIGHT * s), sk["body"], bevel=round(20 * s))
            c.create_image(ox * s, 0, image=self._imgs[c], anchor="nw")
            c.create_polygon(body, smooth=True, fill="", outline=sk["line"], width=max(1, round(2 * s)))
            for x, y, r in STICK_WELLS:
                c.create_oval(P(x - r, y - r, x + r, y + r), fill=sk["well"], outline="")
            cross = [v for x, y in DPAD_CROSS for v in (x, y)]  # one rounded cross under the four arms: no seams
            c.create_polygon(P(*[v + (1 if i % 2 == 0 else 2) for i, v in enumerate(cross)]), smooth=True, fill=shadow,
                             outline="")
            c.create_polygon(P(*cross), smooth=True, fill=sk["dpad"][0], outline=mix(sk["dpad"][0], "#ffffff", .15),
                             width=max(1, round(1.5 * s)))
        for x1, y1, x2, y2 in DECOR:                        # non-configurable face details
            c.create_polygon(P(*stadium(x1, y1, x2, y2)), fill=BG if line else sk["btn"][0],
                             outline=sk["line"] if line else sk["btn"][1], width=w if y2 - y1 > 2 else 1)
        rounded(c, *P(*DECOR_SQUARE), 1.5 * s, fill="", outline=sk["line"] if line else sk["btn"][2], width=max(1, w - 1))
        leds, glow = [], []
        for ring, (x, y, r) in enumerate(RINGS):          # soft halo behind the light ring
            for i in range(12):
                glow.append(c.create_arc(P(x - r, y - r, x + r, y + r), start=90 - 30 * i - 15, extent=30, style="arc",
                                         outline=sk["led_off"], width=(2 if line else 11) * s))
        for ring, (x, y, r) in enumerate(RINGS):
            for i in range(12):
                item = c.create_arc(P(x - r, y - r, x + r, y + r), start=90 - 30 * i - 15.5, extent=31, style="arc",
                                    outline=sk["led_off"], width=(6 if mode == "leds" else 4.5) * s)
                if mode == "leds":
                    key = f"single{ring * 12 + i}"
                    c.tag_bind(item, "<Button-1>", lambda e, k=key: self.pick_color(k))
                    self.swatches[key] = (c, item)
                leds.append(item)
        self.led_items.append((c, leds))
        self.led_glow[c] = glow
        for name in PARTS:
            if name not in BEHIND:
                make(name)
        if line:                                            # hollow rounded cross with an X, over the d-pad parts
            half = DPAD_HALF
            c.create_polygon(P(*[v for pt in DPAD_CROSS for v in pt]), smooth=True, fill="", outline=sk["line"], width=w)
            for sx in (-1, 1):
                c.create_line(P(dx0 - half, dy0 - half * sx, dx0 + half, dy0 + half * sx), fill=sk["line"], width=w)
        arrows = {} if line else {(0, -1): "Up", (0, 1): "Down", (-1, 0): "Left", (1, 0): "Right"}
        if not line:
            c.create_oval(P(dx0 - 4, dy0 - 4, dx0 + 4, dy0 + 4), fill="#a6a6ae", outline="#d8d8de")   # metal centre
        for (dx, dy), name in arrows.items():
            x, y = dx0 + (DPAD_ARM - 12) * dx, dy0 + (DPAD_ARM - 12) * dy
            c.create_polygon(P(x + 5 * dx, y + 5 * dy, x - 5 * dy - 3 * dx, y - 5 * dx - 3 * dy,
                               x + 5 * dy - 3 * dx, y + 5 * dx - 3 * dy), fill="#6a6a72", outline="", tags=f"b:{name}")
        if mode == "leds":
            for item in leds:
                c.tag_raise(item)
        return parts

    def line_details(self, c, P, sk, s):
        """Thin grey construction lines of the outline drawing: grip contours and the inner arch."""
        g, w = sk["detail"], max(1, round(1.3 * s))
        for pts in DETAILS:
            c.create_line(P(*[v for pt in pts for v in pt]), fill=g, width=w, smooth=True, capstyle="round")

    def glyph(self, fn):
        """Short label of a function, like the glyphs of the official mapping page."""
        return GLYPHS.get(fn, self.display.get(fn, fn))

    def labels(self, c, zoom, columns, point):
        """Buttons page: the current function of each button in a column on its side of the picture, with a leader
        to the button (horizontal, then straight to it), like the official app. ``columns``: ``[(left, right)]``
        button names top to bottom; ``point(button)``: canvas point the leader ends on. Clicking a label opens the
        function picker of its button."""
        s, ox = self.s * zoom, self.ctrl_spec[c][0]
        for left, right in columns:
            for names, x in ((left, (ox - 48) * s), (right, (ox + WIDTH + 48) * s)):
                n = len(names)
                for i, b in enumerate(names):
                    y = (70 + (i * 200 / (n - 1) if n > 1 else 100)) * s
                    tx, ty = point(b)
                    edge = x + (24 if x < tx else -24) * s
                    bend = tx - 26 * s if x < tx else tx + 26 * s
                    bend = max(bend, edge) if x < tx else min(bend, edge)
                    tag = f"co:{b}"
                    line = c.create_line(edge, y, bend, y, tx, ty, fill=theme.LEADER, width=max(1, round(1.3 * s)),
                                         tags="callout")
                    box = c.create_rectangle(x - 22 * s, y - 13 * s, x + 22 * s, y + 13 * s, fill=BG, outline="",
                                             tags=(tag, "callout"))
                    text = c.create_text(x, y, text="", fill=theme.GLYPH, font=theme.font(13, "bold"),
                                         tags=(tag, "callout"))
                    c.tag_bind(tag, "<Button-1>", lambda e, b=b: (self.flash(b), self.open_picker(b)))
                    c.tag_bind(tag, "<Enter>", lambda e, b=b: self.hover_label(b, True))
                    c.tag_bind(tag, "<Leave>", lambda e, b=b: self.hover_label(b, False))
                    self.label_items[b] = dict(canvas=c, text=text, line=line, box=box, st=None, hover=False)
        if c.find_withtag("photo"):
            c.tag_raise("callout", "photo")          # leaders over the render, under the parts

    def hover_label(self, b, on):
        self.label_items[b]["hover"] = on
        self.label_items[b]["st"] = None
        self.paint_labels()

    def paint_labels(self):
        """Function glyph of each label: white while pressed or hovered, accent when remapped."""
        for b, it in self.label_items.items():
            fn = self.v["keys"][b].get()
            c = it["canvas"]
            c.itemconfigure(it["text"], text=self.glyph(fn))
            pressed = b in self.pad_down or fn in self.pad_down
            st = "hot" if pressed or it["hover"] else "mapped" if b in self._remapped else "base"
            if st != it["st"]:
                it["st"] = st
                c.itemconfigure(it["text"], fill={"hot": FG, "mapped": ACCENT, "base": theme.GLYPH}[st])
                c.itemconfigure(it["line"], fill=ACCENT if st == "hot" else theme.LEADER)

    def stick_ranges(self, c):
        """Sticks page: a disk the size of each stick's range around it, with its dead zone, like the official app
        (translucent over the render; an outline over the drawing)."""
        c.delete("range")
        ox, picture, zoom = self.ctrl_spec[c]
        s = self.s * zoom
        photo = self.photo(picture, zoom)
        PARTS, _rings = drawing(self.model.key)
        for side, part in (("left", "L3"), ("right", "R3")):
            x, y, _r = PARTS[part][1]
            cx, cy = (x + ox) * s, y * s
            r = max(6, 52 * self.v["sticks"][f"{side}_end"].get() / 128) * s
            dead = 52 * self.v["sticks"][f"{side}_start"].get() / 128 * s
            if photo:
                c.create_image(cx, cy, image=self.disk(round(r)), tags="range")
            else:
                c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=theme.ACCENT_DEEP, width=max(2, round(2 * s)),
                              tags="range")
            if dead > 1:
                c.create_oval(cx - dead, cy - dead, cx + dead, cy + dead, outline=ACCENT, width=1, tags="range")
        if photo:
            c.tag_raise("range", "photo")            # over the render, under the live stick dots
        else:
            c.tag_raise("range")

    def disk(self, r):
        """Translucent disk of radius ``r`` pixels (Pillow is there whenever an official render is)."""
        if ("disk", r) not in self._photos:
            from PIL import Image, ImageDraw, ImageTk
            im = Image.new("RGBA", (2 * r + 1, 2 * r + 1), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse((0, 0, 2 * r, 2 * r), fill=(41, 82, 104, 215))
            self._photos[("disk", r)] = ImageTk.PhotoImage(im, master=self)
        return self._photos[("disk", r)]

    def trigger_arcs(self, c, photo):
        """Triggers page: the official app's accent arcs rising from LT and RT over the top view."""
        s = self.s * self.ctrl_spec[c][2]
        x0, y0 = self.ctrl_spec[c][0] * s + photo["dx"], photo["dy"]
        w, h = photo["img"].width(), photo["img"].height()
        for side in (1, -1):
            fx = (lambda t: x0 + t * w) if side == 1 else (lambda t: x0 + (1 - t) * w)
            pts = (fx(.38), y0 + .17 * h, fx(.27), y0 - .02 * h, fx(.17), y0 - .30 * h)
            c.create_line(*pts, smooth=True, fill=ACCENT, width=max(2, round(3 * s)), tags="arcs")
            c.create_oval(pts[0] - 5 * s, pts[1] - 5 * s, pts[0] + 5 * s, pts[1] + 5 * s, fill=FG, outline=ACCENT,
                          width=max(2, round(2 * s)), tags="arcs")

    def apply_skin(self, name):
        """Redraw every controller drawing with another skin (chosen from the controller's edition)."""
        self.skin = name
        self.label_items = {}
        for c, (parts, mode) in list(self.ctrl.items()):
            c.delete("all")
            self.led_items = [x for x in self.led_items if x[0] is not c]
            new = self.draw_controller(c, mode, *self.ctrl_spec[c])
            if mode == "map":
                self.map_items = new
            elif mode == "home":
                self.home_items = new
        if self.colors:
            for k in self.swatches:
                self.paint(k)
        self.refresh_mapping()

    def icon(self, c, kind, x, y, color=FG):
        """Line icon of a section (tab bar and home buttons), centred on ``(x, y)`` in logical units."""
        s, w = self.s, max(1, round(1.6 * self.s))
        P = lambda *xy: [v * s for v in xy]
        tag = "icon"
        stroke = dict(outline=color, disabledoutline=theme.MUTED, width=w, tags=tag)
        ink = dict(fill=color, disabledfill=theme.MUTED, tags=tag)
        if kind == "buttons":
            for dx, dy in ((0, -9), (0, 9), (-9, 0), (9, 0)):
                c.create_oval(P(x + dx - 4, y + dy - 4, x + dx + 4, y + dy + 4), **stroke)
        elif kind == "sticks":
            for r in (13, 7, 2):
                c.create_oval(P(x - r, y - r, x + r, y + r), **stroke)
        elif kind == "triggers":
            rounded(c, *P(x - 9, y - 13, x + 9, y + 13), 8 * s, fill="", **stroke)
            c.create_line(P(x - 9, y - 2, x + 9, y - 2), width=w, **ink)
        elif kind == "rumble":
            rounded(c, *P(x - 6, y - 11, x + 6, y + 11), 2 * s, fill="", **stroke)
            for dx in (-12, 12):
                c.create_line(P(x + dx, y - 11, x + dx - 3, y - 6, x + dx + 3, y, x + dx - 3, y + 6, x + dx, y + 11),
                              width=w, **ink)
        elif kind == "gyro":
            c.create_oval(P(x - 14, y - 6, x + 14, y + 6), **stroke)
            c.create_oval(P(x - 6, y - 14, x + 6, y + 14), **stroke)
            c.create_oval(P(x - 2, y - 2, x + 2, y + 2), outline="", **ink)
        elif kind == "leds":
            c.create_oval(P(x - 6, y - 6, x + 6, y + 6), **stroke)
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
                c.create_line(P(x + dx * 9, y + dy * 9, x + dx * 13, y + dy * 13), width=w, **ink)
        elif kind == "settings":                            # gear: ring and eight teeth
            c.create_oval(P(x - 9, y - 9, x + 9, y + 9), **stroke)
            c.create_oval(P(x - 3.5, y - 3.5, x + 3.5, y + 3.5), **stroke)
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
                c.create_line(P(x + dx * 9, y + dy * 9, x + dx * 13, y + dy * 13), width=round(3 * s), **ink)
        elif kind == "profiles":                            # sliders on a sheet
            rounded(c, *P(x - 11, y - 14, x + 11, y + 14), 2 * s, fill="", **stroke)
            for dy, dx in ((-7, 3), (0, -3), (7, 2)):
                c.create_line(P(x - 6, y + dy, x + 6, y + dy), width=w, **ink)
                c.create_oval(P(x + dx - 2.5, y + dy - 2.5, x + dx + 2.5, y + dy + 2.5), **ink, outline="")
        elif kind == "firmware":                            # chip with pins
            c.create_rectangle(P(x - 9, y - 9, x + 9, y + 9), **stroke)
            c.create_rectangle(P(x - 4, y - 4, x + 4, y + 4), outline="", **ink)
            for k in (-5, 0, 5):
                for a, b, a2, b2 in ((x + k, y - 9, x + k, y - 13), (x + k, y + 9, x + k, y + 13),
                                     (x - 9, y + k, x - 13, y + k), (x + 9, y + k, x + 13, y + k)):
                    c.create_line(P(a, b, a2, b2), width=w, **ink)
        elif kind == "gamepad":                             # the Firmware page's device card
            pts = (x - 24, y - 10, x + 24, y - 10, x + 30, y + 14, x + 18, y + 18, x + 9, y + 8, x - 9, y + 8,
                   x - 18, y + 18, x - 30, y + 14)
            c.create_polygon(P(*pts), smooth=True, fill="", **stroke)
            c.create_line(P(x - 17, y - 1, x - 9, y - 1), width=w, **ink)
            c.create_line(P(x - 13, y - 5, x - 13, y + 3), width=w, **ink)
            for dx, dy in ((12, -4), (17, 0), (12, 4), (7, 0)):
                c.create_oval(P(x + dx - 1.6, y + dy - 1.6, x + dx + 1.6, y + dy + 1.6), outline="", **ink)
        else:  # profile
            c.create_oval(P(x - 5, y - 13, x + 5, y - 3), **stroke)
            c.create_arc(P(x - 11, y - 1, x + 11, y + 21), start=0, extent=180, style="arc", **stroke)

    # ------------------------------------------------------------ live state
    def flash(self, name):
        """Ripple on a button (mouse click feedback; real presses come from the joystick reader)."""
        self.press_t[name] = time.time()

    def trigger_level(self, name):
        """0..1 pressure of LT/RT from the joystick axes (js reports -32767 released .. 32767 full)."""
        axis = {"LT": 2, "RT": 5}.get(name)
        return None if axis is None else (self.pad_axes.get(axis, -32767) + 32767) / 65534

    def style(self, c, parts, mode, now):
        """Per-frame look of each part: pressed > trigger pressure > selected > normal, plus ripple and stick motion.
        Parts laid over an official render only get outlines: a fill would hide the render."""
        s = self.s * self.ctrl_spec.get(c, (0, None, 1))[2]
        for name, p in parts.items():
            # the extras (L4/R4/PL/PR) send no input of their own: light them when the function they output arrives
            fn = self.v["keys"][name].get() if name in DISPLAY and not self.preview_only else name
            level = self.trigger_level(fn)
            photo = p.get("photo") and not p["base"][0]
            if name in self.pad_down or fn in self.pad_down:
                st = ("" if photo else ACCENT, ACCENT, BG)
            elif level and level > .02:
                st = ("" if photo else mix(p["base"][0], ACCENT, level), ACCENT, p["base"][2])
            elif mode == "map" and name == self.sel_btn and not photo:    # renders: the picker shows it
                st = (SEL_FILL, ACCENT, ACCENT)
            else:
                st = p["base"]
            if st != p["st"]:
                p["st"] = st
                c.itemconfigure(p["body"], fill=st[0], outline=st[1])
                for item in [p["text"], *p["icon"]]:
                    if item:
                        c.itemconfigure(item, fill=st[2])
            badge = mode == "map" and name in self._remapped and not p.get("photo")   # renders: the labels say it
            c.itemconfigure(p["badge"], state="normal" if badge else "hidden")
            t = now - max(self.press_t.get(name, -1e9), self.press_t.get(fn, -1e9))
            if t < theme.PULSE:
                k = t / theme.PULSE
                g = (2 + 9 * k) * s
                x1, y1, x2, y2 = p["box"]
                ox, oy = p["off"]
                box = (x1 - g + ox, y1 - g + oy, x2 + g + ox, y2 + g + oy)
                if p["shape"] == "poly":            # grow the outline around its centre
                    mx, my, f = (x1 + x2) / 2, (y1 + y2) / 2, 1 + g / max((x2 - x1) / 2, 1)
                    c.coords(p["glow"], *[(v - (mx if i % 2 == 0 else my)) * f + (mx if i % 2 == 0 else my)
                                          for i, v in enumerate(p["pts"])])
                else:
                    c.coords(p["glow"], *(box if p["shape"] == "circle" else rr_points(*box, 6 * s + g)))
                c.itemconfigure(p["glow"], outline=mix(ACCENT, BODY_FILL, k), state="normal")
                p["glowing"] = True
            elif p["glowing"]:
                c.itemconfigure(p["glow"], state="hidden")
                p["glowing"] = False
            if name in ("L3", "R3"):
                ax = (0, 1) if name == "L3" else (3, 4)
                tx, ty = (self.pad_axes.get(a, 0) / 32767 * (14 if p.get("photo") else 6) * s for a in ax)
                dx, dy = tx - p["off"][0], ty - p["off"][1]
                if abs(dx) + abs(dy) > .5:
                    for item in [p["body"], p["text"], p["badge"], *p["extra"]]:
                        if item:
                            c.move(item, dx, dy)
                    p["off"] = (tx, ty)
        if mode in ("map", "back"):
            self.paint_labels()

    def select_button(self, name):
        self.sel_btn = name
        self.map_choice.set(self.v["keys"][name].get())
        self.refresh_mapping()

    def refresh_mapping(self):
        """Badge every button whose function differs from its default; update the side panel."""
        dflt = self._defaults(self.slot)["mapping"] if self.doc else {}
        self._remapped = {b for b in self.buttons if dflt and self.v["keys"][b].get() != dflt[b]}
        cur = self.v["keys"][self.sel_btn].get()
        self.map_title.configure(text=_("Botão {}").format(self.display.get(self.sel_btn, self.sel_btn)))
        self.map_sub.configure(text=_("função atual: {}").format(self.display.get(cur, cur) or "—"))
        now = time.time()
        for c, (parts, mode) in self.ctrl.items():
            self.style(c, parts, mode, now)

    def animate(self):
        """Live LED preview, button presses and stick motion on the drawing of the visible page."""
        now = time.time()
        c = self.page_canvas.get(self.page)                 # Profiles, Firmware and the picker have none
        if c is None:
            self.after(theme.FRAME_MS, self.animate)
            return
        parts, mode = self.ctrl[c]
        self.style(c, parts, mode, now)
        if self.colors:
            frame = led_frame(self.v["theme"].get(), self.colors, self.v["hot_speed"].get(), now)
            halo = mix(SKINS[self.skin]["body"][1], "#000000", .35)
            for item, color in zip(next(l for cv, l in self.led_items if cv is c), frame):
                set_color(c, item, color)
            for g, color in zip(self.led_glow[c], frame):
                set_color(c, g, mix(color, halo, .7))
        self.after(theme.FRAME_MS, self.animate)
