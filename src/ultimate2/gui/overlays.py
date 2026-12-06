"""Mixin: the live overlays of the settings pages, measured on the official app reacting to a real controller:

* Sticks: a disk of fixed size around each stick with a faint cross, and a glowing cursor at centre + (x, y) × radius;
  off centre, the disk gets a white rim, the centre a dark ring with a blue dot, a line joins it to the cursor and the
  deflection (0-100) is written beside the cursor.
* Triggers: a quarter-circle arc rising from each trigger of the top view; the cursor slides from its base (released)
  to its tip (fully pressed) with the pressure (0-100) beside it, towards the middle.
* Vibration: rings pulsing at the end of the grip on the side of the trigger held down.
"""
import math

from . import theme
from .drawing import smooth_image
from .geometry import drawing
from .theme import ACCENT, FG

STICK_DISK_R = 55                    # disk radius around each stick, logical units of the drawing
STICK_AXES = {"L3": (0, 1), "R3": (3, 4)}          # js axis numbers of each stick
STICK_DY = {"L3": -2.5, "R3": -4}    # px: the official disks sit a little above the drawing's sticks
CROSS, CROSS_FILL = 22, "#566f7c"    # the disk's cross: half length (px) and colour
STICK_LABEL = "#777777"
# trigger arcs on the top view, as fractions of the render's box: centre and radius (the official app's)
ARCS = {"LT": (.176, .167, .2, 1), "RT": (.838, .167, .2, -1)}
ARC_WIDTH = 5                        # px
VIBRATION_SPOTS = {"LT": (40.2, 301.7), "RT": (395.8, 301.7)}   # end of each grip (the motors), logical units
RING = 84                            # vibration ring size, logical units
RING_FPS = 12


