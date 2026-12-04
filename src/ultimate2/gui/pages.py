"""Mixin: layout helpers and every page, laid out like the official 8BitDo Ultimate Software V2 (see DESIGN.md):
home (controller, Profiles and Firmware), Profiles (the three slots), the settings (tab bar over a settings column and
the controller), the function picker of the Buttons page, Firmware and the Settings dialog."""
import tkinter as tk
import webbrowser

from . import i18n, theme
from .catalog import GYRO_KEYS, KEY_NAMES_FOR, LED_TARGETS, SECTIONS
from .drawing import rounded
from .geometry import CALLOUT_ROOM, HEIGHT, WIDTH
from .i18n import LANGS, _
from .theme import ACCENT, ACCENT_DEEP, BG, FG, LINE, MUTED, SKINS, SUBTLE, THEME_NAMES, TILE, TILE_HI
from .widgets import ColorPicker, Pill, RangeSlider, ScrollColumn, Select, Slider, Toggle, field

TAB_W, TAB_H = 104, 66           # tab bar item
SIDE_W = 360                     # settings column
PAGE_ZOOM = 1.12                 # controller picture of the settings pages
HELP_URL = "https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux#troubleshooting"
PAGE_PICTURE = {"sticks": "sticks", "triggers": "triggers", "rumble": "rumble", "gyro": "front", "leds": "leds"}


