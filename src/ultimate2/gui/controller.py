"""Mixin: the controller picture (official render or vector drawing), LED rings, the Buttons page callouts, the
per-frame animation and the section icons."""
import time
import tkinter.font as tkfont

from . import theme
from .catalog import DISPLAY, GLYPHS
from .drawing import (gradient_fill, led_frame, mix, rounded, rr_points, set_color, smooth_image, smooth_outline,
                      stadium)
from .geometry import (BACK_ROOM, BEHIND, BODY, DECOR, DECOR_SQUARE, DETAILS, DPAD_ARM,
                       DPAD_CENTER, DPAD_CROSS, DPAD_HALF, HEART, HEART_PX, HEIGHT, OFFICIAL_LEADERS, ROLES, STICK_WELLS,
                       WIDTH, anchor, drawing, inside)
from .theme import ACCENT, BG, BODY_FILL, FG, SEL_FILL, SKINS

# official renders posed like the traced drawing (front view): the drawing's parts are laid over them
FRONT_PICTURES = ("home", "front", "sticks", "rumble", "leds")
# parts the front render does not show (the back view of the Buttons page has them)
PHOTO_HIDDEN = ("LT", "RT", "P1", "P2", "P3", "P4")
STICK_DISK = (66, 95, 109, 225)
LEADER_DY = {"front": 1.5, "back": -1}               # px, the official leaders against our placement of the renders      # the Sticks page's disks: nearly opaque, the stick shows through a little