class Overlays:
    """Needs from the App: ``s``, ``model``, ``ctrl_spec``, ``pad_axes``, ``overlay_items`` and the
    ``photo``/``image``/``disk``/``trigger_level`` methods."""

    def cursor(self, c, x, y, tags, size=34):
        """The official glowing cursor (or a drawn one) centred on ``(x, y)``; returns the item."""
        s = self.s * self.ctrl_spec[c][2]
        img = self.image("cursor", size * self.ctrl_spec[c][2])
        if img is not None:
            return c.create_image(x, y, image=img, tags=tags)
        r = 5 * s
        return c.create_oval(x - r, y - r, x + r, y + r, fill=FG, outline=ACCENT, width=max(2, round(2.5 * s)),
                             tags=tags)

    @staticmethod
    def place(c, item, x, y):
        """Move a cursor (image or oval) so that it is centred on ``(x, y)``."""
        if c.type(item) == "image":
            c.coords(item, x, y)
        else:
            x1, y1, x2, y2 = c.coords(item)
            c.move(item, x - (x1 + x2) / 2, y - (y1 + y2) / 2)

    def marker(self):
        """The stick centre while deflected: a dark ring around a blue dot (None without Pillow)."""
        d = 18 * self.s

        def paint(draw, k):
            draw.ellipse((0, 0, d * k - 1, d * k - 1), fill=(54, 59, 62, 255))
            m = 3.3 * self.s * k
            draw.ellipse((m, m, d * k - 1 - m, d * k - 1 - m), fill=(137, 209, 245, 255))
        return smooth_image(self, ("marker", d), d, d, paint)

    # ------------------------------------------------------------ sticks
    def stick_overlay(self, c):
        """Static part of the Sticks page overlay, then the cursors at rest."""
        ox, picture, zoom = self.ctrl_spec[c]
        s = self.s * zoom
        photo = self.photo(picture, zoom)
        PARTS, _rings = drawing(self.model.key)
        items = self.overlay_items[c] = {}
        for part in STICK_AXES:
            x, y, _r = PARTS[part][1]
            cx, cy, r = (x + ox) * s, y * s + STICK_DY[part] * self.s, STICK_DISK_R * s
            disk = None
            if photo:
                disk = c.create_image(cx, cy, image=self.disk(r), tags="overlay")
            else:
                c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=theme.ACCENT_DEEP, width=max(2, round(2 * s)),
                              tags="overlay")
            k = CROSS * self.s
            c.create_line(cx - k, cy, cx + k, cy, fill=CROSS_FILL, tags="overlay")
            c.create_line(cx, cy - k, cx, cy + k, fill=CROSS_FILL, tags="overlay")
            line = c.create_line(cx, cy, cx, cy, fill=ACCENT, width=max(1, round(2 * self.s)), state="hidden",
                                 tags="overlay")
            mark = self.marker()
            centre = (c.create_image(cx, cy, image=mark, state="hidden", tags="overlay") if mark is not None else
                      c.create_oval(cx - 6 * self.s, cy - 6 * self.s, cx + 6 * self.s, cy + 6 * self.s, fill=ACCENT,
                                    outline="#363b3e", width=max(2, round(3 * self.s)), state="hidden", tags="overlay"))
            label = c.create_text(cx, cy, text="", fill=STICK_LABEL, font=theme.px(15), tags="overlay")
            items[part] = dict(centre=(cx, cy), r=r, disk=disk, line=line, mark=centre, label=label,
                               cursor=self.cursor(c, cx, cy, "overlay", size=38))
        if photo:
            c.tag_raise("overlay", "photo")
        self.stick_live(c)

    def stick_live(self, c):
        """Cursor, line and deflection of each stick from the joystick axes."""
        for part, (ax, ay) in STICK_AXES.items():
            it = self.overlay_items[c][part]
            (cx, cy), r = it["centre"], it["r"]
            x, y = (max(-1.0, min(1.0, self.pad_axes.get(a, 0) / 32767)) for a in (ax, ay))
            m = math.hypot(x, y)
            if m > 1:                                       # corners of the square axis range: on the rim
                x, y, m = x / m, y / m, 1.0
            px, py = cx + x * r, cy + y * r
            self.place(c, it["cursor"], px, py)
            moved = m >= .02                                # at rest: only the cursor, in the middle
            for item in (it["line"], it["mark"]):
                c.itemconfigure(item, state="normal" if moved else "hidden")
            if it["disk"] is not None:
                c.itemconfigure(it["disk"], image=self.disk(r, rim=moved))
            if not moved:
                c.itemconfigure(it["label"], text="")
                continue
            c.coords(it["line"], cx, cy, px, py)
            # beside the cursor: right of it when the stick points right, above it unless it points down
            c.coords(it["label"], px + (30 if x >= 0 else -36) * self.s, py + (20 + 7 * y if y > 0 else -30) * self.s)
            c.itemconfigure(it["label"], text=str(round(m * 100)))

    # ------------------------------------------------------------ triggers
    def arcs_image(self, r, side, start=0.0, end=1.0):
        """One trigger arc (a quarter circle of radius ``r`` px, rising to the outside from rest to full press),
        antialiased; the picture's centre is the circle's. Outside the trigger's range (``start``-``end`` of its
        travel, 0-1) it is dark, like the official arcs."""
        w = ARC_WIDTH * self.s
        size = 2 * (r + w)
        # Pillow's angles run clockwise from 3 o'clock: LT rests at 360 and rises to 270, RT from 180 to 270
        angle = (lambda p: 360 - 90 * p) if side == 1 else (lambda p: 180 + 90 * p)

        def paint(d, k):                            # Pillow strokes inside the box: centre the stroke on r
            box = (w / 2 * k, w / 2 * k, (size - w / 2) * k, (size - w / 2) * k)
            d.arc(box, 270 if side == 1 else 180, 360 if side == 1 else 270, fill=theme.ARC_OFF, width=round(w * k))
            if end > start:
                a, b = sorted((angle(start), angle(end)))
                d.arc(box, a, b, fill=(128, 213, 255, 255), width=round(w * k))
        return smooth_image(self, ("arc", r, side, start, end), size, size, paint)

    def trigger_range(self, name):
        """``(start, end)`` of trigger ``name``'s range, 0-1 of its travel (the Triggers page's thumbs)."""
        t, side = self.v["triggers"], "left" if name == "LT" else "right"
        return t[f"{side}_start"].get() / 255, t[f"{side}_end"].get() / 255

    def trigger_overlay(self, c, photo):
        """The arcs over the top view, then the cursors at rest."""
        s = self.s * self.ctrl_spec[c][2]
        x0, y0 = self.ctrl_spec[c][0] * s + photo["dx"], photo["dy"]
        w, h = photo["img"].width(), photo["img"].height()
        items = self.overlay_items[c] = {}
        for name, (fx, fy, fr, side) in ARCS.items():
            cx, cy, r = x0 + fx * w, y0 + fy * h, fr * w
            arc = c.create_image(cx, cy, image=self.arcs_image(r, side), tags="overlay")   # a render: Pillow is there
            label = c.create_text(cx, cy, text="", anchor="w", fill=ACCENT, font=theme.px(20, "bold"), tags="overlay")
            items[name] = dict(centre=(cx, cy), r=r, side=side, label=label, arc=arc, range=(0.0, 1.0),
                               cursor=self.cursor(c, cx + side * r, cy, "overlay", size=27))
        self.trigger_live(c)

    def trigger_live(self, c):
        """Each cursor slides along its arc with the trigger's travel; beside it (towards the middle; the text
        starts 45 px right of LT's cursor and 66.5 px left of RT's) the value the controller sends, the travel
        mapped through the trigger's range like the official app. The arc shows that range."""
        for name, it in self.overlay_items[c].items():
            p = self.trigger_level(name)
            (cx, cy), r, side = it["centre"], it["r"], it["side"]
            start, end = self.trigger_range(name)
            if (start, end) != it["range"]:
                it["range"] = start, end
                c.itemconfigure(it["arc"], image=self.arcs_image(r, side, start, end))
            a = math.radians(90 * p if side == 1 else 180 - 90 * p)
            px, py = cx + r * math.cos(a), cy - r * math.sin(a)
            self.place(c, it["cursor"], px, py)
            out = min(1.0, max(0.0, (p - start) / (end - start))) if end > start else float(p >= end)
            pct = int(out * 100)                            # whole percent, rounded down like the official app
            c.coords(it["label"], px + (45 if side == 1 else -66.5) * self.s, py - 4 * self.s)
            c.itemconfigure(it["label"], text=str(pct) if pct else "")

    # ------------------------------------------------------------ vibration
    def vibration_overlay(self, c):
        """Hidden rings at the end of each grip."""
        ox, _picture, zoom = self.ctrl_spec[c]
        s = self.s * zoom
        items = self.overlay_items[c] = {}
        for name, (x, y) in VIBRATION_SPOTS.items():
            cx, cy = (x + ox) * s, y * s
            if self.image("vib-1", RING * zoom) is not None:
                item = c.create_image(cx, cy, state="hidden", tags="overlay")
            else:
                r = RING / 2 * s
                item = c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=ACCENT, width=max(2, round(3 * s)),
                                     state="hidden", tags="overlay")
            items[name] = item

    def vibration_live(self, c, now):
        """Rings pulse while the trigger on their side is held (the official app's vibration test)."""
        zoom = self.ctrl_spec[c][2]
        frame = 1 + int(now * RING_FPS) % 5
        # each motor at the page's strength (the same level / 5 the profile stores), while its trigger is held
        self.rumble(self.v["rumble_l"].get() / 5 if self.trigger_level("LT") > .05 else 0,
                    self.v["rumble_r"].get() / 5 if self.trigger_level("RT") > .05 else 0)
        for name, item in self.overlay_items[c].items():
            held = self.trigger_level(name) > .05
            c.itemconfigure(item, state="normal" if held else "hidden")
            if held and c.type(item) == "image":
                c.itemconfigure(item, image=self.image(f"vib-{frame}", RING * zoom))