class Pages:
    """Builds the widgets bound to ``self.v`` (see :class:`ultimate2.gui.app.App`)."""

    # ------------------------------------------------------------ helpers
    def button(self, parent, text, cmd, primary=False):
        return Pill(parent, text, self.s, cmd=cmd, fill=ACCENT_DEEP if primary else theme.PANEL, fg=FG,
                    hover="#33799b" if primary else TILE_HI, font=theme.font(10), radius=8, padx=16, pady=7)

    def card(self, parent, title=None):
        """Section of a settings column: an optional title and the frame to fill (flat, like the official app)."""
        f = tk.Frame(parent, bg=parent["bg"])
        f.pack(fill="x", pady=(int(4 * self.s), int(12 * self.s)))
        if title:
            tk.Label(f, text=title, bg=f["bg"], fg=MUTED, font=theme.font(12)).pack(anchor="w", pady=(0, int(4 * self.s)))
        return f

    def panel(self, parent):
        """Rounded panel of the official RGB and Motion pages; returns the frame to fill."""
        s = self.s
        c = tk.Canvas(parent, bg=parent["bg"], highlightthickness=0, height=1)
        c.pack(fill="x", pady=(int(4 * s), 0))
        inner = tk.Frame(c, bg=theme.PANEL)
        win = c.create_window(int(18 * s), int(14 * s), window=inner, anchor="nw")

        def fit(e=None):
            c.configure(height=inner.winfo_reqheight() + int(28 * s))
            c.delete("bg")
            rounded(c, 0, 0, c.winfo_width(), int(c["height"]), 6 * s, fill=theme.PANEL, outline="", tags="bg")
            c.tag_lower("bg")
            c.itemconfigure(win, width=max(c.winfo_width() - int(36 * s), 1))
        inner.bind("<Configure>", fit)
        c.bind("<Configure>", fit)
        return inner

    @staticmethod
    def row(parent):
        r = tk.Frame(parent, bg=parent["bg"])
        r.pack(fill="x")
        return r

    def slider(self, parent, label, var, lo, hi, fmt=str, ticks=False):
        """Label (and value, unless ``ticks`` number the steps) over a slider."""
        s, bg = self.s, parent["bg"]
        r = tk.Frame(parent, bg=bg)
        r.pack(fill="x", pady=int(4 * s))
        top = tk.Frame(r, bg=bg)
        top.pack(fill="x")
        tk.Label(top, text=label, bg=bg, fg=MUTED, font=theme.font(12)).pack(side="left")
        if not ticks:
            val = tk.Label(top, bg=bg, fg=FG, font=theme.font(9))
            val.pack(side="right")
            var.trace_add("write", lambda *_: val.configure(text=fmt(var.get())))
        Slider(r, var, lo, hi, s, ticks=ticks).pack(fill="x", pady=(int(4 * s), 0))

    def range_slider(self, parent, label, start, end, hi, **kw):
        """Label over a two-thumb range shown 0-100, like the official stick and trigger ranges."""
        s, bg = self.s, parent["bg"]
        r = tk.Frame(parent, bg=bg)
        r.pack(fill="x", pady=(int(4 * s), int(10 * s)))
        tk.Label(r, text=label, bg=bg, fg=MUTED, font=theme.font(12)).pack(anchor="w")
        pct = lambda v: str(round(v * 100 / hi))
        RangeSlider(r, start, end, 0, hi, s, fmt=kw.pop("fmt", pct), **kw).pack(fill="x", pady=(int(6 * s), 0))

    def toggle(self, parent, label, var):
        r = tk.Frame(parent, bg=parent["bg"])
        r.pack(fill="x", pady=int(5 * self.s))
        tk.Label(r, text=label, bg=parent["bg"], fg=MUTED, font=theme.font(12)).pack(side="left")
        Toggle(r, var, self.s).pack(side="right")

    def toggle_pair(self, parent, label, left, right):
        """Label, then L and R switches on one line (the official Invert X/Y-Axis rows)."""
        s, bg = self.s, parent["bg"]
        tk.Label(parent, text=label, bg=bg, fg=MUTED, font=theme.font(12)).pack(anchor="w", pady=(int(5 * s), 0))
        r = tk.Frame(parent, bg=bg)
        r.pack(fill="x", padx=(int(20 * s), 0))
        for text, var in (("L", left), ("R", right)):
            cell = tk.Frame(r, bg=bg)
            cell.pack(side="left", expand=True, fill="x")
            tk.Label(cell, text=text, bg=bg, fg=MUTED, font=theme.font(12)).pack(side="left")
            Toggle(cell, var, s).pack(side="left", padx=int(18 * s))

    def chips(self, parent, var, options, cols, glyphs=False, after=None):
        """Grid of selectable chips bound to a variable (options: list of ``(value, label)``); returns ``(grid, trace)``
        so a grid can be rebuilt. ``glyphs``: the big borderless labels of the function picker; ``after()`` runs
        after a click."""
        s = self.s
        grid = tk.Frame(parent, bg=parent["bg"])
        grid.pack(fill="x", pady=int(4 * s))
        labels = []
        look = dict(fill=BG, hover=TILE, font=theme.font(15, "bold"), radius=6, padx=6, pady=10) if glyphs else \
            dict(fill=TILE, hover=TILE_HI, font=theme.font(9), radius=6, padx=8, pady=6)
        for i, (value, text) in enumerate(options):
            c = Pill(grid, text, s, cmd=lambda v=value: (var.set(v), after and after()), **look)
            c.grid(row=i // cols, column=i % cols, sticky="ew", padx=int(3 * s), pady=int(3 * s))
            labels.append((value, c))
        for col in range(cols):
            grid.columnconfigure(col, weight=1, uniform="chips")

        def paint(*_):
            for value, c in labels:
                on = str(var.get()) == str(value)
                if glyphs:
                    c.set(fg=ACCENT if on else theme.GLYPH)
                else:
                    c.set(fill=ACCENT_DEEP if on else TILE, fg=FG if on else SUBTLE)
        trace = var.trace_add("write", paint)
        paint()
        return grid, trace

    def picture(self, parent, key, mode="view", zoom=PAGE_ZOOM, ox=0):
        """Canvas with the controller (official render ``key`` or the drawing) for a page; returns it."""
        s = self.s * zoom
        c = tk.Canvas(parent, width=int((WIDTH + 2 * ox) * s), height=int(HEIGHT * s), bg=BG, highlightthickness=0)
        self.draw_controller(c, mode, ox=ox, picture=key, zoom=zoom)
        return c

    def back_link(self, parent, text, cmd):
        """The official app's back link: a chevron over its label, a square highlight on hover."""
        s = self.s
        c = tk.Canvas(parent, width=int(72 * s), height=int(62 * s), bg=BG, highlightthickness=0, cursor="hand2")
        rounded(c, 1, 1, 71 * s, 61 * s, 4 * s, fill=BG, outline="", tags="bg")
        c.create_line(39 * s, 12 * s, 31 * s, 21 * s, 39 * s, 30 * s, fill=SUBTLE, width=max(2, round(2 * s)),
                      capstyle="round", joinstyle="round")
        c.create_text(36 * s, 46 * s, text=text, fill=SUBTLE, font=theme.font(10))
        c.bind("<Button-1>", lambda e: cmd())
        c.bind("<Enter>", lambda e: c.itemconfigure("bg", fill=TILE_HI))
        c.bind("<Leave>", lambda e: c.itemconfigure("bg", fill=BG))
        return c

    def square_tile(self, parent, text, icon, cmd):
        """Home page button: a grey square with a line icon over its label."""
        s = self.s
        w, h = 124, 102
        c = tk.Canvas(parent, width=int(w * s), height=int(h * s), bg=BG, highlightthickness=0, cursor="hand2")
        c.create_rectangle(0, 0, w * s, h * s, fill=TILE_HI, outline="", tags="bg", disabledfill=theme.DISABLED_FILL)
        self.icon(c, icon, w / 2, 40, MUTED)
        c.create_text(w / 2 * s, 78 * s, text=text, fill=MUTED, disabledfill=LINE, font=theme.font(10))
        c.bind("<Button-1>", lambda e: c["state"] != "disabled" and cmd())
        c.bind("<Enter>", lambda e: c["state"] != "disabled" and c.itemconfigure("bg", fill=LINE))
        c.bind("<Leave>", lambda e: c.itemconfigure("bg", fill=TILE_HI))
        return c

    def gear(self, parent):
        """Settings button of the official title bar."""
        s = self.s
        c = tk.Canvas(parent, width=int(34 * s), height=int(34 * s), bg=BG, highlightthickness=0, cursor="hand2")
        self.icon(c, "settings", 17, 17, SUBTLE)
        c.bind("<Button-1>", lambda e: self.open_settings())
        return c

    # ------------------------------------------------------------ home
    def _p_home(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", padx=int(16 * s), pady=(int(8 * s), 0))
        self.gear(top).pack(side="right")
        self.home_title = tk.Label(page, text="Ultimate 2 Wireless", bg=BG, fg=SUBTLE, font=theme.font(15))
        self.home_title.pack(pady=(int(36 * s), 0))
        self.home_sub = tk.Label(page, text="", bg=BG, fg=MUTED, font=theme.font(9))
        self.home_sub.pack(pady=(int(2 * s), int(10 * s)))
        self.home_canvas = self.picture(page, "home", mode="home", zoom=.9)
        self.home_canvas.pack()
        self.home_items = self.ctrl[self.home_canvas][0]
        self.page_canvas["home"] = self.home_canvas
        self.pill = tk.Canvas(page, height=int(22 * s), bg=BG, highlightthickness=0)      # connection badge
        self.pill.pack(pady=(int(14 * s), int(10 * s)))
        row = tk.Frame(page, bg=BG)
        row.pack()
        self.home_buttons = [self.square_tile(row, _("Perfis"), "profiles", lambda: self.show("profiles")),
                             self.square_tile(row, _("Firmware"), "firmware", lambda: self.show("firmware"))]
        for b in self.home_buttons:
            b.pack(side="left", padx=int(10 * s))
        help_ = tk.Canvas(page, width=int(34 * s), height=int(34 * s), bg=BG, highlightthickness=0, cursor="hand2")
        help_.create_oval(1, 1, 33 * s, 33 * s, fill=TILE_HI, outline="")
        help_.create_text(17 * s, 17 * s, text="?", fill=FG, font=theme.font(13, "bold"))
        help_.bind("<Button-1>", lambda e: webbrowser.open(HELP_URL))
        help_.place(x=int(14 * s), rely=1, y=-int(14 * s), anchor="sw")
        return page

    # ------------------------------------------------------------ profiles
    def _p_profiles(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", padx=int(10 * s), pady=(int(8 * s), 0))
        self.back_link(top, _("Início"), lambda: self.show("home")).pack(side="left")
        self.gear(top).pack(side="right", anchor="n", padx=int(6 * s))
        tk.Label(page, text=_("Perfis"), bg=BG, fg=theme.DIM, font=theme.font(20)).pack()
        tk.Label(page, text=_("Perfis no controle"), bg=BG, fg=theme.ROW_FG, font=theme.font(13)).pack(pady=(int(14 * s), int(8 * s)))
        rows = tk.Frame(page, bg=BG)
        rows.pack()
        self.slot_rows, self.slot_menus = [], []
        for i in range(3):
            line = tk.Frame(rows, bg=BG)
            line.pack()
            r = tk.Canvas(line, width=int(386 * s), height=int(50 * s), bg=BG, highlightthickness=0, cursor="hand2")
            r.pack(side="left")
            r.bind("<Button-1>", lambda e, i=i: self.open_slot(i))
            r.bind("<Enter>", lambda e, r=r: r.itemconfigure("bg", fill=theme.ROW_HOVER))
            r.bind("<Leave>", lambda e, r=r: r.itemconfigure("bg", fill=BG))
            m = tk.Canvas(line, width=int(52 * s), height=int(50 * s), bg=BG, highlightthickness=0, cursor="hand2")
            m.pack(side="left", padx=(int(10 * s), 0))
            for k in range(3):
                x = (16 + 10 * k) * s
                m.create_oval(x - 2.5 * s, 22.5 * s, x + 2.5 * s, 27.5 * s, fill=MUTED, outline="")
            m.create_line(0, 49 * s, 52 * s, 49 * s, fill=theme.ROW_LINE)
            m.bind("<Button-1>", lambda e, i=i, m=m: self.slot_menu(i).tk_popup(m.winfo_rootx() + m.winfo_width(),
                                                                                 m.winfo_rooty()))
            self.slot_rows.append(r)
            self.slot_menus.append(m)
        self.rename_entry = None
        tk.Label(page, text=_("Backup"), bg=BG, fg=theme.ROW_FG, font=theme.font(13)).pack(pady=(int(22 * s), int(8 * s)))
        r = tk.Frame(page, bg=BG)
        r.pack()
        self.backup_buttons = []
        for text, cmd in ((_("Fazer backup"), self.backup), (_("Restaurar backup"), self.restore)):
            b = Pill(r, text, s, cmd=cmd, fill="#2e2e2e", hover=TILE_HI, font=theme.font(12), padx=22, pady=9)
            b.pack(side="left", padx=int(6 * s))
            self.backup_buttons.append(b)
        tk.Label(page, text=_("Clique num perfil para configurá-lo. O ícone azul marca o perfil em uso no controle."),
                 bg=BG, fg=LINE, font=theme.font(9)).pack(pady=(int(18 * s), 0))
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
        """Profiles page rows: slot icon (blue when the controller uses it), name, separator."""
        s = self.s
        for i, r in enumerate(self.slot_rows):
            name, custom = self.slot_label(i)
            r.delete("all")
            r.create_rectangle(0, 0, 386 * s, 49 * s, fill=BG, outline="", tags="bg")
            on = i == self.active_slot
            rounded(r, 8 * s, 10 * s, 38 * s, 40 * s, 4 * s, fill=ACCENT_DEEP if on else theme.ROW_FG, outline="")
            for k in range(3):
                y = (17 + 8 * k) * s
                lit = k == i
                r.create_oval(21 * s, y - 2.5 * s, 26 * s, y + 2.5 * s, outline="",
                              fill=(ACCENT if on else FG) if lit else ("#1d3a48" if on else "#5f5f5f"))
            r.create_text(50 * s, 25 * s, text=(name or _("Perfil {}").format(i + 1)) if custom else _("Vazio"),
                          anchor="w", fill=FG if i == self.slot else theme.ROW_FG, font=theme.font(12))
            r.create_line(0, 49 * s, 386 * s, 49 * s, fill=theme.ROW_LINE)

    def slot_menu(self, i):
        """The ••• menu of a slot: rename, turn its custom profile on/off, restore its defaults."""
        menu = tk.Menu(self, tearoff=0, bg=theme.PANEL, fg=FG, activebackground=TILE_HI, activeforeground=FG,
                       relief="flat", borderwidth=0, font=theme.font(10))
        _name, custom = self.slot_label(i)
        menu.add_command(label=_("Renomear"), command=lambda: self.rename_slot(i))
        menu.add_command(label=_("Desativar") if custom else _("Ativar"), command=lambda: self.toggle_slot(i))
        menu.add_command(label=_("Restaurar padrões"), command=lambda: (self.select_slot(i), self.reset_slot()))
        return menu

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
        entry = self.rename_entry = field(r, self.v["name"], 22, theme.font(11), s)
        win = r.create_window(48 * s, 25 * s, window=entry.master, anchor="w")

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
        s = self.s
        page = tk.Frame(parent, bg=BG)
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", padx=int(10 * s), pady=(int(8 * s), 0))
        self.back_link(top, _("Início"), lambda: self.show("home")).pack(side="left")
        body = tk.Frame(page, bg=BG)
        body.pack(fill="x", padx=int(100 * s), pady=(int(30 * s), 0))
        card = tk.Canvas(body, width=int(140 * s), height=int(100 * s), bg=BG, highlightthickness=0)
        card.pack(side="left", anchor="n")
        card.create_rectangle(1, 1, 139 * s, 99 * s, outline=ACCENT, width=max(1, round(1.5 * s)))
        self.icon(card, "gamepad", 70, 50, ACCENT)
        info = tk.Frame(body, bg=BG)
        info.pack(side="left", anchor="n", padx=int(24 * s))
        self.fw_name = tk.Label(info, text="Ultimate 2 Wireless", bg=BG, fg=FG, font=theme.font(15))
        self.fw_name.pack(anchor="w", pady=(int(10 * s), 0))
        self.fw_label = tk.Label(info, text="", bg=BG, fg=FG, font=theme.font(10))
        self.fw_label.pack(anchor="w")
        self.info_label = tk.Label(info, bg=BG, fg=MUTED, font=theme.font(9), justify="left")
        self.info_label.pack(anchor="w", pady=(int(14 * s), 0))
        tk.Label(page, text=_("A atualização de firmware não é feita por este app: use o app oficial (no Windows ou "
                              "pelo Wine) para atualizar."), bg=BG, fg=ACCENT, font=theme.font(9),
                 wraplength=int(700 * s)).pack(pady=(int(60 * s), 0))
        return page

    # ------------------------------------------------------------ settings dialog
    def _settings_dialog(self):
        """The gear's dialog over the window: General (language, drawing colour) and About."""
        s = self.s
        shade = self.dialog = tk.Frame(self, bg="#0b0b0b")
        box = tk.Frame(shade, bg=theme.PANEL, width=int(600 * s), height=int(400 * s))
        box.place(relx=.5, rely=.5, anchor="center")
        box.pack_propagate(False)
        side = tk.Frame(box, bg=theme.PANEL, width=int(170 * s))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(box, bg=TILE_HI, width=1).pack(side="left", fill="y")
        tk.Label(side, text=_("Configurações"), bg=theme.PANEL, fg=FG, font=theme.font(14)).pack(anchor="w", padx=int(26 * s),
                                                                                         pady=(int(28 * s), int(18 * s)))
        content = tk.Frame(box, bg=theme.PANEL)
        content.pack(side="left", fill="both", expand=True, padx=int(40 * s), pady=int(40 * s))
        close = tk.Label(box, text="✕", bg=theme.PANEL, fg=FG, font=theme.font(13), cursor="hand2")
        close.place(relx=1, x=-int(12 * s), y=int(8 * s), anchor="ne")
        close.bind("<Button-1>", lambda e: self.close_settings())
        general, about = tk.Frame(content, bg=theme.PANEL), tk.Frame(content, bg=theme.PANEL)
        self.dialog_tabs = {}
        for key, text, frame in (("general", _("Geral"), general), ("about", _("Sobre"), about)):
            t = tk.Label(side, text=text, bg=theme.PANEL, fg=FG, font=theme.font(10), anchor="w", padx=int(26 * s),
                         pady=int(10 * s), cursor="hand2")
            t.pack(fill="x")
            t.bind("<Button-1>", lambda e, k=key: self.settings_tab(k))
            self.dialog_tabs[key] = (t, frame)
        tk.Label(general, text=_("Idioma"), bg=theme.PANEL, fg=FG, font=theme.font(12)).pack(anchor="w")
        self.lang_pick = tk.StringVar(value=i18n.LANG)
        Select(general, self.lang_pick, list(LANGS.items()), s, fill=TILE_HI, font=theme.font(10), radius=4,
               padx=12, pady=5).pack(anchor="w", pady=(int(6 * s), int(18 * s)))
        self.lang_pick.trace_add("write", lambda *_a: self.set_lang(self.lang_pick.get()))
        self.skin_row = tk.Frame(general, bg=theme.PANEL)
        if not self.pictures:                       # the drawing's colours: only without the official renders
            self.skin_row.pack(anchor="w")
        tk.Label(self.skin_row, text=_("Cor do desenho"), bg=theme.PANEL, fg=FG, font=theme.font(12)).pack(anchor="w")
        self.skin_var = tk.StringVar(value=self.skin_pref)
        Select(self.skin_row, self.skin_var, [(k, _(v["name"])) for k, v in SKINS.items()] +
               [("auto", _("Automática (pela edição)"))], s, fill=TILE_HI, font=theme.font(10), radius=4, padx=12,
               pady=5).pack(anchor="w", pady=(int(6 * s), 0))
        self.skin_var.trace_add("write", lambda *_a: self.set_skin_pref(self.skin_var.get()))
        tk.Label(about, text="u2gui", bg=theme.PANEL, fg=FG, font=theme.font(14)).pack(anchor="w")
        tk.Label(about, text=_("Configurador open source do 8BitDo Ultimate 2 para Linux. Sem vínculo com a 8BitDo."),
                 bg=theme.PANEL, fg=MUTED, font=theme.font(9), wraplength=int(340 * s), justify="left").pack(anchor="w")
        self.settings_tab("general")

    def settings_tab(self, key):
        for k, (t, frame) in self.dialog_tabs.items():
            on = k == key
            t.configure(bg=ACCENT_DEEP if on else theme.PANEL)
            if on:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

    def open_settings(self):
        self.dialog.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.dialog.lift()

    def close_settings(self):
        self.dialog.place_forget()

    # ------------------------------------------------------------ settings header
    def _settings_head(self, parent):
        """Back link to the profiles, tab bar and gear, then the current profile; shared by the settings pages."""
        s = self.s
        head = tk.Frame(parent, bg=BG)
        head.pack(fill="x", padx=int(10 * s), pady=(int(8 * s), 0))
        self.back_btn = self.back_link(head, _("Perfis"), lambda: self.show("profiles"))
        self.back_btn.pack(side="left", anchor="n")
        self.gear(head).pack(side="right", anchor="n", padx=int(6 * s))
        bar = tk.Frame(head, bg=BG)
        bar.pack(side="left", padx=(int(70 * s), 0))
        self.tiles, self.tab_titles = {}, {}
        for title, key in SECTIONS:
            t = tk.Canvas(bar, width=int(TAB_W * s), height=int(TAB_H * s), bg=BG, highlightthickness=0, cursor="hand2")
            t.pack(side="left")
            self.tiles[key] = t
            self.tab_titles[key] = _(title)
            t.bind("<Button-1>", lambda e, k=key: self.show(k))
            t.bind("<Enter>", lambda e, k=key: self.paint_tab(k, hover=True))
            t.bind("<Leave>", lambda e, k=key: self.paint_tab(k))
            self.paint_tab(key)
        cur = tk.Frame(parent, bg=BG)
        cur.pack(fill="x", padx=int(20 * s), pady=(int(8 * s), 0))
        line = tk.Frame(cur, bg=BG)
        line.pack(anchor="w")
        self.slot_icon = tk.Canvas(line, width=int(20 * s), height=int(20 * s), bg=BG, highlightthickness=0)
        self.slot_icon.pack(side="left")
        tk.Label(line, text=_("Perfil atual:"), bg=BG, fg=FG, font=theme.font(13)).pack(side="left", padx=(int(4 * s), 0))
        self.slot_name = tk.Label(cur, text="", bg=BG, fg=FG, font=theme.font(13))
        self.slot_name.pack(anchor="w", padx=(int(24 * s), 0))
        self.profile_note = tk.Label(cur, bg=BG, fg=MUTED, font=theme.font(9), wraplength=int(SIDE_W * s), justify="left")
        self.profile_note.pack(anchor="w")
        return head

    def paint_tab(self, key, hover=False):
        """Tab bar item: icon and label, accent with an underline when it is the open page."""
        s, t = self.s, self.tiles[key]
        on = key == self.page
        color = ACCENT if on else FG if hover else theme.TAB_FG
        t.delete("all")
        self.icon(t, key, TAB_W / 2, 22, color)
        t.create_text(TAB_W / 2 * s, 49 * s, text=self.tab_titles[key], fill=color, font=theme.font(10))
        if on:
            t.create_line(14 * s, (TAB_H - 2) * s, (TAB_W - 14) * s, (TAB_H - 2) * s, fill=ACCENT, width=round(2 * s))

    # ------------------------------------------------------------ settings pages
    def two_columns(self, p, key):
        """Settings page body: the settings column on the left (returned), the controller on the right."""
        s = self.s
        col = ScrollColumn(p, int(SIDE_W * s), s)
        col.pack(side="left", fill="y", padx=(int(20 * s), 0), pady=(int(14 * s), int(10 * s)))
        col.pack_propagate(False)
        c = self.picture(p, PAGE_PICTURE[key], mode="leds" if key == "leds" else "view")
        c.pack(side="left", expand=True, anchor="n", pady=(int(10 * s), 0))
        self.page_canvas[key] = c
        return col.inner

    def _p_buttons(self, p):
        s = self.s
        views = tk.Frame(p, bg=BG)
        views.pack()
        self.map_canvas = self.picture(views, "front", mode="map", zoom=1.08, ox=CALLOUT_ROOM)
        self.map_canvas.pack()
        self.map_items = self.ctrl[self.map_canvas][0]
        self.map_back = self.picture(views, "back", mode="back", zoom=1.08, ox=CALLOUT_ROOM)
        self.page_canvas["buttons"] = self.map_canvas
        self.view_row = tk.Frame(p, bg=BG)
        self.view_btns = {}
        for key, text in (("front", _("Frente")), ("back", _("Verso"))):
            b = Pill(self.view_row, text, s, cmd=lambda k=key: self.map_view(k), fill=ACCENT_DEEP, fg=FG,
                     hover=TILE_HI, font=theme.font(11, "bold"), radius=2, padx=26, pady=5)
            b.pack(side="left", padx=int(20 * s))
            self.view_btns[key] = b
        if self.photo("back", 1.08):                 # the back view needs the official back render
            self.view_row.pack(pady=(int(8 * s), 0))
        self.map_view("front")
        bottom = tk.Frame(p, bg=BG)
        bottom.pack(fill="x", side="bottom", pady=(0, int(4 * s)))
        self.map_help = tk.Label(bottom, text=self.map_help_text(), bg=BG, fg=MUTED, font=theme.font(8))
        self.map_help.pack(side="left", padx=int(20 * s))
        self.button(bottom, _("Restaurar todos os botões"), self.reset_mapping).pack(side="right", padx=int(20 * s))

    def map_view(self, key):
        """Front or back view of the Buttons page."""
        for k, b in self.view_btns.items():
            b.set(fill=ACCENT_DEEP if k == key else "#282828", fg=FG if k == key else "#939393")
        front = key == "front"
        (self.map_back if front else self.map_canvas).pack_forget()
        (self.map_canvas if front else self.map_back).pack()
        self.page_canvas["buttons"] = self.map_canvas if front else self.map_back

    def _p_picker(self, parent):
        """Function picker of a button (the official app's full page of glyphs)."""
        s = self.s
        page = tk.Frame(parent, bg=BG)
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", padx=int(10 * s), pady=(int(8 * s), 0))
        self.back_link(top, _("Voltar"), lambda: self.show("buttons")).pack(side="left")
        self.map_title = tk.Label(page, bg=BG, fg=FG, font=theme.font(14))
        self.map_title.pack(pady=(int(10 * s), 0))
        self.map_sub = tk.Label(page, bg=BG, fg=MUTED, font=theme.font(10))
        self.map_sub.pack(pady=(0, int(20 * s)))
        self.map_choice = tk.StringVar()
        self.map_choice.trace_add("write", lambda *_: self.v["keys"][self.sel_btn].get() != self.map_choice.get()
                                  and self.v["keys"][self.sel_btn].set(self.map_choice.get()))
        self.map_chips = (tk.Frame(page, bg=BG), None)
        self.map_chips[0].pack(padx=int(150 * s))
        self.build_map_chips()
        return page

    def open_picker(self, name):
        self.select_button(name)
        self.show("picker")

    def build_map_chips(self):
        """The output functions the connected controller can assign (rebuilt when another model is read)."""
        holder, trace = self.map_chips
        if trace:
            self.map_choice.trace_remove("write", trace)
        for w in holder.winfo_children():
            w.destroy()
        self.map_chips = (holder, self.chips(holder, self.map_choice, [(k, self.glyph(k)) for k in
                                                                       KEY_NAMES_FOR[self.model.key]], 7,
                                             glyphs=True, after=lambda: self.show("buttons"))[1])

    def map_help_text(self):
        if "P3" not in self.model.buttons:                # no L4/R4: only the back paddles
            return _("Clique num botão do controle para escolher a função dele. P1/P2: botões traseiros · ★: estrela/turbo.")
        return _("Clique num botão do controle para escolher a função dele. "
                 "L4/R4: botões extras do ombro · PL/PR: botões traseiros · ★: estrela/turbo.")

    def _p_sticks(self, p):
        col = self.two_columns(p, "sticks")
        st = self.v["sticks"]
        for side, lbl in (("left", _("Analógico esquerdo")), ("right", _("Analógico direito"))):
            self.range_slider(col, lbl, st[f"{side}_start"], st[f"{side}_end"], 128)
        f = self.v["feat"]
        self.toggle_pair(col, _("Inverter eixo X"), f["invert_LS_X"], f["invert_RS_X"])
        self.toggle_pair(col, _("Inverter eixo Y"), f["invert_LS_Y"], f["invert_RS_Y"])
        self.toggle(col, _("Trocar analógicos esquerdo e direito"), f["swap_sticks"])
        self.toggle(col, _("Trocar D-pad e analógico esquerdo"), f["swap_LS_dpad"])
        for var in st.values():
            var.trace_add("write", lambda *_: self.stick_ranges(self.page_canvas["sticks"]))

    def _p_triggers(self, p):
        col = self.two_columns(p, "triggers")
        t = self.v["triggers"]
        for side, lbl in (("left", _("Gatilho LT")), ("right", _("Gatilho RT"))):
            self.range_slider(col, lbl, t[f"{side}_start"], t[f"{side}_end"], 255)
        self.toggle(col, _("Trocar LT e RT"), self.v["feat"]["swap_triggers"])

    def _p_rumble(self, p):
        col = self.two_columns(p, "rumble")
        self.slider(col, _("Vibração esquerda"), self.v["rumble_l"], 0, 5, ticks=True)
        self.slider(col, _("Vibração direita"), self.v["rumble_r"], 0, 5, ticks=True)
        c = self.xr_card = self.card(col, _("Vibração nos gatilhos"))       # hidden for pads without it
        self.toggle(c, _("Ativar"), self.v["feat"]["trigger_rumble"])
        xr = self.v["xr"]
        for side in ("left", "right"):
            self.range_slider(c, "LT" if side == "left" else "RT", xr[f"{side}_start"], xr[f"{side}_end"], 100,
                              fmt=str, start_max=91, end_min=9)

    def _p_gyro(self, p):
        s = self.s
        col = self.two_columns(p, "gyro")
        c = self.panel(col)
        tk.Label(c, text=_("Mapear o sensor de movimento para:"), bg=theme.PANEL, fg=MUTED, font=theme.font(10)).pack(anchor="w")
        opts = dict(fill=BG, font=theme.font(10), radius=2, padx=12, pady=6)
        Select(c, self.v["gyro_type"], [(0, _("Desligado")), (1, _("Analógico direito")), (2, _("Analógico esquerdo"))],
               s, **opts).pack(anchor="w", fill="x", pady=(int(6 * s), int(14 * s)))
        tk.Label(c, text=_("Ativação"), bg=theme.PANEL, fg=MUTED, font=theme.font(10)).pack(anchor="w")
        Select(c, self.v["gyro_mode"], [(1, _("Segurar o botão")), (2, _("Apertar liga/desliga"))], s,
               **opts).pack(anchor="w", fill="x", pady=(int(6 * s), int(14 * s)))
        tk.Label(c, text=_("Botão de ativação"), bg=theme.PANEL, fg=MUTED, font=theme.font(10)).pack(anchor="w")
        Select(c, self.v["gyro_key"], [(k, k) for k in GYRO_KEYS], s, **opts).pack(anchor="w", fill="x",
                                                                                     pady=(int(6 * s), int(14 * s)))
        self.slider(c, _("Sensibilidade"), self.v["gyro_sens"], 1, 10)
        self.slider(c, _("Compensação de zona morta"), self.v["gyro_dead"], 0, 100, lambda v: f"{v}%")

    def _p_leds(self, p):
        s = self.s
        right = self.two_columns(p, "leds")
        c = self.panel(right)
        tabs = tk.Frame(c, bg=theme.PANEL)
        tabs.pack(fill="x", pady=(0, int(10 * s)))
        self.theme_tabs = {}
        for value, name in THEME_NAMES.items():
            t = tk.Canvas(tabs, height=int(34 * s), width=int(72 * s), bg=theme.PANEL, highlightthickness=0,
                          cursor="hand2")
            t.pack(side="left", expand=True, fill="x")
            t.bind("<Button-1>", lambda e, v=value: self.v["theme"].set(v))
            t.bind("<Configure>", lambda e: self.paint_theme_tabs())
            self.theme_tabs[value] = (t, _(name))
        self.v["theme"].trace_add("write", lambda *_: (self.paint_theme_tabs(), self.apply_theme()))
        grid = tk.Frame(c, bg=theme.PANEL)
        grid.pack(fill="x")
        self.target_labels = {}
        for i, (key, label, _t) in enumerate(LED_TARGETS):
            cell = Pill(grid, _(label), s, cmd=lambda k=key: self.pick_color(k), fill=TILE_HI, hover=LINE,
                        font=theme.font(9), radius=4, padx=8, pady=5, dot=True)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=int(2 * s), pady=int(2 * s))
            self.swatches[key] = (cell, "dot")
            self.target_labels[key] = cell
        for col in range(2):
            grid.columnconfigure(col, weight=1, uniform="targets")
        self.target_title = tk.Label(c, bg=theme.PANEL, fg=MUTED, font=theme.font(10))
        self.target_title.pack(anchor="w", pady=(int(8 * s), int(6 * s)))
        self.picker = ColorPicker(c, s * .9, self.on_pick)
        self.picker.pack(anchor="w")
        self.slider(c, _("Velocidade da roda"), self.v["hot_speed"], 1, 15)
        tk.Label(right, text=_("Clique num LED do controle para pintar só ele."), bg=BG, fg=MUTED,
                 font=theme.font(8)).pack(anchor="w", pady=(int(8 * s), 0))

    def paint_theme_tabs(self):
        """LED theme tabs: the active one in accent with an underline (the official Default/Custom tabs)."""
        s = self.s
        for value, (t, name) in self.theme_tabs.items():
            on = str(self.v["theme"].get()) == str(value)
            w = t.winfo_width() if t.winfo_width() > 1 else int(t["width"])
            t.delete("all")
            t.create_text(w / 2, 15 * s, text=name, fill=ACCENT if on else SUBTLE, font=theme.font(10))
            if on:
                t.create_line(6 * s, 32 * s, w - 6 * s, 32 * s, fill=ACCENT, width=round(2 * s))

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
            page.pack_forget()
        if name in self.tiles:
            self.settings.pack(fill="both", expand=True)
        else:
            self.settings.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.page = name
        for key in self.tiles:
            self.paint_tab(key)
        if name == "profiles":
            self.paint_slots()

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
        s, act = self.s, self.active_slot
        self.slot_name.configure(text=self.v["name"].get() or _("Perfil {}").format(self.slot + 1))
        self.slot_icon.delete("all")
        rounded(self.slot_icon, 1, 1, 19 * s, 19 * s, 3 * s, fill=ACCENT_DEEP if self.slot == act else theme.ROW_FG,
                outline="")
        for k in range(3):
            self.slot_icon.create_oval(8 * s, (4 + 5 * k) * s, 12 * s, (8 + 5 * k) * s, outline="",
                                       fill=FG if k == self.slot else "#5f5f5f")
        self.paint_slots()
        self.home_sub.configure(text="" if act is None else
                                _("Perfil ativo no controle: {}").format(_("padrão") if act not in (0, 1, 2) else act + 1))
        if self.doc is None or act is None or act == self.slot:
            self.banner.pack_forget()
            return
        where = _("no perfil padrão (sem perfil custom)") if act not in (0, 1, 2) else _("no Perfil {}").format(act + 1)
        self.banner_text.configure(text=_("O controle está {}. As mudanças do Perfil {} são salvas, "
                                          "mas só aparecem quando você ativa esse perfil no botão de perfil do controle.")
                                 .format(where, self.slot + 1))
        if act in (0, 1, 2):
            self.banner_btn.pack(side="right", padx=(int(10 * self.s), 0))
        else:
            self.banner_btn.pack_forget()
        self.banner.pack(fill="x", padx=int(24 * self.s), pady=(int(10 * self.s), 0), after=self.banner_anchor)
