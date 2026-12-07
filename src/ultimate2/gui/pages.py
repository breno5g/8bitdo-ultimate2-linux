"""Mixin: every page, laid out at the coordinates of the official 8BitDo Ultimate Software V2 (measured on its 1080x738
content area at 96 dpi, multiplied by the UI scale; see DESIGN.md and docs/PARIDADE.md): home (controller, Profiles,
Firmware), Profiles (the three slots), the settings (tab bar, current profile, a settings column and the controller),
the function picker of the Mapping page, Firmware and the Settings dialog."""
import copy
import tkinter as tk
import webbrowser

from .. import config, macros
from . import i18n, theme
from .catalog import COMBO_BUTTONS, GYRO_KEYS, OFFICIAL_ORDER, PICKER_ORDER, SECTIONS
from .drawing import rounded, smooth_image
from .geometry import BACK_ROOM, HEIGHT, MAP_ROOM, WIDTH
from .i18n import LANGS, _
from .theme import ACCENT, ACCENT_DEEP, BG, FG, LINE, MUTED, SKINS, SUBTLE, TILE_HI
from .widgets import Dropdown, Pill, Popup, RangeSlider, ScrollColumn, Slider, Toggle, field

HELP_URL = "https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux#troubleshooting"
PAGE_TOP = 170                   # settings pages start under the tab bar and the current profile
TAB_X, TAB_STEP = 217, 107.5     # centre of the first tab, distance between tabs
COLUMN = (25, 185, 393, 518)     # settings column: x, top, width, height (labels at x 46, scroll bar at x 413)
# settings page -> (official render, zoom, x, y of the controller's top edge); see picture_at
PAGE_PICTURE = {"sticks": ("sticks", 1.3, 462, 243), "triggers": ("triggers", 1.134, 519, 318),
                "rumble": ("rumble", 1.136, 516, 268), "leds": ("leds", 1.091, 429, 285)}
MAP_ZOOM = 1.09                  # Mapping page, front and back views
FITTED = ("triggers", "back")    # renders fitted in the drawing's box (the others follow the traced outline)
TAB_ICON_H = {"gyro": 86}        # tab icons shown at half their native size (176 x 110 px, Motion's 176 x 172)


