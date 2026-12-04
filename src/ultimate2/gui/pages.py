"""Mixin: layout helpers (sections, sliders, chips…), the home page, the settings header with its tab bar, the
section pages and navigation — laid out like the official 8BitDo Ultimate Software V2 (see DESIGN.md)."""
import tkinter as tk

from . import i18n, theme
from .catalog import GYRO_KEYS, KEY_NAMES_FOR, LED_TARGETS, SECTIONS
from .drawing import rounded
from .geometry import CALLOUT_ROOM, HEIGHT, WIDTH
from .i18n import LANGS, _
from .theme import ACCENT, ACCENT_DEEP, BG, FG, LINE, MUTED, SKINS, SUBTLE, THEME_NAMES, TILE, TILE_HI
from .widgets import ColorPicker, Pill, ScrollColumn, Select, Slider, Toggle, field

TAB_W, TAB_H = 86, 74            # tab bar item
SIDE_W = 430                     # settings column of the section pages
PAGE_ZOOM = 1.05                 # controller picture of the section pages
# official render shown on each section page (see official.PICTURES)
PAGE_PICTURE = {"sticks": "sticks", "triggers": "triggers", "rumble": "rumble", "gyro": "front", "leds": "leds",
                "profile": "back"}


class Pages:
    """Builds the widgets bound to ``self.v`` (see :class:`ultimate2.gui.app.App`)."""

    # ------------------------------------------------------------ helpers
    def button(self, parent, text, cmd, primary=False):
        return Pill(parent, text, self.s, cmd=cmd, fill=ACCENT_DEEP if primary else TILE_HI, fg=FG,
                    hover="#33799b" if primary else LINE, font=theme.font(10, "bold" if primary else "normal"),
                    radius=8, padx=18, pady=8)

    def card(self, parent, title=None, side=None):
        """Section of a settings column: an optional title and the frame to fill (flat, like the official app)."""
        s = self.s
        f = tk.Frame(parent, bg=parent["bg"])
        if side:
            f.pack(side=side, fill="both", expand=True, padx=(0, int(18 * s)))
        else:
            f.pack(fill="x", pady=(int(6 * s), int(14 * s)))
        if title:
            tk.Label(f, text=title, bg=f["bg"], fg=SUBTLE, font=theme.font(12, "bold")).pack(anchor="w", pady=(0, int(6 * s)))
        return f

    @staticmethod
    def row(parent):
        r = tk.Frame(parent, bg=parent["bg"])
        r.pack(fill="x")
        return r

    def slider(self, parent, label, var, lo, hi, fmt=str):
        """Label and value box on one line, the slider under them."""
        s, bg = self.s, parent["bg"]
        r = tk.Frame(parent, bg=bg)
        r.pack(fill="x", pady=int(5 * s))
        top = tk.Frame(r, bg=bg)
        top.pack(fill="x")
        tk.Label(top, text=label, bg=bg, fg=MUTED, font=theme.font(10)).pack(side="left")
        val = tk.Label(top, bg=TILE, fg=FG, font=theme.font(9), width=5, pady=int(2 * s))       # value box
        val.pack(side="right")
        Slider(r, var, lo, hi, s).pack(fill="x", pady=(int(4 * s), 0))
        var.trace_add("write", lambda *_: val.configure(text=fmt(var.get())))

    def toggle(self, parent, label, var):
        r = tk.Frame(parent, bg=parent["bg"])
        r.pack(fill="x", pady=int(6 * self.s))
        tk.Label(r, text=label, bg=parent["bg"], fg=MUTED, font=theme.font(11)).pack(side="left")
        Toggle(r, var, self.s).pack(side="right")

    def chips(self, parent, var, options, cols):
        """Grid of selectable chips bound to a variable (options: list of ``(value, label)``); returns ``(grid, trace)``
        so a grid can be rebuilt."""
        s = self.s
        grid = tk.Frame(parent, bg=parent["bg"])
        grid.pack(fill="x", pady=int(4 * s))
        labels = []
        for i, (value, text) in enumerate(options):
            c = Pill(grid, text, s, cmd=lambda v=value: var.set(v), fill=TILE, hover=TILE_HI, font=theme.font(9),
                     radius=6, padx=8, pady=6)
            c.grid(row=i // cols, column=i % cols, sticky="ew", padx=int(3 * s), pady=int(3 * s))
            labels.append((value, c))
        for col in range(cols):
            grid.columnconfigure(col, weight=1, uniform="chips")

        def paint(*_):
            for value, c in labels:
                on = str(var.get()) == str(value)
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

    def big_button(self, parent, text, icon, cmd, primary=False):
        """Large home button with a line icon, like the official app's device page buttons."""
        s = self.s
        w, h = 196, 64
        fill = ACCENT_DEEP if primary else TILE_HI
        c = tk.Canvas(parent, width=int(w * s), height=int(h * s), bg=BG, highlightthickness=0, cursor="hand2")
        rounded(c, 1, 1, (w - 1) * s, (h - 1) * s, 12 * s, fill=fill, outline="", tags="bg",
                disabledfill=theme.DISABLED_FILL, disabledoutline=LINE, disableddash=(3, 3))
        self.icon(c, icon, 38, h / 2)
        c.create_text(66 * s, h / 2 * s, text=text, anchor="w", fill=FG, disabledfill=MUTED, font=theme.font(11, "bold"))
        hover = "#33799b" if primary else LINE
        c.bind("<Button-1>", lambda e: c["state"] != "disabled" and cmd())
        c.bind("<Enter>", lambda e: c["state"] != "disabled" and c.itemconfigure("bg", fill=hover))
        c.bind("<Leave>", lambda e: c.itemconfigure("bg", fill=fill))
        return c

    # ------------------------------------------------------------ home
    def _p_home(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        self.home_title = tk.Label(page, text="Ultimate 2 Wireless", bg=BG, fg=SUBTLE, font=theme.font(16))
        self.home_title.pack(pady=(int(18 * s), 0))
        self.home_sub = tk.Label(page, text="", bg=BG, fg=MUTED, font=theme.font(10))
        self.home_sub.pack(pady=(int(2 * s), 0))
        self.pill = tk.Canvas(page, height=int(22 * s), bg=BG, highlightthickness=0)      # connection badge
        self.pill.pack(pady=int(6 * s))
        self.set_connected(False)
        self.home_canvas = self.picture(page, "home", mode="home", zoom=1.08)
        self.home_canvas.pack()
        self.home_items = self.ctrl[self.home_canvas][0]
        self.page_canvas["home"] = self.home_canvas
        tk.Label(page, text=_("Aperte os botões do controle: eles acendem aqui."), bg=BG, fg=MUTED,
                 font=theme.font(8)).pack(pady=(int(4 * s), 0))
        row = tk.Frame(page, bg=BG)
        row.pack(pady=(int(14 * s), int(6 * s)))
        self.home_buttons = [self.big_button(row, _("Personalizar"), "settings", lambda: self.show("buttons"), True),
                             self.big_button(row, _("Perfil"), "profile", lambda: self.show("profile"))]
        for b in self.home_buttons:
            b.pack(side="left", padx=int(10 * s))
        return page

    # ------------------------------------------------------------ settings header
    def _settings_head(self, parent):
        """Back square, profile slots and the tab bar shared by every section page."""
        s = self.s
        head = tk.Frame(parent, bg=BG)
        head.pack(fill="x", padx=int(24 * s), pady=(int(14 * s), int(4 * s)))
        back = tk.Canvas(head, width=int(66 * s), height=int(66 * s), bg=BG, highlightthickness=0, cursor="hand2")
        back.pack(side="left", anchor="n")
        rounded(back, 1, 1, 65 * s, 65 * s, 10 * s, fill=TILE, outline="", tags="bg")
        back.create_line(36 * s, 15 * s, 28 * s, 24 * s, 36 * s, 33 * s, fill=FG, width=max(2, round(2.2 * s)),
                         capstyle="round", joinstyle="round")
        back.create_text(33 * s, 49 * s, text=_("Voltar"), fill=SUBTLE, font=theme.font(9))
        back.bind("<Button-1>", lambda e: self.show("home"))
        back.bind("<Enter>", lambda e: back.itemconfigure("bg", fill=TILE_HI))
        back.bind("<Leave>", lambda e: back.itemconfigure("bg", fill=TILE))
        self.back_btn = back
        prof = tk.Frame(head, bg=BG)
        prof.pack(side="left", anchor="n", padx=(int(14 * s), 0))
        tk.Label(prof, text=_("Perfil"), bg=BG, fg=MUTED, font=theme.font(8)).pack(anchor="w")
        slots = tk.Frame(prof, bg=BG)
        slots.pack(anchor="w", pady=int(2 * s))
        self.slot_btns = []
        for i in range(3):
            b = Pill(slots, f"P{i + 1}  ●", s, cmd=lambda i=i: self.select_slot(i), fill=TILE, fg=SUBTLE, hover=TILE_HI,
                     font=theme.font(9, "bold"), radius=6, padx=8, pady=4)
            b.pack(side="left", padx=(0, int(4 * s)))
            self.slot_btns.append(b)
        self.slot_name = tk.Label(prof, text="", bg=BG, fg=SUBTLE, font=theme.font(9))
        self.slot_name.pack(anchor="w")
        bar = tk.Frame(head, bg=BG)
        bar.pack(side="left", expand=True)
        self.tiles, self.tab_titles = {}, {}
        for title, key in SECTIONS:
            t = tk.Canvas(bar, width=int(TAB_W * s), height=int(TAB_H * s), bg=BG, highlightthickness=0, cursor="hand2")
            t.pack(side="left")
            self.tiles[key] = t
            t.bind("<Button-1>", lambda e, k=key: self.show(k))
            t.bind("<Enter>", lambda e, k=key: self.paint_tab(k, hover=True))
            t.bind("<Leave>", lambda e, k=key: self.paint_tab(k))
            self.tab_titles[key] = _(title)
            self.paint_tab(key)
        return head

    def paint_tab(self, key, hover=False):
        """Tab bar item: line icon and label, accent with an underline when it is the open page."""
        s, t = self.s, self.tiles[key]
        on = key == self.page
        color = ACCENT if on else FG if hover else SUBTLE
        t.delete("all")
        self.icon(t, key, TAB_W / 2, 26, color)
        t.create_text(TAB_W / 2 * s, 56 * s, text=self.tab_titles[key], fill=color, disabledfill=MUTED,
                      font=theme.font(10))
        if on:
            t.create_line(16 * s, (TAB_H - 2) * s, (TAB_W - 16) * s, (TAB_H - 2) * s, fill=ACCENT, width=round(2 * s))

    # ------------------------------------------------------------ section pages
    def two_columns(self, p, key):
        """Section page body: controller picture on the left, settings column on the right (returned)."""
        s = self.s
        left = tk.Frame(p, bg=BG)
        left.pack(side="left", fill="y", padx=(0, int(20 * s)))
        c = self.picture(left, PAGE_PICTURE[key])
        c.pack(pady=(int(18 * s), int(8 * s)))
        self.page_canvas[key] = c
        right = ScrollColumn(p, int(SIDE_W * s), s)
        right.pack(side="left", fill="y", pady=(int(10 * s), 0))
        right.pack_propagate(False)
        return left, right.inner

    def _p_buttons(self, p):
        s = self.s
        self.map_canvas = self.picture(p, "front", mode="map", zoom=.9, ox=CALLOUT_ROOM)
        self.map_canvas.pack(pady=(int(6 * s), 0))
        self.map_items = self.ctrl[self.map_canvas][0]
        self.page_canvas["buttons"] = self.map_canvas
        below = ScrollColumn(p, int(1000 * s), s)        # scrolls when the window is short
        below.pack(fill="both", expand=True)
        self.map_help = tk.Label(below.inner, text=self.map_help_text(), bg=BG, fg=MUTED, font=theme.font(8),
                                 justify="center")
        self.map_help.pack(pady=(int(2 * s), int(6 * s)))
        right = tk.Frame(below.inner, bg=BG)
        right.pack(fill="x", padx=int(24 * s))
        top = tk.Frame(right, bg=BG)
        top.pack(fill="x")
        self.map_title = tk.Label(top, bg=BG, fg=FG, font=theme.font(13, "bold"))
        self.map_title.pack(side="left")
        self.map_sub = tk.Label(top, bg=BG, fg=MUTED, font=theme.font(10))
        self.map_sub.pack(side="left", padx=int(12 * s))
        self.button(top, _("Restaurar todos os botões"), self.reset_mapping).pack(side="right")
        self.map_choice = tk.StringVar()
        self.map_choice.trace_add("write", lambda *_: self.v["keys"][self.sel_btn].get() != self.map_choice.get()
                                  and self.v["keys"][self.sel_btn].set(self.map_choice.get()))
        self.map_chips = (tk.Frame(right, bg=BG), None)
        self.map_chips[0].pack(fill="x", pady=(int(6 * s), 0))
        self.build_map_chips()

    def build_map_chips(self):
        """The output functions the connected controller can assign (rebuilt when another model is read)."""
        holder, trace = self.map_chips
        if trace:
            self.map_choice.trace_remove("write", trace)
        for w in holder.winfo_children():
            w.destroy()
        self.map_chips = (holder, self.chips(holder, self.map_choice, [(k, self.display.get(k, k)) for k in
                                                                       KEY_NAMES_FOR[self.model.key]], 9)[1])

    def map_help_text(self):
        if "P3" not in self.model.buttons:                # no L4/R4: only the back paddles
            return _("Clique num botão do controle para escolher a função dele. P1/P2: botões traseiros · ★: estrela/turbo.")
        return _("Clique num botão do controle para escolher a função dele. "
                 "L4/R4: botões extras do ombro · PL/PR: botões traseiros · ★: estrela/turbo.")

    def _p_sticks(self, p):
        pct = lambda v: f"{v * 100 // 128}%"
        _left, col = self.two_columns(p, "sticks")
        for side, lbl in (("left", _("Analógico esquerdo")), ("right", _("Analógico direito"))):
            c = self.card(col, lbl)
            self.slider(c, _("Zona morta interna"), self.v["sticks"][f"{side}_start"], 0, 128, pct)
            self.slider(c, _("Alcance externo"), self.v["sticks"][f"{side}_end"], 0, 128, pct)
        c = self.card(col, _("Opções"))
        for f, t in (("invert_LS_X", _("Inverter eixo X esquerdo")), ("invert_LS_Y", _("Inverter eixo Y esquerdo")),
                     ("invert_RS_X", _("Inverter eixo X direito")), ("invert_RS_Y", _("Inverter eixo Y direito")),
                     ("swap_sticks", _("Trocar analógicos esquerdo/direito")),
                     ("swap_LS_dpad", _("Trocar analógico esquerdo com D-pad"))):
            self.toggle(c, t, self.v["feat"][f])

    def _p_triggers(self, p):
        pct = lambda v: f"{v * 100 // 255}%"
        _left, col = self.two_columns(p, "triggers")
        for side, lbl in (("left", _("Gatilho LT")), ("right", _("Gatilho RT"))):
            c = self.card(col, lbl)
            self.slider(c, _("Início (zona morta)"), self.v["triggers"][f"{side}_start"], 0, 255, pct)
            self.slider(c, _("Fim (pressão total)"), self.v["triggers"][f"{side}_end"], 0, 255, pct)
        c = self.card(col, _("Opções"))
        self.toggle(c, _("Trocar LT/RT"), self.v["feat"]["swap_triggers"])

    def _p_rumble(self, p):
        pc = lambda v: f"{v}%"
        _left, col = self.two_columns(p, "rumble")
        c = self.card(col, _("Motores"))
        self.slider(c, _("Motor esquerdo"), self.v["rumble_l"], 0, 5, lambda v: f"{v * 20}%")
        self.slider(c, _("Motor direito"), self.v["rumble_r"], 0, 5, lambda v: f"{v * 20}%")
        c = self.card(col, _("Vibração nos gatilhos"))
        self.xr_card = c                                 # hidden for controllers without trigger rumble
        self.toggle(c, _("Ativar"), self.v["feat"]["trigger_rumble"])
        grid = tk.Frame(c, bg=BG)
        grid.pack(fill="x")
        for i, (key, lbl, lo, hi) in enumerate((("left_start", _("LT início"), 1, 91), ("left_end", _("LT fim"), 9, 100),
                                                ("right_start", _("RT início"), 1, 91), ("right_end", _("RT fim"), 9, 100))):
            cell = tk.Frame(grid, bg=BG)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, int(10 * self.s)) if i % 2 == 0 else 0)
            self.slider(cell, lbl, self.v["xr"][key], lo, hi, pc)
        grid.columnconfigure(0, weight=1, uniform="xr")
        grid.columnconfigure(1, weight=1, uniform="xr")

    def _p_gyro(self, p):
        _left, col = self.two_columns(p, "gyro")
        c = self.card(col, _("Giroscópio (6 eixos)"))
        self.chips(c, self.v["gyro_type"], [(0, _("Desligado")), (1, _("→ Analógico direito")), (2, _("→ Analógico esquerdo"))], 3)
        c = self.card(col, _("Ativação"))
        self.chips(c, self.v["gyro_mode"], [(1, _("Segurar o botão")), (2, _("Apertar liga/desliga"))], 2)
        tk.Label(c, text=_("Botão de ativação"), bg=BG, fg=MUTED, font=theme.font(10)).pack(anchor="w", pady=(int(6 * self.s), 0))
        self.chips(c, self.v["gyro_key"], [(k, k) for k in GYRO_KEYS], 6)
        c = self.card(col, _("Ajustes"))
        self.slider(c, _("Sensibilidade"), self.v["gyro_sens"], 1, 10)
        self.slider(c, _("Compensação de zona morta"), self.v["gyro_dead"], 0, 100, lambda v: f"{v}%")

    def _p_leds(self, p):
        s = self.s
        left = tk.Frame(p, bg=BG)
        left.pack(side="left", fill="y", padx=(0, int(20 * s)))
        cv = self.picture(left, "leds", mode="leds")
        cv.pack(pady=(int(18 * s), int(8 * s)))
        self.page_canvas["leds"] = cv
        tk.Label(left, text=_("Prévia ao vivo dos anéis de LED.\nClique num LED do desenho para pintar só ele."),
                 bg=BG, fg=MUTED, font=theme.font(9), justify="left").pack(anchor="w")
        column = ScrollColumn(p, int(SIDE_W * s), s)
        column.pack(side="left", fill="y", pady=(int(10 * s), 0))
        column.pack_propagate(False)
        right = column.inner
        c = self.card(right, _("Tema ativo no controle"))
        self.chips(c, self.v["theme"], [(k, _(n)) for k, n in THEME_NAMES.items()], 4)
        self.v["theme"].trace_add("write", lambda *_: self.apply_theme())
        c = self.card(right, _("Cor"))
        grid = tk.Frame(c, bg=BG)
        grid.pack(fill="x")
        self.target_labels = {}
        for i, (key, label, _t) in enumerate(LED_TARGETS):
            cell = Pill(grid, _(label), s, cmd=lambda k=key: self.pick_color(k), fill=TILE, hover=TILE_HI,
                        font=theme.font(9), radius=6, padx=8, pady=6, dot=True)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=int(3 * s), pady=int(3 * s))
            self.swatches[key] = (cell, "dot")
            self.target_labels[key] = cell
        for col in range(2):
            grid.columnconfigure(col, weight=1, uniform="targets")
        self.target_title = tk.Label(c, bg=BG, fg=MUTED, font=theme.font(10))
        self.target_title.pack(anchor="w", pady=(int(8 * s), int(6 * s)))
        self.picker = ColorPicker(c, s, self.on_pick)
        self.picker.pack(anchor="w")
        self.slider(c, _("Velocidade da roda"), self.v["hot_speed"], 1, 15)

    def _p_profile(self, p):
        s = self.s
        _left, col = self.two_columns(p, "profile")
        c = self.card(col, _("Perfil selecionado"))
        r = self.row(c)
        tk.Label(r, text=_("Nome"), bg=BG, fg=MUTED, font=theme.font(10)).pack(side="left", padx=(0, int(10 * s)))
        field(r, self.v["name"], 20, theme.font(10), s).master.pack(side="left")
        self.toggle(c, _("Perfil custom ativo neste slot"), self.v["enabled"])
        self.profile_note = tk.Label(c, bg=BG, fg=MUTED, font=theme.font(9), wraplength=int((SIDE_W - 10) * s),
                                     justify="left")
        self.profile_note.pack(anchor="w", pady=(int(4 * s), 0))
        self.button(c, _("Restaurar padrões deste perfil"), self.reset_slot).pack(anchor="w", pady=(int(8 * s), 0))
        c = self.card(col, _("Backup"))
        r = self.row(c)
        self.backup_buttons = []
        for text, cmd in ((_("Backup"), self.backup), (_("Restaurar backup"), self.restore)):
            b = self.button(r, text, cmd)
            b.pack(side="left", padx=(0, int(8 * s)))
            self.backup_buttons.append(b)
        c = self.card(col, _("Controle"))
        self.info_label = tk.Label(c, bg=BG, fg=MUTED, font=theme.font(9), justify="left")
        self.info_label.pack(anchor="w")
        self.skin_row = tk.Frame(c, bg=BG)
        if not self.pictures:                       # the drawing's colours: only without the official renders
            self.skin_row.pack(fill="x", pady=(int(8 * s), 0))
        tk.Label(self.skin_row, text=_("Cor do desenho"), bg=BG, fg=MUTED, font=theme.font(9)).pack(side="left")
        self.skin_var = tk.StringVar(value=self.skin_pref)
        Select(self.skin_row, self.skin_var, [(k, _(v["name"])) for k, v in SKINS.items()] +
               [("auto", _("Automática (pela edição)"))], s, fill=TILE_HI).pack(side="left", padx=int(8 * s))
        self.skin_var.trace_add("write", lambda *_a: self.set_skin_pref(self.skin_var.get()))
        c = self.card(col, _("Idioma da interface"))
        self.lang_var = tk.StringVar(value=i18n.LANG)
        self.chips(c, self.lang_var, list(LANGS.items()), 3)
        self.lang_var.trace_add("write", lambda *_a: self.set_lang(self.lang_var.get()))

    # ------------------------------------------------------------ navigation
    def set_preview_only(self, on):
        self.preview_only = on
        self.preview_tip.hide()
        for button in self.home_buttons:            # the settings pages are out of reach while it is on
            button.configure(state="disabled" if on else "normal", cursor="" if on else "hand2")
        if on and self.page != "home":
            self.show("home")

    def show(self, name):
        if self.preview_only and name != "home":
            return
        for page in self.pages.values():
            page.pack_forget()
        if name == "home":
            self.settings.pack_forget()
            self.pages["home"].pack(fill="both", expand=True)
        else:
            self.settings.pack(fill="both", expand=True)
            self.pages[name].pack(fill="both", expand=True, padx=int(24 * self.s))
        self.page = name
        for key in self.tiles:
            self.paint_tab(key)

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
        """Profile chips (● = active on the controller) and the 'not active' banner."""
        for j, b in enumerate(self.slot_btns):
            b.set(text=f"P{j + 1}" + ("  ●" if j == self.active_slot else ""),
                  fill=ACCENT_DEEP if j == self.slot else TILE, fg=FG if j == self.slot else SUBTLE)
        self.slot_name.configure(text=self.v["name"].get() or _("Perfil {}").format(self.slot + 1))
        act = self.active_slot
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