class ControllerView:
    """Needs from the App: ``s``, ``skin``, ``model``, ``pictures``, ``ctrl``, ``ctrl_spec``, ``led_items``,
    ``led_glow``, ``_imgs``, ``_photos``, ``pad_down``, ``pad_axes``, ``press_t``, ``sel_btn``, ``_remapped``,
    ``colors``, ``v`` and the ``select_button``/``show``/``bind_led``/``paint_rings`` methods."""

    # ------------------------------------------------------------ drawing
    def draw_controller(self, c, mode, ox=0, picture=None, zoom=1.0):
        """Draw the controller on canvas ``c``: the official render ``picture`` when it is available
        (:mod:`ultimate2.gui.official`), else the vector drawing.

        mode: ``"home"`` (click opens the Buttons page), ``"map"`` (click selects a button; adds the callouts),
        ``"macro"`` / ``"macroback"`` (the Macros tab: the callouts, a click picks the button a macro goes to),
        ``"leds"`` (the LEDs are picked with a click: :mod:`ultimate2.gui.rgb_page`) or ``"view"`` (live preview only). ``ox`` shifts the drawing
        right and ``zoom`` scales it (logical units of :mod:`ultimate2.gui.geometry`).
        """
        self.ctrl_spec[c] = (ox, picture, zoom)
        self.overlay_items.pop(c, None)                     # a redraw drops the old overlay
        photo = self.photo(picture, zoom)
        if mode in ("back", "macroback"):                   # back views: official back render only
            parts = {}
            self.led_items.append((c, []))
            self.led_glow[c] = []
            if photo:
                c.create_image(ox * self.s * zoom + photo["dx"], photo["dy"], image=photo["img"], anchor="nw",
                               tags="photo")
                self.labels(c, zoom, self.official_routes(c, photo, "back"), macro=mode == "macroback")
        elif photo is None:
            parts = self._draw_vector(c, mode, ox, zoom)
        else:
            parts = self._draw_photo(c, mode, ox, zoom, picture, photo)
        if mode in ("map", "macro"):
            self.labels(c, zoom, self.official_routes(c, photo, "front") if photo else self.drawn_routes(c, zoom),
                        macro=mode == "macro")
        self.ctrl[c] = (parts, mode)
        if mode == "macroback":
            c.move("all", 0, BACK_ROOM * self.s)
        if picture == "sticks":
            self.stick_overlay(c)
        elif picture == "triggers" and photo:
            self.trigger_overlay(c, photo)
        elif picture == "rumble":
            self.vibration_overlay(c)
        return parts

    def image(self, key, h, opacity=1.0, trim=False, ink=False):
        """Official icon ``key`` (:mod:`ultimate2.gui.official`) ``h`` logical pixels tall, its proportions kept,
        drawn at ``opacity`` (PhotoImage, cached), or None when the official app or Pillow is missing. ``trim`` drops
        the picture's transparent margin first; ``ink`` drops it after sizing the whole picture (its scale kept)."""
        path = self.pictures.get(key)
        if path is None:
            return None
        if (key, h, opacity, trim, ink) not in self._photos:
            try:
                from PIL import Image, ImageTk
                im = Image.open(path).convert("RGBA")
            except (ImportError, OSError):
                return None
            if trim:
                im = im.crop(im.getchannel("A").getbbox())
            px = max(1, round(h * self.s))
            im = im.resize((max(1, round(im.width * px / im.height)), px), Image.LANCZOS)
            if ink:
                im = im.crop(im.getchannel("A").getbbox())
            if opacity < 1:
                im.putalpha(im.getchannel("A").point(lambda a: round(a * opacity)))
            self._photos[(key, h, opacity, trim, ink)] = ImageTk.PhotoImage(im, master=self)
        return self._photos[(key, h, opacity, trim, ink)]

    def glyph_image(self, fn, state, h):
        """The official glyph of function ``fn`` in ``state`` (normal, enter or selection), or None."""
        return self.image(f"glyph-{fn}-{state}", h) or self.image(f"glyph-{fn}-normal", h)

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
                    item = c.create_arc(P(x - r, y - r, x + r, y + r), start=90 - 30 * i - 13.75, extent=27.5,
                                        style="arc", outline=SKINS[self.skin]["led_off"], width=11 * s)   # official size
                    self.bind_led(c, item, ring * 12 + i)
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
            parts[name] = dict(body=part, text=None, icon=[], glow=glow, badge=badge, extra=[], box=box, shape=shape,
                               off=(0.0, 0.0), st=None, glowing=False, base=base, pts=pts, photo=True)
            if mode in ("map", "home", "macro"):
                c.tag_bind(tag, "<Button-1>", lambda e, n=name: self.part_clicked(n, mode))
        if mode in ("map", "home", "macro"):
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
        if mode == "macro":
            return self.macro_key_clicked(name)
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
                    self.bind_led(c, item, ring * 12 + i)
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

    def official_routes(self, c, photo, view):
        """The official app's labels and leaders over its ``view`` render, in canvas coordinates (see
        :data:`ultimate2.gui.geometry.OFFICIAL_LEADERS`)."""
        dy = LEADER_DY[view] * self.s                      # measured: where the official lines sit on screen

        def point(x, y):
            px, py = self.render_point(c, photo, x, y)
            return px, py + dy
        return {b: (point(*label), [point(*p) for p in points]) for b, (label, points) in OFFICIAL_LEADERS[view].items()}

    def drawn_routes(self, c, zoom):
        """Labels in a column on each side of the vector drawing, top to bottom like their buttons, with a leader
        (horizontal, then straight to the button)."""
        ox = self.ctrl_spec[c][0]
        s = self.s * zoom
        PARTS, _rings = drawing(self.model.key)
        spots = {b: anchor(*PARTS[b][:2]) for b in self.buttons}
        left = sorted((b for b in spots if spots[b][0] < WIDTH / 2), key=lambda b: spots[b][1])
        right = sorted((b for b in spots if spots[b][0] >= WIDTH / 2), key=lambda b: spots[b][1])
        step = 230 / max(max(len(left), len(right)) - 1, 1)
        routes = {}
        for names, x in ((left, (ox - 69) * s), (right, (ox + WIDTH + 69) * s)):
            for i, b in enumerate(names):
                y = (48 + i * step) * s
                tx, ty = (spots[b][0] + ox) * s, spots[b][1] * s
                edge = x + (24 if x < tx else -24) * s
                bend = tx - 26 * s if x < tx else tx + 26 * s
                bend = max(bend, edge) if x < tx else min(bend, edge)
                routes[b] = ((x, y), [(edge, y), (bend, y), (tx, ty)])
        return routes

    def labels(self, c, zoom, routes, macro=False):
        """Mapping page: the current function of each button beside the picture, with its leader to the button, like
        the official app. ``routes``: button -> (label centre, leader points), canvas coordinates. Clicking a label
        opens the function picker of its button; on the Macros tab (``macro``) it picks the button for a macro."""
        s = self.s * zoom
        store = self.macro_label_items if macro else self.label_items
        for b, ((x, y), points) in routes.items():
            tag = f"co:{b}"
            line = c.create_line(*[v for p in points for v in p], fill=theme.LEADER, width=max(1, round(2 * self.s)),
                                 tags="callout")
            box = c.create_rectangle(x - 22 * s, y - 16 * s, x + 22 * s, y + 16 * s, fill=BG, outline="",
                                     tags=(tag, "callout"))
            text = c.create_text(x, y, text="", fill=theme.GLYPH, font=theme.font(13, "bold"), tags=(tag, "callout"))
            icon = c.create_image(x, y, state="hidden", tags=(tag, "callout"))
            r = 20 * self.s                                     # the official 40 px frame, whatever the zoom
            # disabled: Tk counts a shape with no fill and no outline as solid, so it would eat the label's clicks
            sel = c.create_rectangle(x - r, y - r, x + r - 1, y + r - 1, outline="", state="disabled",
                                     width=max(1, round(self.s)), tags="callout")
            if macro:
                c.tag_bind(tag, "<Button-1>", lambda e, b=b: self.macro_key_clicked(b))
            else:
                c.tag_bind(tag, "<Button-1>", lambda e, b=b: (self.flash(b), self.open_picker(b)))
            c.tag_bind(tag, "<Enter>", lambda e, b=b, st=store: self.hover_label(b, True, st))
            c.tag_bind(tag, "<Leave>", lambda e, b=b, st=store: self.hover_label(b, False, st))
            # side: where a combo's row grows, away from the leader ("e": the label is left of the picture)
            store[b] = dict(canvas=c, text=text, icon=icon, line=line, box=box, sel=sel, hover=False, size=37 * zoom,
                            xy=(x, y), box0=c.coords(box), side="e" if points[0][0] > x else "w")
        if c.find_withtag("photo"):
            c.tag_raise("callout", "photo")          # leaders over the render, under the parts

    def hover_label(self, b, on, store=None):
        """A label under the pointer: brighter (its white glyph) and the hand cursor."""
        it = (self.label_items if store is None else store)[b]
        it["hover"] = on
        it["canvas"].configure(cursor="hand2" if on else "")
        self.paint_labels()

    def paint_labels(self):
        """The official glyph of each button's function (white while hovered), or its name when the official app
        has no glyph for it; on both tabs a button that plays a macro shows M1, M2... in the accent colour, and the
        Macros tab frames the button it is configuring. Like the official app, pressing a button changes nothing."""
        used, numbers = self.macro_used()
        for macro, store in ((False, self.label_items), (True, self.macro_label_items)):
            for b, it in store.items():
                c = it["canvas"]
                c.itemconfigure(it["sel"], outline=FG if macro and b == self.macro_key else "")
                x, y = it["xy"]
                if b in used:                               # M1 sits a little lower than a glyph, like the official
                    self.drop_combo(b, it)
                    c.itemconfigure(it["icon"], state="hidden")
                    c.itemconfigure(it["text"], text=f"M{numbers[used[b][1]]}", fill=ACCENT,
                                      font=theme.px(25, family=theme.NARROW))
                    c.coords(it["text"], x + self.s, y + 3.5 * self.s)
                    c.itemconfigure(it["line"], fill=ACCENT)
                    continue
                c.itemconfigure(it["line"], fill=theme.LEADER)
                c.itemconfigure(it["text"], font=theme.font(13, "bold"))
                c.coords(it["text"], x, y)
                self.paint_label(b, it, macro and b == self.macro_key, most=1 if macro else 3)

    def paint_label(self, b, it, chosen=False, most=3):
        """Label ``b``: its function's official glyph (white while hovered or ``chosen``), else its short name; a
        combo shows its first ``most`` functions joined by "+" and a +N chip for the rest, growing away from the
        leader (the label's box widens with it, so all of it opens the picker). The Macros tab passes 1: its labels
        sit close to the window's edge."""
        fn, c = self.v["keys"][b].get(), it["canvas"]
        state = "enter" if chosen or it["hover"] else "normal"
        if "+" in fn:
            c.itemconfigure(it["icon"], state="hidden")
            c.itemconfigure(it["text"], text="")
            combo = it.get("combo")
            if combo and combo["key"] == (fn, most):
                # the same combo: recoloured in place. New items under the pointer would make Tk send Leave and
                # Enter, which repaint them again: a loop that froze the window
                for f, item, kind in combo["glyphs"]:
                    if kind == "img":
                        c.itemconfigure(item, image=self.glyph_ink(f, state, it["size"]))
                    else:
                        c.itemconfigure(item, fill=FG if state == "enter" else theme.GLYPH)
                return
            self.drop_combo(b, it)
            parts, (x, y), k = fn.split("+"), it["xy"], it["size"] / 37 * self.s
            edge = x + 12 * k if it["side"] == "e" else x - 12 * k      # about where a lone glyph's ink ends
            x0, x1, glyphs = self.glyph_row(c, edge, y, parts[:most], it["size"], state, it["side"], len(parts) - most,
                                            tags=(f"co:{b}", "callout", f"combo:{b}"))
            it["combo"] = dict(key=(fn, most), glyphs=glyphs)
            c.coords(it["box"], x0, it["box0"][1], x1, it["box0"][3])
            return
        self.drop_combo(b, it)
        img = self.glyph_image(fn, state, it["size"])
        if img is not None:
            c.itemconfigure(it["icon"], image=img, state="normal")
            c.itemconfigure(it["text"], text="")
        else:
            c.itemconfigure(it["icon"], state="hidden")
            c.itemconfigure(it["text"], text=self.glyph(fn), fill=FG if it["hover"] or chosen else theme.GLYPH)

    def drop_combo(self, b, it):
        """Remove the combo row drawn for label ``b``, if any, and give the label its own box back."""
        if it.get("combo"):
            it["canvas"].delete(f"combo:{b}")
            it["canvas"].coords(it["box"], *it["box0"])
            it["combo"] = None

    def glyph_ink(self, fn, state, h):
        """The official glyph of ``fn`` in ``state`` without its margin, at the scale of its ``h`` px frame."""
        return self.image(f"glyph-{fn}-{state}", h, ink=True) or self.image(f"glyph-{fn}-normal", h, ink=True)

    def glyph_row(self, c, x, y, fns, h, state, anchor, extra=0, tags=()):
        """The official glyphs of ``fns`` (their ``h`` px frame, so their scale is kept; their short names without
        the official app) in a row on ``c``, each as wide as its ink and joined by "+", then a "+N" chip when
        ``extra`` > 0. ``anchor``: "w", "e" or "center" on ``(x, y)``. Returns the row's left and right ends and
        ``[(function, item, "img" | "name")]``, to recolour the glyphs in place."""
        colour = {"normal": theme.GLYPH, "enter": FG, "selection": ACCENT}[state]
        plus, chip, name = theme.px(round(h * .35), "bold"), theme.px(round(h * .27), "bold"), theme.font(13, "bold")
        gap, ch = .17 * h * self.s, .45 * h * self.s           # around "+"; the chip's height

        def width(text, font):
            return tkfont.Font(root=c, font=font).measure(text)
        pieces = []                                            # (kind, value, width, function)
        for i, fn in enumerate(fns):
            if i:
                pieces.append(("plus", "+", width("+", plus) + 2 * gap, None))
            img, label = self.glyph_ink(fn, state, h), self.glyph(fn)
            pieces.append(("img", img, img.width(), fn) if img is not None else ("name", label, width(label, name), fn))
        if extra > 0:
            pieces.append(("chip", f"+{extra}", width(f"+{extra}", chip) + ch + gap, None))
        left = x - {"w": 0, "e": 1, "center": .5}[anchor] * sum(p[2] for p in pieces)
        at, glyphs = left, []
        for kind, value, w, fn in pieces:
            if kind == "img":
                glyphs.append((fn, c.create_image(at + w / 2, y, image=value, tags=tags), kind))
            elif kind == "chip":                               # a TILE pill after a gap, its count in SUBTLE
                x0, x1 = at + gap, at + w
                pill = smooth_image(self, ("chip", x1 - x0, ch), x1 - x0, ch,
                                    lambda d, k: d.rounded_rectangle((0, 0, (x1 - x0) * k - 1, ch * k - 1), ch * k / 2,
                                                                     fill=theme.TILE))
                if pill is not None:
                    c.create_image(x0, y - ch / 2, image=pill, anchor="nw", tags=tags)
                else:
                    rounded(c, x0, y - ch / 2, x1, y + ch / 2, ch / 2, fill=theme.TILE, outline="", tags=tags)
                c.create_text((x0 + x1) / 2, y, text=value, fill=theme.SUBTLE, font=chip, tags=tags)
            else:
                item = c.create_text(at + w / 2, y, text=value, fill=theme.GLYPH if kind == "plus" else colour,
                                     font=plus if kind == "plus" else name, tags=tags)
                if kind == "name":
                    glyphs.append((fn, item, kind))
            at += w
        return left, at, glyphs

    def disk(self, r, rim=False):
        """Translucent, antialiased disk of radius ``r`` pixels; ``rim`` adds the official app's white edge (Pillow is
        there whenever an official render is)."""
        d = 2 * r

        def paint(draw, k):
            draw.ellipse((0, 0, d * k - 1, d * k - 1), fill=(255, 255, 255, 250) if rim else STICK_DISK)
            if rim:
                draw.ellipse((1.2 * k, 1.2 * k, (d - 1.2) * k - 1, (d - 1.2) * k - 1), fill=STICK_DISK)
        return smooth_image(self, ("disk", r, rim), d, d, paint)

    def apply_skin(self, name):
        """Redraw every controller drawing with another skin (chosen from the controller's edition)."""
        self.skin = name
        self.label_items, self.macro_label_items = {}, {}
        for c, (parts, mode) in list(self.ctrl.items()):
            c.delete("all")
            self.led_items = [x for x in self.led_items if x[0] is not c]
            new = self.draw_controller(c, mode, *self.ctrl_spec[c])
            if mode == "map":
                self.map_items = new
            elif mode == "home":
                self.home_items = new
        self.paint_rings()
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
        Over an official render only the home page lights parts (with outlines: a fill would hide the render); its
        settings pages show no presses, like the official app."""
        s = self.s * self.ctrl_spec.get(c, (0, None, 1))[2]
        for name, p in parts.items():
            if p.get("photo") and mode != "home":
                continue
            # the extras (L4/R4/PL/PR) send no input of their own: light them when the function they output arrives
            fn = self.v["keys"][name].get() if name in DISPLAY and not self.preview_only else name
            level = self.trigger_level(fn)
            photo = p.get("photo") and not p["base"][0]
            if name in self.pad_down or set(fn.split("+")) <= self.pad_down:     # a combo: all its functions
                st = ("" if photo else ACCENT, ACCENT, BG)
            elif level and level > .02:
                st = ("" if photo else mix(p["base"][0], ACCENT, level), ACCENT, p["base"][2])
            elif (mode == "map" and name == self.sel_btn or mode == "macro" and name == self.macro_key) and not photo:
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


    def select_button(self, name):
        self.sel_btn = name
        self.map_choice.set(self.v["keys"][name].get())
        self.refresh_mapping()

    def refresh_mapping(self):
        """Badge every button whose function differs from its default; update the side panel."""
        dflt = self._defaults(self.slot)["mapping"] if self.doc else {}
        self._remapped = {b for b in self.buttons if dflt and self.v["keys"][b].get() != dflt[b]}
        now = time.time()
        for c, (parts, mode) in self.ctrl.items():
            self.style(c, parts, mode, now)
        self.paint_labels()

    def animate(self):
        """Live LED preview, button presses and stick motion on the drawing of the visible page."""
        now = time.time()
        if self.page != "rumble":                           # the vibration test ends with its page
            self.rumble(False, False)
        c = self.page_canvas.get(self.page)                 # Profiles, Firmware and the picker have none
        if c is None:
            self.after(theme.FRAME_MS, self.animate)
            return
        parts, mode = self.ctrl[c]
        self.style(c, parts, mode, now)
        if self.page == "sticks":
            self.stick_live(c)
        elif self.page == "triggers" and c in self.overlay_items:      # the drawing has no top view
            self.trigger_live(c)
        elif self.page == "rumble":
            self.vibration_live(c, now)
        if self.colors and self.page != "leds":            # the RGB tab's rings show what is picked
            frame = led_frame(self.v["theme"].get(), self.colors, self.v["hot_speed"].get(), now)
            halo = mix(SKINS[self.skin]["body"][1], "#000000", .35)
            for item, color in zip(next(l for cv, l in self.led_items if cv is c), frame):
                set_color(c, item, color)
            for g, color in zip(self.led_glow[c], frame):
                set_color(c, g, mix(color, halo, .7))
        self.after(theme.FRAME_MS, self.animate)