class Pages:
    """Builds the widgets bound to ``self.v`` (see :class:`ultimate2.gui.app.App`)."""

    # ------------------------------------------------------------ helpers
    def put(self, w, x, y, anchor="nw", **kw):
        """Place ``w`` at the official app's ``(x, y)``."""
        w.place(x=round(x * self.s), y=round(y * self.s), anchor=anchor, **kw)
        return w

    def text(self, parent, text, x, y, size, fg=MUTED, anchor="w", weight="normal", **kw):
        return self.put(tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=theme.px(size, weight), **kw),
                        x, y, anchor)

    def button(self, parent, text, cmd, primary=False):
        return Pill(parent, text, self.s, cmd=cmd, fill=ACCENT_DEEP if primary else theme.PANEL, fg=FG,
                    hover="#33799b" if primary else TILE_HI, font=theme.px(13), radius=8, padx=16, pady=7)

    def panel(self, parent, x, y, w, h):
        """Rounded panel of the official RGB and Motion pages; returns the frame to fill (the panel grows with it)."""
        s = self.s
        c = self.put(tk.Canvas(parent, bg=parent["bg"], highlightthickness=0, width=int(w * s), height=int(h * s)), x, y)
        inner = tk.Frame(c, bg=theme.PANEL)
        c.create_window(int(22 * s), int(23 * s), window=inner, anchor="nw", width=int((w - 46) * s))

        def fit(e=None):
            c.configure(height=max(int(h * s), inner.winfo_reqheight() + int(40 * s)))
            c.delete("bg")
            rounded(c, 0, 0, int(c["width"]), int(c["height"]), 6 * s, fill=theme.PANEL, outline="", tags="bg")
            c.tag_lower("bg")
        inner.bind("<Configure>", fit)
        fit()
        return inner

    def column(self, parent, height):
        """Settings column (scrolls when the window is short); returns its inner frame, ``height`` tall."""
        x, top, w, h = COLUMN
        col = self.put(ScrollColumn(parent, int(w * self.s), self.s), x, top - PAGE_TOP, width=round(w * self.s),
                       height=round(h * self.s))
        col.inner.configure(height=int(height * self.s), width=int((w - 10) * self.s))
        return col.inner

    def label_at(self, col, text, y, size=19):
        """Column label (its text starts at x 46) centred on ``y`` (column coordinates)."""
        return self.text(col, text, 18, y, size)

    def range_at(self, col, y, start, end, hi, **kw):
        """Two-thumb range whose track is at ``y`` (column coordinates), shown 0-100 like the official ranges."""
        lo = kw.get("start_min", 0)
        kw.setdefault("fmt", lambda v: str(round((v - lo) * 100 / (hi - lo))))
        return self.put(RangeSlider(col, start, end, 0, hi, self.s, **kw), 0, y - int(Slider.TRACK_Y),
                        width=int(340 * self.s))

    def slider_at(self, col, y, var, lo, hi, ticks=False):
        return self.put(Slider(col, var, lo, hi, self.s, ticks=ticks), 0, y - int(Slider.TRACK_Y),
                        width=int(340 * self.s))

    def toggle_at(self, col, x, y, var):
        """Switch centred on ``(x, y)`` (column coordinates)."""
        return self.put(Toggle(col, var, self.s), x, y, "center")

    def toggle_pair(self, col, label, y, left, right):
        """Label, then the L and R switches on the line under it (the official Invert X/Y-Axis rows)."""
        self.label_at(col, label, y)
        for text, var, x, toggle in (("L", left, 43, 115), ("R", right, 272, 341)):
            self.text(col, text, x, y + 44.5, 19)
            self.toggle_at(col, toggle, y + 48, var)

    def picture(self, parent, key, mode="view", zoom=1.0, ox=0):
        """Canvas with the controller (official render ``key`` or the drawing) for a page; returns it."""
        s = self.s * zoom
        # 20 units of room under the drawing: the vibration rings go past the grips
        room = BACK_ROOM if mode == "macroback" else 0
        c = tk.Canvas(parent, width=int((WIDTH + 2 * ox) * s), height=int((HEIGHT + 20 + room) * s), bg=BG,
                      highlightthickness=0)
        self.draw_controller(c, mode, ox=ox, picture=key, zoom=zoom)
        return c

    def picture_at(self, parent, key, mode, zoom, x, top, local_top=0, ox=0):
        """Controller canvas placed so that the picture's left edge is at ``x`` and its top at ``top`` (official
        content coordinates; ``local_top`` is the parent's own top in them)."""
        c = self.picture(parent, key, mode, zoom, ox)
        photo = self.photo(key, zoom)
        s = self.s * zoom
        fitted = photo is not None and key in FITTED
        room = BACK_ROOM * self.s if mode == "macroback" else 0
        c.place(x=round(x * self.s - ox * s - (photo["dx"] if fitted else 0)),
                y=round((top - local_top) * self.s - (photo["dy"] if fitted else 18 * s) - room))
        return c

    def back_link(self, parent, text, cmd):
        """The official app's back link: an 80 px square at the top left, a chevron over its label (the grey
        square with a white chevron on hover)."""
        s = self.s
        c = tk.Canvas(parent, width=int(80 * s), height=int(80 * s), bg=BG, highlightthickness=0, cursor="hand2")
        normal, hover = self.image("arrow", 80), self.image("arrow-hover", 80)
        if normal is not None:
            arrow = c.create_image(0, 0, image=normal, anchor="nw")
            look = lambda on: c.itemconfigure(arrow, image=hover if on and hover is not None else normal)
        else:
            bg = c.create_rectangle(0, 0, 80 * s, 80 * s, fill=BG, outline="")
            c.create_line(45 * s, 18 * s, 33 * s, 29 * s, 45 * s, 40 * s, fill=SUBTLE, width=max(2, round(2.5 * s)))
            look = lambda on: c.itemconfigure(bg, fill=TILE_HI if on else BG)
        c.create_text(40 * s, 57 * s, text=text, fill=SUBTLE, font=theme.px(16))
        c.bind("<Button-1>", lambda e: cmd())
        c.bind("<Enter>", lambda e: look(True))
        c.bind("<Leave>", lambda e: look(False))
        return self.put(c, 0, 0)

    def square_tile(self, parent, text, icon, cmd):
        """Home page button: a grey square with the official icon over its label."""
        s = self.s
        w, h = 134, 110
        c = tk.Canvas(parent, width=int(w * s), height=int(h * s), bg=BG, highlightthickness=0, cursor="hand2")
        rounded(c, 0, 0, w * s, h * s, 4 * s, fill=TILE_HI, outline="", tags="bg", disabledfill=theme.DISABLED_FILL)
        img = self.image(f"tile-{icon}", 30)
        if img is not None:
            c.create_image(w / 2 * s, 43 * s, image=img)
        else:
            self.icon(c, icon, w / 2, 43, MUTED)
        c.create_text(w / 2 * s, 86 * s, text=text, fill=MUTED, disabledfill=LINE, font=theme.px(14))
        c.bind("<Button-1>", lambda e: c["state"] != "disabled" and cmd())
        c.bind("<Enter>", lambda e: c["state"] != "disabled" and c.itemconfigure("bg", fill=LINE))
        c.bind("<Leave>", lambda e: c.itemconfigure("bg", fill=TILE_HI))
        return c

    def gear(self, parent):
        """Settings button (the official title bar's gear)."""
        s = self.s
        c = tk.Canvas(parent, width=int(34 * s), height=int(34 * s), bg=BG, highlightthickness=0, cursor="hand2")
        img = self.image("gear", 17)
        if img is not None:
            c.create_image(17 * s, 17 * s, image=img)
        else:
            self.icon(c, "settings", 17, 17, SUBTLE)
        c.bind("<Button-1>", lambda e: self.open_settings())
        return self.put(c, 1060, 4, "ne")

    # ------------------------------------------------------------ home
    def _p_home(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        self.gear(page)
        self.home_title = self.text(page, "Ultimate 2 Wireless Controller", 540, 113, 22, SUBTLE, "center")
        self.home_canvas = self.picture_at(page, "home", "home", .87, 349, 190)
        self.home_items = self.ctrl[self.home_canvas][0]
        self.page_canvas["home"] = self.home_canvas
        self.pill = self.put(tk.Canvas(page, height=int(30 * s), width=1, bg=BG, highlightthickness=0), 545, 523,
                             "center")                                               # connection badge
        self.home_buttons = [self.square_tile(page, _("Perfis"), "profiles", lambda: self.show("profiles")),
                             self.square_tile(page, _("Firmware"), "firmware", lambda: self.show("firmware"))]
        for b, x in zip(self.home_buttons, (396, 550)):
            self.put(b, x, 561)
        help_ = tk.Canvas(page, width=int(40 * s), height=int(40 * s), bg=BG, highlightthickness=0, cursor="hand2")
        img = self.image("help", 40)
        if img is not None:
            help_.create_image(20 * s, 20 * s, image=img)
        else:
            help_.create_oval(2 * s, 2 * s, 38 * s, 38 * s, fill=TILE_HI, outline="")
            help_.create_text(20 * s, 20 * s, text="?", fill=FG, font=theme.px(20, "bold"))
        help_.bind("<Button-1>", lambda e: webbrowser.open(HELP_URL))
        self.put(help_, 32, 704, "center")
        return page

    # ------------------------------------------------------------ profiles
    def _p_profiles(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        self.back_link(page, _("Início"), lambda: self.show("home"))
        self.gear(page)
        self.text(page, _("Perfis"), 540, 42, 30, theme.DIM, "center")
        backup = Pill(page, _("Fazer backup"), s, cmd=self.backup, fill="#2e2e2e", hover=TILE_HI, font=theme.px(22),
                      padx=10, pady=8)
        backup.configure(width=int(320 * s), height=int(52 * s))
        self.put(backup, 540, 106, "center")
        self.text(page, _("Perfil atual"), 540, 167, 20, theme.ROW_FG, "center")
        self.slot_rows, self.slot_menus = [], []
        for i in range(3):
            top = 192 + 52 * i
            r = self.put(tk.Canvas(page, width=int(384 * s), height=int(52 * s), bg=BG, highlightthickness=0,
                                   cursor="hand2"), 316, top)
            r.bind("<Button-1>", lambda e, i=i: self.open_slot(i))
            r.bind("<Enter>", lambda e, r=r: r.itemconfigure("bg", fill=theme.ROW_HOVER))
            r.bind("<Leave>", lambda e, r=r: r.itemconfigure("bg", fill=BG))
            m = self.put(tk.Canvas(page, width=int(52 * s), height=int(52 * s), bg=BG, highlightthickness=0,
                                   cursor="hand2"), 712, top)
            self.paint_slot_dots(m, False)
            m.bind("<Button-1>", lambda e, i=i: self.slot_menu(i))
            self.slot_rows.append(r)
            self.slot_menus.append(m)
        self.rename_entry = None
        restore = self.text(page, _("Restaurar backup"), 540, 383, 20, theme.ROW_FG, "center", cursor="hand2")
        restore.bind("<Button-1>", lambda e: self.restore())
        self.backup_buttons = [backup, restore]
        return page

    def slot_label(self, i):
        """``(name, custom)`` of slot ``i``: the one being edited comes from the widgets."""
        if self.doc is None:
            return _("Perfil {}").format(i + 1), False
        if i == self.slot:
            return self.v["name"].get(), self.v["enabled"].get()
        slot = self.doc["slots"][i]
        return slot["name"], slot["flag"] == "enabled"

    def paint_slots(self):
        """Profiles page rows: slot icon (blue when the controller uses it), name or Null, separator."""
        s = self.s
        for i, r in enumerate(self.slot_rows):
            name, custom = self.slot_label(i)
            r.delete("all")
            r.create_rectangle(0, 0, 384 * s, 51 * s, fill=BG, outline="", tags="bg")
            self.slot_icon_draw(r, i, i == self.active_slot, 23, 26, 36, .6)   # the rows are drawn at 60 %
            r.create_text(47 * s, 25 * s, text=(name or _("Perfil {}").format(i + 1)) if custom else "Null",
                          anchor="w", fill=theme.ROW_FG, font=theme.px(18))
            r.create_line(0, 51 * s, 384 * s, 51 * s, fill=theme.ROW_LINE)

    def slot_icon_draw(self, c, i, on, x, y, size, opacity=1.0):
        """Icon of slot ``i`` centred on ``(x, y)``: the official one (blue when the controller uses the slot; its
        picture has a 3 px margin), else a rounded square with three dots, the slot's one lit."""
        s = self.s
        img = self.image(f"slot-{i + 1}-{'selection' if on else 'normal'}", size, opacity)
        if img is not None:
            c.create_image(x * s, y * s, image=img)
            return
        h = size / 2 - 3
        rounded(c, (x - h) * s, (y - h) * s, (x + h) * s, (y + h) * s, 4 * s, fill=ACCENT_DEEP if on else theme.ROW_FG,
                outline="")
        for k in range(3):
            cy = y + (k - 1) * h / 2
            c.create_oval((x - 2.5) * s, (cy - 2.5) * s, (x + 2.5) * s, (cy + 2.5) * s, outline="",
                          fill=(ACCENT if on else FG) if k == i else ("#1d3a48" if on else "#5f5f5f"))

    def paint_slot_dots(self, m, lit):
        """The ••• of a Profiles row; ``lit`` while its menu is open (the official lighter box, white dots)."""
        s, ink = self.s, FG if lit else theme.DOTS
        m.delete("all")
        if lit:
            m.create_rectangle(0, 0, 52 * s, 52 * s, fill=theme.SLOT_LIT, outline="")
        dot = smooth_image(self, ("dot", 6 * s, ink), 6 * s, 6 * s,
                           lambda d, k: d.ellipse((0, 0, 6 * s * k - 1, 6 * s * k - 1), fill=ink))
        for k in range(3):
            x = (16 + 11 * k) * s
            if dot is not None:
                m.create_image(x, 26 * s, image=dot)
            else:
                m.create_oval(x - 3 * s, 23 * s, x + 3 * s, 29 * s, fill=ink, outline="")
        if not lit:
            m.create_line(0, 51 * s, 52 * s, 51 * s, fill=theme.ROW_LINE)

    def slot_menu(self, i):
        """The official ••• menu of slot ``i``, beside it: a custom profile moves or copies to another slot (its
        macros too), is renamed, turned off or deleted; an empty slot (the official shows no menu there) is renamed
        or turned on."""
        m, s = self.slot_menus[i], self.s
        row = lambda label, key, cmd: (label, self.image(key, 18), cmd, self.image(key + "-enter", 18))
        rename = row(_("Renomear"), "menu-rename", lambda: self.rename_slot(i))
        if self.slot_label(i)[1]:
            others = [n for n in range(3) if n != i]
            rows = [(_("Mover para o Perfil {}").format(n + 1), self.image(f"menu-plat-{n + 1}", 18, trim=True),
                     lambda n=n: self.copy_slot(i, n, move=True)) for n in others]
            rows += [row(_("Copiar para o Perfil {}").format(n + 1), "menu-copy", lambda n=n: self.copy_slot(i, n))
                     for n in others]
            rows += [rename, row(_("Desativar"), "menu-remove", lambda: self.toggle_slot(i)),
                     row(_("Excluir"), "menu-delete", lambda: self.delete_slot(i))]
        else:
            rows = [rename, (_("Ativar"), self.image("tile-profiles", 18), lambda: self.toggle_slot(i))]
        self.paint_slot_dots(m, True)
        self.popup = Popup(self, s, rows, m.winfo_rootx() + m.winfo_width() + round(12 * s),
                           m.winfo_rooty() + round(2 * s), 220, BG, row=42, pad=4, fg=theme.SLOT_MENU_FG,
                           on_close=lambda: self.paint_slot_dots(m, False))

    def copy_slot(self, src, dst, move=False):
        """Profile ``src`` copied over profile ``dst``, its macros too; ``move`` empties ``src`` afterwards. A custom
        profile in ``dst`` is replaced only after a yes."""
        def go():
            doc = self.slot_doc()
            copies = [(src, dst, i, min(r["max_steps"], macros.MAX_STEPS) * macros.STEP.size)
                      for s, i, r in macros.present(doc) if s == src] if self.model.macro_steps else []
            doc["slots"][dst] = copy.deepcopy(doc["slots"][src])
            if move:
                self.empty_slot(doc, src)
            self.write_record(doc, copies)
        if self.slot_label(dst)[1]:
            self.macro_dialog(_("Substituir o Perfil {} pelo Perfil {}?").format(dst + 1, src + 1),
                              [(_("Sim"), go), (_("Cancelar"), None)])
        else:
            go()

    def delete_slot(self, i):
        """Empty slot ``i`` (Null, like the official Delete), after a yes."""
        def go():
            doc = self.slot_doc()
            self.empty_slot(doc, i)
            self.write_record(doc)
        self.macro_dialog(_("Excluir este perfil?"), [(_("Sim"), go), (_("Cancelar"), None)])

    def open_slot(self, i):
        self.select_slot(i)
        self.show("buttons")

    def toggle_slot(self, i):
        self.select_slot(i)
        self.v["enabled"].set(not self.v["enabled"].get())
        self.paint_slots()

    def rename_slot(self, i):
        """Edit the slot's name in place (Enter or leaving the field ends it)."""
        self.select_slot(i)
        r, s = self.slot_rows[i], self.s
        entry = self.rename_entry = field(r, self.v["name"], 22, theme.px(15), s)
        win = r.create_window(44 * s, 26 * s, window=entry.master, anchor="w")

        def done(e=None):
            r.delete(win)
            entry.master.destroy()
            self.rename_entry = None
            self.paint_slots()
        entry.bind("<Return>", done)
        entry.bind("<FocusOut>", done)
        entry.focus_set()
        entry.select_range(0, "end")

    # ------------------------------------------------------------ firmware
    def _p_firmware(self, parent):
        """The controller's card (selected) and, for pads with a 2.4G receiver, the receiver's; the name and the
        firmware version. Updating is left to the official app."""
        s = self.s
        page = tk.Frame(parent, bg=BG)
        self.back_link(page, _("Início"), lambda: self.show("home"))
        self.fw_cards = []
        for top, icon, on in ((112, "fw-pad", True), (248, "fw-receiver", False)):
            card = self.put(tk.Canvas(page, width=int(162 * s), height=int(118 * s), bg=BG, highlightthickness=0),
                            121, top)
            line = ACCENT if on else theme.CARD_LINE
            frame = smooth_image(self, ("card", line, s), 162 * s, 118 * s, lambda d, f, line=line: d.rounded_rectangle(
                (0, 0, 162 * s * f - 1, 118 * s * f - 1), 6 * s * f, outline=line, width=round(2 * s * f)))
            if frame is not None:
                card.create_image(0, 0, image=frame, anchor="nw")
            else:
                rounded(card, s, s, 161 * s, 117 * s, 4 * s, fill="", outline=line, width=max(2, round(2 * s)))
            img = self.image(icon, 76, 1 if on else .3)
            if img is not None:
                card.create_image(81 * s, 59 * s, image=img)
            elif on:
                self.icon(card, "gamepad", 81, 59, ACCENT)
            self.fw_cards.append(card)
        self.fw_name = self.text(page, "Ultimate 2 Wireless Controller", 310, 152, 24, FG)
        self.fw_label = self.text(page, "", 310, 183, 18, FG)
        self.text(page, _("A atualização de firmware não é feita por este app: use o app oficial (no Windows ou pelo "
                          "Wine) para atualizar."), 540, 595, 14, ACCENT, "center")
        return page

    # ------------------------------------------------------------ settings dialog
    def _settings_dialog(self):
        """The gear's dialog over the dimmed window: General (language, drawing colour) and About."""
        s = self.s
        self.dialog = tk.Canvas(self, bg="#0b0b0b", highlightthickness=0)
        box = tk.Frame(self.dialog, bg=theme.DIALOG_BG, width=int(640 * s), height=int(452 * s))
        self.dialog.create_window(int(220 * s), int(122 * s), window=box, anchor="nw", tags="settings")
        tk.Frame(box, bg=theme.DIALOG_LINE, width=1, height=int(452 * s)).place(x=int(182 * s), y=0)
        self.text(box, _("Configurações"), 28, 52, 20, FG)
        close = self.text(box, "✕", 623, 17, 24, FG, "center", cursor="hand2")
        close.bind("<Button-1>", lambda e: self.close_settings())
        general, about = tk.Frame(box, bg=theme.DIALOG_BG), tk.Frame(box, bg=theme.DIALOG_BG)
        self.dialog_tabs = {}
        for i, (key, text, frame) in enumerate((("general", _("Geral"), general), ("about", _("Sobre"), about))):
            t = tk.Label(box, text=text, bg=theme.DIALOG_BG, fg=FG, font=theme.px(14), anchor="w", padx=int(26 * s),
                         cursor="hand2")
            self.put(t, 2, 88 + 48 * i, width=int(178 * s), height=int(46 * s))
            t.bind("<Button-1>", lambda e, k=key: self.settings_tab(k))
            self.dialog_tabs[key] = (t, frame)
        look = dict(fg="#9c9c9c", line="#a6a6a6", pad=14)
        self.text(general, _("Idioma"), 0, 15, 20, theme.DIALOG_FG)
        self.lang_pick = tk.StringVar(value=i18n.LANG)
        self.put(Dropdown(general, self.lang_pick, list(LANGS.items()), s, 172, 30, theme.px(12), **look), 0, 34)
        self.lang_pick.trace_add("write", lambda *_a: self.set_lang(self.lang_pick.get()))
        self.skin_row = tk.Frame(general, bg=theme.DIALOG_BG, width=int(400 * s), height=int(80 * s))
        if not self.pictures:                       # the drawing's colours: only without the official renders
            self.put(self.skin_row, 0, 85)
        self.text(self.skin_row, _("Cor do desenho"), 0, 15, 20, theme.DIALOG_FG)
        self.skin_var = tk.StringVar(value=self.skin_pref)
        self.put(Dropdown(self.skin_row, self.skin_var, [(k, _(v["name"])) for k, v in SKINS.items()] +
                          [("auto", _("Automática (pela edição)"))], s, 240, 30, theme.px(13), **look), 0, 34)
        self.skin_var.trace_add("write", lambda *_a: self.set_skin_pref(self.skin_var.get()))
        self.text(about, "u2gui", 0, 15, 20, theme.DIALOG_FG)
        self.text(about, _("Configurador open source do 8BitDo Ultimate 2 para Linux. Sem vínculo com a 8BitDo."),
                  0, 40, 13, MUTED, "nw", wraplength=int(380 * s), justify="left")
        self.info_label = self.text(about, "", 0, 100, 13, MUTED, "nw", justify="left")    # the device read
        self.settings_tab("general")

    def settings_tab(self, key):
        s = self.s
        for k, (t, frame) in self.dialog_tabs.items():
            on = k == key
            t.configure(bg=ACCENT_DEEP if on else theme.DIALOG_BG)
            if on:
                frame.place(x=int(228 * s), y=int(95 * s), width=int(400 * s), height=int(340 * s))
            else:
                frame.place_forget()

    def open_settings(self):
        """Show the dialog over a dimmed picture of the window (Tk widgets cannot be translucent)."""
        self.dialog.delete("shade")
        self.update()                               # the page under it drawn before the picture is taken
        try:
            from PIL import ImageEnhance, ImageGrab, ImageTk
            x, y = self.winfo_rootx(), self.winfo_rooty()
            shot = ImageGrab.grab(bbox=(x, y, x + self.winfo_width(), y + self.winfo_height()))
            self._shade = ImageTk.PhotoImage(ImageEnhance.Brightness(shot).enhance(.4), master=self)
            self.dialog.create_image(0, 0, image=self._shade, anchor="nw", tags="shade")
            self.dialog.tag_lower("shade")
        except (ImportError, OSError):
            pass                                    # a plain dark background
        self.dialog.place(relx=0, rely=0, relwidth=1, relheight=1)
        tk.Misc.tkraise(self.dialog)

    def close_settings(self):
        self.dialog.place_forget()

    # ------------------------------------------------------------ settings header
    def _settings_head(self, parent):
        """Back link to the profiles, tab bar and gear, then the current profile; shared by the settings pages."""
        s = self.s
        self.back_btn = self.back_link(parent, _("Perfis"), lambda: self.show("profiles"))
        self.gear(parent)
        self.tiles, self.tab_titles = {}, {}
        for title, key in SECTIONS:
            t = tk.Canvas(parent, width=int(96 * s), height=int(82 * s), bg=BG, highlightthickness=0, cursor="hand2")
            self.tiles[key] = t
            self.tab_titles[key] = _(title)
            t.bind("<Button-1>", lambda e, k=key: self.show(k))
            t.bind("<Enter>", lambda e, k=key: self.paint_tab(k, hover=True))
            t.bind("<Leave>", lambda e, k=key: self.paint_tab(k))
            self.paint_tab(key)
        self.layout_tabs([key for _t, key in SECTIONS])
        self.slot_icon = self.put(tk.Canvas(parent, width=int(24 * s), height=int(24 * s), bg=BG, highlightthickness=0),
                                  34, 112, "center")
        self.text(parent, _("Perfil atual:"), 46, 113, 20, SUBTLE)
        platform = self.put(tk.Canvas(parent, width=int(22 * s), height=int(22 * s), bg=BG, highlightthickness=0),
                            34, 138, "center")
        img = self.image("platform", 20)
        if img is not None:                         # the official app's platform mark (Windows: XInput)
            platform.create_image(11 * s, 11 * s, image=img)
        self.slot_name = self.text(parent, "", 46, 138, 20, SUBTLE)
        self.profile_note = self.text(parent, "", 47, 158, 11, MUTED)

    def layout_tabs(self, keys):
        """Place the tabs of ``keys`` at the official tab positions, the others hidden."""
        for t in self.tiles.values():
            t.place_forget()
        for i, key in enumerate(keys):
            self.put(self.tiles[key], TAB_X + TAB_STEP * i, 0, "n")

    def paint_tab(self, key, hover=False):
        """Tab bar item: the official icon at half its size and the label, accent with an underline when it is the
        open page. Motion's label is bold, like in the official app."""
        s, t = self.s, self.tiles[key]
        on = key == self.page
        color = ACCENT if on else FG if hover else SUBTLE
        t.delete("all")
        img = self.image(f"tab-{key}-{'selection' if on else 'normal'}", TAB_ICON_H.get(key, 55))
        if img is not None:
            t.create_image(48 * s, 0, image=img, anchor="n")
        else:
            self.icon(t, key, 48, 30, color)
        t.create_text(48 * s, 61 * s, text=self.tab_titles[key], fill=color,
                      font=theme.px(14, "bold" if key == "gyro" else "normal"))
        if on:
            t.create_line(4 * s, 79 * s, 92 * s, 79 * s, fill=ACCENT, width=max(1, round(2 * s)))

    # ------------------------------------------------------------ settings pages
    def page_picture(self, p, key, mode="view"):
        picture, zoom, x, top = PAGE_PICTURE[key]
        c = self.picture_at(p, picture, mode, zoom, x, top, PAGE_TOP)
        self.page_canvas[key] = c
        return c

    def _p_buttons(self, p):
        s = self.s
        self.map_canvas = self.picture_at(p, "front", "map", MAP_ZOOM, 300, 226, PAGE_TOP, MAP_ROOM)
        self.map_items = self.ctrl[self.map_canvas][0]
        self.map_back = self.picture_at(p, "back", "back", MAP_ZOOM, 300, 227, PAGE_TOP, MAP_ROOM)
        self.map_places = {c: {k: c.place_info()[k] for k in ("x", "y")} for c in (self.map_canvas, self.map_back)}
        self.view_btns = {}
        self.view_row = tk.Frame(p, bg=BG, width=int(240 * s), height=int(34 * s))
        for key, text, x in (("front", _("Frente"), 0), ("back", _("Verso"), 139)):
            b = tk.Canvas(self.view_row, width=int(97 * s), height=int(33 * s), bg=BG, highlightthickness=0,
                          cursor="hand2")
            b.bind("<Button-1>", lambda e, k=key: self.map_view(k))
            self.hover_view(b, self.view_btns)
            self.put(b, x, 0)
            self.view_btns[key] = (b, text)
        if self.photo("back", MAP_ZOOM):            # the back view needs the official back render
            self.put(self.view_row, 422, 599 - PAGE_TOP)
        self.map_view("front")
        self.put(self.button(p, _("Restaurar todos os botões"), self.reset_mapping), 1060, 615 - PAGE_TOP, "e")   # on the Front/Back line

    def map_view(self, key):
        """Front or back view of the Mapping page."""
        self.paint_view_buttons(self.view_btns, key)
        shown, hidden = (self.map_canvas, self.map_back) if key == "front" else (self.map_back, self.map_canvas)
        hidden.place_forget()
        shown.place(**self.map_places[shown])
        self.page_canvas["buttons"] = shown

    def hover_view(self, b, buttons):
        """Front / Back button ``b`` of ``buttons`` redrawn when the pointer enters or leaves it."""
        for seq, on in (("<Enter>", True), ("<Leave>", False)):
            b.bind(seq, lambda e, on=on: (setattr(b, "hovered", on), self.paint_view_buttons(buttons)))

    def paint_view_buttons(self, buttons, key=None):
        """The Front / Back buttons: the open view's is blue, its text bold; under the pointer brighter, with white
        text. ``key``: the open view (default: the one painted last)."""
        s, opened = self.s, self.__dict__.setdefault("_open_view", {})
        if key is None:
            key = opened[id(buttons)]
        opened[id(buttons)] = key
        for k, (b, text) in buttons.items():
            on, lit = k == key, getattr(b, "hovered", False)
            w, h = 97 * s, 33 * s
            fill = ("#33799b" if lit else ACCENT_DEEP) if on else (TILE_HI if lit else "#282828")
            b.delete("all")
            img = smooth_image(self, ("view", fill, w), w - 2 * s, h - 2 * s,
                               lambda d, f, fill=fill: d.rounded_rectangle((0, 0, (w - 2 * s) * f - 1, (h - 2 * s) * f - 1),
                                                                           4 * s * f, fill=fill))
            if img is not None:
                b.create_image(s, s, image=img, anchor="nw")
            else:
                rounded(b, s, s, w - s, h - s, 4 * s, fill=fill, outline="")
            b.create_text(w / 2, h / 2, text=text, fill=FG if on or lit else "#939393",
                          font=theme.px(18, "bold" if on else "normal"))

    def _p_picker(self, parent):
        """Function picker of a button (the official app's page of glyphs). L4, R4, PL and PR of an Ultimate 2 also
        get a switch that makes them press several functions at once (upstream PR #24): marked in the accent colour,
        joined by "+" under the grid and written by OK."""
        page = tk.Frame(parent, bg=BG)
        self.back_link(page, _("Voltar"), lambda: self.show("buttons"))
        self.map_choice = tk.StringVar()
        self.map_choice.trace_add("write", lambda *_: self.v["keys"][self.sel_btn].get() != self.map_choice.get()
                                  and self.v["keys"][self.sel_btn].set(self.map_choice.get()))
        self.map_combo, self.combo_pick = tk.BooleanVar(), set()      # the switch; the functions marked so far
        self.combo_row = tk.Frame(page, bg=BG)                        # placed only for buttons that can combine
        tk.Label(self.combo_row, text=_("Apertar vários ao mesmo tempo"), bg=BG, fg=MUTED,
                 font=theme.px(19)).pack(side="left", padx=(0, int(16 * self.s)))
        Toggle(self.combo_row, self.map_combo, self.s).pack(side="left")
        self.combo_show = tk.Canvas(page, width=int(500 * self.s), height=int(40 * self.s), bg=BG, highlightthickness=0)
        self.combo_ok = self.dialog_pill(page, _("OK"), self.combo_done, 130, 40, theme.BTN_OFF, theme.BTN_OFF_FG)
        self.combo_cancel = self.dialog_pill(page, _("Cancelar"), lambda: self.show("buttons"), 130, 40, theme.BTN_OFF,
                                             theme.DIALOG_FG)
        self.map_chips = (self.put(tk.Frame(page, bg=BG), 327, 217), None)
        self.more_link = tk.Label(page, bg=BG, fg=MUTED, font=theme.px(14), cursor="hand2")
        self.more_link.bind("<Button-1>", lambda e: self.build_map_chips(not self.picker_all))
        self.build_map_chips()
        self.map_combo.trace_add("write", lambda *_: self.combo_switched())
        return page

    def glyph_grid(self, parent, var, functions, cols, after):
        """The function picker's grid: the official glyph of each function (white on hover) with a dot under the
        current one; a click picks it (:meth:`picker_click`) and runs ``after()`` unless the switch is on. Returns
        the trace, so the grid can be rebuilt."""
        s = self.s
        cells = []
        for i, fn in enumerate(functions):
            c = tk.Canvas(parent, width=int(76 * s), height=int(76 * s), bg=BG, highlightthickness=0, cursor="hand2")
            c.grid(row=i // cols, column=i % cols)
            c.bind("<Button-1>", lambda e, fn=fn: self.picker_click(fn, after))
            c.bind("<Enter>", lambda e, c=c, fn=fn: self.paint_glyph(c, fn, var, True))
            c.bind("<Leave>", lambda e, c=c, fn=fn: self.paint_glyph(c, fn, var, False))
            cells.append((c, fn))

        def paint(*_):
            for c, fn in cells:
                self.paint_glyph(c, fn, var, False)
        self.paint_cells = paint
        trace = var.trace_add("write", paint)
        paint()
        return trace

    def paint_glyph(self, c, fn, var, hover):
        """One cell of the picker: the official picker glyph (its own set, all 56 px tall) and, under the current
        function (each of a combo's), a white dot. With the switch on, the marked functions are the accent glyphs
        with an accent dot, and those that cannot be combined are dimmed and ignore the pointer."""
        s, multi = self.s, self.map_combo.get()
        off = multi and fn not in config.COMBO_KEYS
        marked = fn in self.combo_pick if multi else fn in var.get().split("+")
        c.delete("all")
        c.configure(cursor="" if off else "hand2")
        if multi and marked:
            img = self.image(f"glyph-{fn}-selection", 56)
        else:                                          # dimmed: the glyph's grey over BG comes out at BTN_OFF_FG
            img = self.image(f"pick-{fn}-{'enter' if hover and not off else 'normal'}", 56, .53 if off else 1.0)
        if img is not None:
            c.create_image(38 * s, 38 * s, image=img)
        else:
            fill = ACCENT if multi and marked else theme.BTN_OFF_FG if off else FG if hover else theme.GLYPH
            c.create_text(38 * s, 38 * s, text=self.glyph(fn), fill=fill, font=theme.px(20, "bold"))
        if marked:
            d, ink = 4 * s, ACCENT if multi else FG
            dot = smooth_image(self, ("dot", d, ink), d, d,
                               lambda dr, k: dr.ellipse((0, 0, d * k - 1, d * k - 1), fill=ink))
            if dot is not None:
                c.create_image(37.5 * s, 55.5 * s, image=dot)
            else:
                c.create_oval(35.5 * s, 54.5 * s, 39.5 * s, 58.5 * s, fill=ink, outline="")

    def can_combine(self):
        return self.sel_btn in COMBO_BUTTONS.get(self.model.key, ())

    def open_picker(self, name):
        self.select_button(name)
        if self.can_combine():
            self.put(self.combo_row, 540, 182, "center")
        else:
            self.combo_row.place_forget()
        self.map_combo.set(self.can_combine() and "+" in self.map_choice.get())    # rebuilds the grid
        self.show("picker")

    def combo_switched(self):
        """The switch moved: the marks start again from the button's function, and the grid is rebuilt."""
        parts = self.map_choice.get().split("+")
        self.combo_pick = {fn for fn in parts if fn in config.COMBO_KEYS}
        self.build_map_chips(not set(parts) <= set(OFFICIAL_ORDER))       # its function is one of the others

    def picker_click(self, fn, after):
        """A glyph clicked: with the switch on it is marked or unmarked (those that cannot be combined do nothing);
        otherwise it becomes the button's function and ``after()`` runs."""
        if not self.map_combo.get():
            self.map_choice.set(fn)
            after()
        elif fn in config.COMBO_KEYS:
            self.combo_pick ^= {fn}
            self.paint_cells()
            self.paint_combo()

    def paint_combo(self):
        """Under the grid with the switch on: the marked functions joined by "+" (in the protocol's order, not the
        clicks': the controller stores a bit mask), or a hint while none is; OK is blue only with one or more."""
        c, s = self.combo_show, self.s
        c.delete("all")
        marked = [fn for fn in config.COMBO_KEYS if fn in self.combo_pick]
        if marked:
            self.glyph_row(c, 250 * s, 20 * s, marked, 45, "selection", "center")
        else:
            c.create_text(250 * s, 20 * s, text=_("Escolha as funções que o botão vai apertar juntas"), fill=MUTED,
                          font=theme.px(16))
        ok = self.combo_ok
        ok.hover, ok.hover_fg = ("#33799b", FG) if marked else (theme.BTN_OFF, None)
        ok.set(fill=ACCENT_DEEP if marked else theme.BTN_OFF, fg=FG if marked else theme.BTN_OFF_FG)

    def combo_done(self):
        """OK: the marked functions become the button's (one alone is a plain mapping); nothing marked: no-op."""
        marked = [fn for fn in config.COMBO_KEYS if fn in self.combo_pick]
        if marked:
            self.map_choice.set("+".join(marked))
            self.show("buttons")

    def build_map_chips(self, everything=False):
        """The functions the connected controller can assign: the official app's, then, on request, the others this
        app offers (rebuilt when another model is read). With the switch on only the official ones show, the
        others being single functions, and the marked ones, OK and Cancel take the link's place."""
        holder, trace = self.map_chips
        if trace:
            self.map_choice.trace_remove("write", trace)
        for w in holder.winfo_children():
            w.destroy()
        multi = self.map_combo.get()
        order = PICKER_ORDER[self.model.key]
        others = [fn for fn in order if fn not in OFFICIAL_ORDER]
        self.picker_all = everything and bool(others) and not multi
        shown = self.picker_shown = order if self.picker_all else [fn for fn in order if fn in OFFICIAL_ORDER]
        self.map_chips = (holder, self.glyph_grid(holder, self.map_choice, shown, 6, after=lambda: self.show("buttons")))
        if others and not multi:
            self.more_link.configure(text=_("Menos funções") if self.picker_all else _("Mais funções"))
            self.put(self.more_link, 540, 217 + 76 * -(-len(shown) // 6) + 24, "center")
        else:
            self.more_link.place_forget()
        for w, x, y in ((self.combo_show, 540, 469), (self.combo_ok, 463, 538), (self.combo_cancel, 621, 538)):
            if multi:
                self.put(w, x, y, "center")
            else:
                w.place_forget()
        if multi:
            self.paint_combo()

    def _p_sticks(self, p):
        col = self.column(p, 576)
        st, f = self.v["sticks"], self.v["feat"]
        for (side, lbl), y in zip((("left", _("Analógico esquerdo")), ("right", _("Analógico direito"))), (29, 179)):
            self.label_at(col, lbl, y)
            self.range_at(col, y + 54, st[f"{side}_start"], st[f"{side}_end"], 128, start_min=16)
        self.toggle_pair(col, _("Inverter eixo X"), 329, f["invert_LS_X"], f["invert_RS_X"])
        self.toggle_pair(col, _("Inverter eixo Y"), 419, f["invert_LS_Y"], f["invert_RS_Y"])
        for text, var, y in ((_("Trocar analógicos esquerdo e direito"), f["swap_sticks"], 509),
                             (_("Trocar D-pad e analógico esquerdo"), f["swap_LS_dpad"], 554)):
            self.label_at(col, text, y)
            self.toggle_at(col, 341, y + 3, var)
        self.page_picture(p, "sticks")

    def _p_triggers(self, p):
        col = self.column(p, 360)
        t = self.v["triggers"]
        for (side, lbl), y in zip((("left", _("Gatilho LT")), ("right", _("Gatilho RT"))), (29, 179)):
            self.label_at(col, lbl, y)
            # like the official ranges: 0 and 100 under the thumbs (the output), the dragged value above it
            self.range_at(col, y + 54, t[f"{side}_start"], t[f"{side}_end"], 255, labels=("0", "100"),
                          tip=lambda v: str(round(v * 100 / 255)))
        self.label_at(col, _("Trocar LT e RT"), 329)
        self.toggle_at(col, 341, 332, self.v["feat"]["swap_triggers"])
        self.page_picture(p, "triggers")

    def _p_rumble(self, p):
        col = self.column(p, 720)
        for var, lbl, y in ((self.v["rumble_l"], _("Vibração esquerda"), 29), (self.v["rumble_r"], _("Vibração direita"), 179)):
            self.label_at(col, lbl, y - 1, 20)
            self.slider_at(col, y + 55, var, 0, 5, ticks=True)
        self.label_at(col, _("* Segure LT / RT para testar a vibração"), 326, 14)
        c = self.xr_card = tk.Frame(col, bg=BG, width=int(372 * self.s), height=int(330 * self.s))   # only some pads
        self.show_xr(True)
        self.label_at(c, _("Vibração nos gatilhos"), 20)
        self.toggle_at(c, 341, 20, self.v["feat"]["trigger_rumble"])
        xr = self.v["xr"]
        for side, y in (("left", 80), ("right", 200)):
            self.label_at(c, "LT" if side == "left" else "RT", y)
            self.range_at(c, y + 54, xr[f"{side}_start"], xr[f"{side}_end"], 100, fmt=str, start_max=91, end_min=9)
        self.page_picture(p, "rumble")

    def show_xr(self, on):
        """The trigger rumble settings (controllers with trigger motors only)."""
        if on:
            self.put(self.xr_card, 0, 370)
        else:
            self.xr_card.place_forget()

    def _p_gyro(self, p):
        s = self.s
        c = self.panel(p, 48, 196 - PAGE_TOP, 300, 280)
        tk.Label(c, text=_("Mapear o sensor de movimento para:"), bg=theme.PANEL, fg=MUTED, font=theme.px(18)).pack(anchor="w")
        opts = [(0, _("Desativado")), (1, _("Analógico direito")), (2, _("Analógico esquerdo"))]
        look = dict(fill="#1c1c1c", line="#a6a6a6", radius=3, pad=21, arrow=7)
        Dropdown(c, self.v["gyro_type"], opts, s, 254, 36, theme.px(16), **look).pack(anchor="w", pady=(int(9 * s), 0))
        more = self.gyro_more = tk.Frame(c, bg=theme.PANEL)        # the rest only matters with the sensor mapped
        for label, var, options in ((_("Ativação"), self.v["gyro_mode"], [(1, _("Segurar o botão")),
                                                                          (2, _("Apertar liga/desliga"))]),
                                    (_("Botão de ativação"), self.v["gyro_key"], [(k, k) for k in GYRO_KEYS])):
            tk.Label(more, text=label, bg=theme.PANEL, fg=MUTED, font=theme.px(16)).pack(anchor="w", pady=(int(14 * s), 0))
            Dropdown(more, var, options, s, 254, 36, theme.px(16), **look).pack(anchor="w", pady=(int(9 * s), 0))
        for label, var, lo, hi in ((_("Sensibilidade"), self.v["gyro_sens"], 1, 10),
                                   (_("Compensação de zona morta"), self.v["gyro_dead"], 0, 100)):
            tk.Label(more, text=label, bg=theme.PANEL, fg=MUTED, font=theme.px(16)).pack(anchor="w", pady=(int(14 * s), 0))
            Slider(more, var, lo, hi, s).pack(fill="x", pady=(int(4 * s), 0))
        self.v["gyro_type"].trace_add("write", lambda *_: self.paint_gyro())
        self.paint_gyro()

    def paint_gyro(self):
        if self.v["gyro_type"].get():
            self.gyro_more.pack(fill="x")
        else:
            self.gyro_more.pack_forget()

    # ------------------------------------------------------------ navigation
    def set_preview_only(self, on):
        self.preview_only = on
        self.preview_tip.hide()
        for button in self.home_buttons:            # the other pages are out of reach while it is on
            button.configure(state="disabled" if on else "normal", cursor="" if on else "hand2")
        if on and self.page != "home":
            self.show("home")

    def show(self, name):
        if self.preview_only and name != "home":
            return
        for page in self.pages.values():
            page.place_forget()
        if name in self.tiles:
            self.settings.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.pages[name].place(x=0, y=round(PAGE_TOP * self.s), relwidth=1, relheight=1,
                                   height=-round(PAGE_TOP * self.s))
        else:
            self.settings.place_forget()
            self.pages[name].place(relx=0, rely=0, relwidth=1, relheight=1)
        self.page = name
        for key in self.tiles:
            self.paint_tab(key)
        if name == "profiles":
            self.paint_slots()
        self.place_notices()

    def select_slot(self, i, gather=True):
        if self.preview_only:
            return
        if gather and self.doc:
            self.gather()
        self.slot = i
        if self.doc:
            self.load()
        self.refresh_slots()

    def refresh_slots(self):
        """Current profile (settings header and Profiles rows; blue = active on the controller) and the 'not
        active' banner."""
        act = self.active_slot
        self.slot_name.configure(text=self.v["name"].get() or _("Perfil {}").format(self.slot + 1))
        self.slot_icon.delete("all")
        self.slot_icon_draw(self.slot_icon, self.slot, self.slot == act, 12, 12, 24)
        self.paint_slots()
        if self.doc is None or act is None or act == self.slot:
            self.show_notice(self.banner, False)
            return
        where = _("no perfil padrão (sem perfil custom)") if act not in (0, 1, 2) else _("no Perfil {}").format(act + 1)
        self.banner_text.configure(text=_("O controle está {}. As mudanças do Perfil {} são salvas, "
                                          "mas só aparecem quando você ativa esse perfil no botão de perfil do controle.")
                                 .format(where, self.slot + 1))
        if act in (0, 1, 2):
            self.banner_btn.pack(side="right", padx=(int(10 * self.s), 0))
        else:
            self.banner_btn.pack_forget()
        self.show_notice(self.banner, True)

    def show_notice(self, notice, on):
        """Show or hide one of the notices (profile not active, Bluetooth, X/D conflict, DInput)."""
        if on:
            notice.pack(fill="x", pady=(0, int(6 * self.s)))
        else:
            notice.pack_forget()
        self.place_notices()

    def place_notices(self):
        """The notices float, stacked, over free space of the open page: nothing under them moves and the gear, back
        link and tabs stay in reach."""
        if not self.notices.pack_slaves():
            self.notices.place_forget()
            return
        if self.page in self.tiles:
            x, y, w = 230, 88, 830          # under the tabs, right of the current profile
        elif self.page == "profiles":
            x, y, w = 90, 420, 900          # under the profile rows
        else:
            x, y, w = 90, 6, 926            # between the back link and the gear
        wrap = round((w - 36) * self.s)                                         # 36: the panels' side padding
        for text in (self.btinfo_text, self.conflict_text, self.dinput_text):
            text.configure(wraplength=wrap)
        btn = self.banner_btn.winfo_reqwidth() + int(10 * self.s) if self.banner_btn.winfo_manager() else 0
        self.banner_text.configure(wraplength=wrap - btn)
        self.put(self.notices, x, y, in_=self.body, width=round(w * self.s))
