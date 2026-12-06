"""Mixin: the Macros tab, laid out like the official app's (measured on its screens; see DESIGN.md).

The tab shows the controller with the Mapping page's labels, 128 px further right; a click on a button lists the
macro library (this computer's macros, :mod:`ultimate2.gui.macro_book`) beside it, where a macro is activated on that
button (written to the controller), renamed, copied or deleted. Clicking a macro opens its editor: the play mode, the
row of press and release events with the time between them, recording from the controller, Clear and Save. A name page
asks for new names; dialogs over the dimmed window confirm deletions and report the four-macro limit and failed saves.
"""
import copy
import math
import time
import tkinter as tk

from .. import config, macros
from . import macro_book as book, theme
from .drawing import rounded, smooth_image
from .geometry import CALLOUT_ROOM
from .i18n import _
from .theme import ACCENT, ACCENT_DEEP, BG, FG, MUTED, SUBTLE, TILE, TILE_HI
from .widgets import Pill, Popup

MACRO_DX = 128                   # the Macros tab's controller sits this much right of the Mapping page's
NO_MACRO = ("Home", "Star")      # buttons the official tab does not bind a macro to
ROW = 44                         # library row pitch
ROW_STEP, PER_ROW = 95, 14      # editor row: line pitch, items per line
RECORD_MS = 10                   # how often a recording samples the controller
MACRO_TITLES = {"LB": "L", "RB": "R", "LT": "L2", "RT": "R2", "Select": "SELECT", "Start": "START"}   # official
MODES = (("single", "Uma vez", "once"), ("repeated", "Repetida", "infinite"), ("multiple", "Várias vezes", "edittime"))
CHIP_NAMES = {"A": "a", "B": "b", "X": "x", "Y": "y", "LB": "l", "RB": "r", "LT": "l2", "RT": "r2", "L3": "l3",
              "R3": "r3", "Select": "select", "Start": "start", "Up": "up", "Down": "down", "Left": "left",
              "Right": "right"}
STICK_ARROWS = {"Up": "↑", "UpRight": "↗", "Right": "→", "RightDown": "↘", "Down": "↓", "DownLeft": "↙",
                "Left": "←", "LeftUp": "↖"}


class MacroPages:
    """Builds the Macros tab, its name page and its editor (see :class:`ultimate2.gui.app.App`)."""

    # ------------------------------------------------------------ tab
    def _p_macros(self, p):
        s = self.s
        top = 170                                   # the settings page starts at PAGE_TOP
        self.macro_key = None
        self.macro_hint = tk.Frame(p, bg=BG, width=int(240 * s), height=int(50 * s))
        self.text(self.macro_hint, _("Clique no botão"), 0, 12, 20, FG)
        self.text(self.macro_hint, _("para configurar"), 0, 35, 20, FG)
        self.macro_side = tk.Frame(p, bg=BG, width=int(240 * s), height=int(460 * s))
        self.macro_title = self.text(self.macro_side, "", -2, 207 - 200, 22, FG)
        new = Pill(self.macro_side, _("Criar nova macro"), s, cmd=lambda: self.macro_name_page("new"), fill=TILE_HI,
                   fg=MUTED, hover=theme.LINE, hover_fg=FG, font=theme.px(12))
        new.configure(width=int(222 * s), height=int(36 * s))
        self.put(new, 0, 232 - 200)
        self.macro_list = tk.Canvas(self.macro_side, bg=BG, highlightthickness=0, width=int(222 * s),
                                    height=int(ROW * 9 * s))
        self.put(self.macro_list, 0, 276 - 200)
        self.macro_list.bind("<MouseWheel>", lambda e: self.macro_list.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        for b in (4, 5):
            self.macro_list.bind(f"<Button-{b}>", lambda e, d=b: self.macro_list.yview_scroll(-1 if d == 4 else 1,
                                                                                             "units"))
        self.put(self.macro_hint, 46, 211 - top)
        self.macro_canvas = self.picture_at(p, "front", "macro", 1.09, 300 + MACRO_DX, 226, top, CALLOUT_ROOM)
        self.macro_back = self.picture_at(p, "back", "macroback", 1.09, 300 + MACRO_DX, 227, top, CALLOUT_ROOM)
        self.macro_places = {c: {k: c.place_info()[k] for k in ("x", "y")} for c in (self.macro_canvas, self.macro_back)}
        self.macro_view_btns = {}
        row = tk.Frame(p, bg=BG, width=int(240 * s), height=int(34 * s))
        for key, label, x in (("front", _("Frente"), 0), ("back", _("Verso"), 139)):
            b = tk.Canvas(row, width=int(97 * s), height=int(33 * s), bg=BG, highlightthickness=0, cursor="hand2")
            b.bind("<Button-1>", lambda e, k=key: self.macro_view(k))
            self.hover_view(b, self.macro_view_btns)
            self.put(b, x, 0)
            self.macro_view_btns[key] = (b, label)
        if self.photo("back", 1.09):
            self.put(row, 422 + MACRO_DX + 1, 599 - top)
        self.macro_view("front")

    def macro_view(self, key):
        """Front or back view of the Macros tab (the Mapping page's buttons)."""
        self.paint_view_buttons(self.macro_view_btns, key)
        shown, hidden = (self.macro_canvas, self.macro_back) if key == "front" else (self.macro_back, self.macro_canvas)
        hidden.place_forget()
        shown.place(**self.macro_places[shown])
        self.page_canvas["macros"] = shown

    def macro_key_clicked(self, key):
        """A button of the tab was clicked: list the library for it (Home and Star take no macro)."""
        if key in NO_MACRO or key not in self.buttons:
            return
        self.flash(key)
        self.macro_key = key
        self.macro_hint.place_forget()
        self.put(self.macro_side, 48, 200 - 170)
        self.macro_title.configure(text=MACRO_TITLES.get(key) or self.display.get(key, key))
        self.paint_macro_list()
        self.paint_labels()

    def macro_used(self):
        """``{button: (record, name)}`` of the open profile, and the M1... number of each macro."""
        if self.doc is None or not self.model.macro_steps:       # the others keep their macros in the record
            return {}, {}
        return book.assignments(self.doc, self.slot), book.numbers(self.doc, self.slot)

    def paint_macro_list(self):
        """The library, the selected button's macro first (accent, underlined), each row with its ••• menu."""
        c, s = self.macro_list, self.s
        c.delete("all")
        used, _numbers = self.macro_used()
        mine = used.get(self.macro_key, (None, None))[1]
        names = book.names()
        names.sort(key=lambda n: n != mine)
        for i, name in enumerate(names):
            y = (ROW * i + 22) * s
            on = name == mine
            t = c.create_text(11 * s, y - s, text=name, anchor="w", fill=ACCENT if on else theme.GLYPH,
                              font=theme.px(14))
            c.create_line(0, y + 17 * s, 176 * s, y + 17 * s, fill=ACCENT if on else TILE_HI, width=max(1, round(s)))
            c.create_line(182 * s, y + 17 * s, 218 * s, y + 17 * s, fill=TILE_HI, width=max(1, round(s)))
            c.itemconfigure(t, tags=f"row{i}")
            c.create_rectangle(0, y - 20 * s, 175 * s, y + 17 * s, fill="", outline="", tags=f"row{i}")
            c.tag_bind(f"row{i}", "<Button-1>", lambda e, n=name: self.open_macro(n))
            c.create_rectangle(182 * s, y - 20 * s, 218 * s, y + 17 * s, fill="", outline="", tags=f"dots{i}")
            dots = self.macro_dots(c, 199.5 * s, y - .5 * s, f"dots{i}")
            c.tag_bind(f"dots{i}", "<Button-1>", lambda e, i=i, n=name: self.macro_menu(i, n, on=n == mine))
            for seq, lit in (("<Enter>", True), ("<Leave>", False)):
                c.tag_bind(f"row{i}", seq, lambda e, t=t, y=y, on=on, lit=lit: self.light_row(t, y, on, lit))
                c.tag_bind(f"dots{i}", seq, lambda e, d=dots, lit=lit: self.light_dots(d, lit))
        c.configure(scrollregion=(0, 0, 222 * s, max(ROW * len(names), 1) * s))

    def light_row(self, text, y, mine, on):
        """A library row under the pointer: brighter (a grey box behind its name, the name white), the hand cursor."""
        c, s = self.macro_list, self.s
        c.delete("rowlit")
        c.configure(cursor="hand2" if on else "")
        c.itemconfigure(text, fill=FG if on else ACCENT if mine else theme.GLYPH)
        if not on:
            return
        img = smooth_image(c, ("macro-row", s), 176 * s, 36 * s, lambda d, k: d.rounded_rectangle(
            (0, 0, 176 * s * k - 1, 36 * s * k - 1), 3 * s * k, fill=theme.ROW_HOVER), box=True)
        item = (c.create_image(0, y - 18 * s, image=img, anchor="nw", tags="rowlit") if img is not None else
                rounded(c, 0, y - 18 * s, 176 * s, y + 18 * s, 3 * s, fill=theme.ROW_HOVER, outline="", tags="rowlit"))
        c.tag_lower(item, text)

    def light_dots(self, dots, on):
        """A ••• under the pointer: lighter dots (its own items recoloured: a new item on top would end the hover),
        the hand cursor."""
        c, ink = self.macro_list, theme.GLYPH if on else theme.MACRO_DOTS
        c.configure(cursor="hand2" if on else "")
        for item in dots:
            c.itemconfigure(item, **({"image": self.dots_image(c, ink)} if c.type(item) == "image" else {"fill": ink}))

    def dots_image(self, c, ink):
        s = self.s
        return smooth_image(c, ("macro-dots", s, ink), 24 * s, 8 * s, lambda d, k: [d.ellipse(
            ((12 + dx - 2.3) * s * k, 2.1 * s * k, (12 + dx + 2.3) * s * k, 5.9 * s * k), fill=ink)
            for dx in (-7.6, 0, 7.6)], box=True)

    def macro_dots(self, c, x, y, tag, ink=theme.MACRO_DOTS):
        """The ••• of a library row centred on ``x, y``: three small dots, antialiased like the official ones.
        Returns their items."""
        s, img = self.s, self.dots_image(c, ink)
        if img is not None:
            return [c.create_image(x, y, image=img, tags=tag)]
        return [c.create_oval(x + (dx - 2) * s, y - 2 * s, x + (dx + 2) * s, y + 2 * s, fill=ink, outline="", tags=tag)
                for dx in (-7.6, 0, 7.6)]

    def macro_menu(self, i, name, on):
        """The ••• menu of library row ``i`` (macro ``name``): Activate (or Deactivate) on the selected button,
        Rename, Copy, Delete; beside the •••, which stays lit while it is open."""
        c, s = self.macro_list, self.s
        y = (ROW * i + 22) * s
        img = smooth_image(c, ("macro-lit", s), 36 * s, 36 * s, lambda d, k: d.rounded_rectangle(
            (0, 0, 36 * s * k - 1, 36 * s * k - 1), 3 * s * k, fill=TILE_HI), box=True)
        if img is not None:
            c.create_image(182 * s, y - 18 * s, image=img, anchor="nw", tags="lit")
        else:
            rounded(c, 182 * s, y - 18 * s, 218 * s, y + 18 * s, 3 * s, fill=TILE_HI, outline="", tags="lit")
        self.macro_dots(c, 199.5 * s, y - .5 * s, "lit", ink=theme.ROW_FG)
        rows = [(label, self.image(icon, 18), cmd, self.image(icon + "-enter", 18)) for label, icon, cmd in (
            (_("Desativar") if on else _("Ativar neste botão"), "tile-profiles",
             lambda: self.deactivate_macro() if on else self.activate_macro(name)),
            (_("Renomear"), "menu-rename", lambda: self.macro_name_page("rename", name)),
            (_("Copiar"), "menu-copy", lambda: self.macro_name_page("copy", name)),
            (_("Excluir"), "menu-delete", lambda: self.delete_macro(name)))]
        self.popup = Popup(self, s, rows, c.winfo_rootx() + round(224 * s), c.winfo_rooty() + round(y - 18 * s -
                           c.canvasy(0)), 220, BG, row=42, pad=4, on_close=lambda: c.delete("lit"))

    # ------------------------------------------------------------ writing to the controller
    def activate_macro(self, name):
        m = book.load(name)
        if m is None or self.macro_key is None:
            return
        doc = self.macro_doc()
        try:
            entry = book.activation(doc, self.slot, self.macro_key, m)
        except book.LimitReached:
            self.macro_dialog(_("O limite de macros que o controle carrega foi atingido."), [(_("OK"), None)])
            return
        self.write_macros(doc, [entry])

    def deactivate_macro(self, key=None):
        doc = self.macro_doc()
        self.write_macros(doc, [book.deactivation(doc, self.slot, key or self.macro_key)])

    def macro_doc(self):
        """A copy of the record with the open profile's settings (it becomes a custom profile, like any change)."""
        if not self.v["enabled"].get():
            self.v["enabled"].set(True)
        if self._save_job:                          # written below with everything else
            self.after_cancel(self._save_job)
            self._save_job = None
        self.gather()
        return copy.deepcopy(self.doc)

    def write_macros(self, doc, entries):
        """Write ``entries`` (see :func:`ultimate2.macros.plan`): their steps, then the record, read back."""
        jobs = macros.plan(doc, entries)
        new = config.encode(doc, self.base)[0]
        mode = doc["gamepad_mode"]

        def job(dev):
            for s, i, data in jobs:
                dev.write_macro(mode, s, i, data)
                if dev.read_macro(mode, s, i, len(data)) != data:
                    raise IOError("verify failed")
            dev.write_config(new)
            if not config.same(new, dev.read_config()):
                raise IOError("verify failed")

        def done(_r):
            self.macro_loading(False)
            self.base, self.doc = new, config.decode(new)
            self.set_status(_("✓ Salvo no controle."))
            self.macro_refresh()

        def fail(_e, _msg):
            self.macro_loading(False)
            self.set_status("")
            self.macro_dialog(_("Falha ao salvar. Tente de novo."), [(_("Sim"), None)])
        self.macro_loading(True)
        self.run(_("Salvando no controle…"), job, done, fail=fail)

    def macro_refresh(self):
        if self.macro_key:
            self.paint_macro_list()
        self.paint_labels()

    def import_device_macros(self, doc, steps):
        """Add to the library the macros the controller holds that it lacks (as the official app does).
        ``steps``: ``{(slot, record): bytes}`` read with the record (empty on models without macro steps)."""
        if not steps:
            return
        taken = set(book.names())
        for s, i, r in macros.present(doc):
            if r["name"] in taken or (s, i) not in steps:
                continue
            m = book.imported(r, macros.decode_steps(steps[(s, i)]), taken)
            book.save(m)
            taken.add(m["name"])

    # ------------------------------------------------------------ name page (create, rename, copy)
    def _p_macro_name(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=BG)
        self.text(page, _("Macros"), 540, 116, 32, FG, "center")
        self.macro_name = tk.StringVar()
        self.macro_entry = tk.Entry(page, textvariable=self.macro_name, bg=BG, fg=FG, insertbackground=theme.CARET,
                                    insertwidth=max(1, round(s)), relief="flat", highlightthickness=0, borderwidth=0,
                                    justify="center", font=theme.px(24), width=18)
        self.put(self.macro_entry, 540, 273, "center")
        self.macro_placeholder = self.text(page, _("Nome da macro"), 540, 273, 24, theme.NAME_HINT, "center")
        self.macro_placeholder.bind("<Button-1>", lambda e: self.macro_entry.focus_set())
        # the empty field's caret over the placeholder (Tk's own is hidden under it), as the official field shows
        self.macro_caret = tk.Frame(page, bg=theme.CARET, width=max(1, round(s)), height=int(28 * s))
        self.macro_entry.bind("<FocusIn>", lambda e: self.blink_caret())
        self.macro_entry.bind("<FocusOut>", lambda e: self.blink_caret(stop=True))
        self._caret_job = None
        tk.Frame(page, bg=theme.NAME_BTN, height=max(1, round(s)), width=int(287 * s)).place(x=int(396 * s), y=int(293 * s))
        self.text(page, _("Só letras, dígitos e caracteres chineses."), 540, 312, 12, theme.ROW_FG, "center")
        self.macro_ok = self.dialog_pill(page, _("OK"), self.macro_name_ok, 130, 40, theme.NAME_BTN)
        self.put(self.macro_ok, 463, 375, "center")
        cancel = self.dialog_pill(page, _("Cancelar"), lambda: self.show("macros"), 130, 40, theme.BTN_OFF,
                                  theme.DIALOG_FG)
        self.put(cancel, 621, 375, "center")
        self.macro_name.trace_add("write", lambda *_a: self.macro_name_changed())
        self.macro_entry.bind("<Return>", lambda e: self.macro_name_ok())
        self.macro_taken = tk.Frame(page, bg=BG)
        self.macro_taken_text = self.text(self.macro_taken, "", 540, 280, 24, theme.NAME_HINT, "center")
        self.put(self.dialog_pill(self.macro_taken, _("OK"), lambda: self.macro_taken.place_forget(), 130, 40,
                                  theme.NAME_BTN), 540, 375, "center")
        self.macro_name_mode = ("new", None)
        return page

    def dialog_pill(self, parent, label, cmd, w, h, fill, fg=theme.DIALOG_OK):
        p = Pill(parent, label, self.s, cmd=cmd, fill=fill, fg=fg, hover=theme.LINE, hover_fg=FG, font=theme.px(18),
                 dy=-2 if h == 40 else 0)
        p.configure(width=int(w * self.s), height=int(h * self.s))
        return p

    def macro_name_page(self, mode, name=None):
        """``mode``: ``"new"`` (then the editor), ``"rename"`` or ``"copy"`` of macro ``name``."""
        start = {"new": "", "rename": name, "copy": book.copy_name(name or "", set(book.names()))}[mode]
        self.macro_name_mode = (mode, name)
        self.macro_taken.place_forget()
        self.macro_name.set(start)
        self.show("macroname")
        self.macro_entry.focus_set()
        self.macro_entry.icursor("end")

    def macro_name_changed(self):
        text = self.macro_name.get()
        clean = book.clean_name(text)
        if clean != text:               # the field drops what it cannot take, silently (Tk runs no trace again)
            self.macro_name.set(clean)
        if clean:
            self.macro_placeholder.place_forget()
        else:
            self.put(self.macro_placeholder, 540, 273, "center")
        self.blink_caret()

    def blink_caret(self, on=True, stop=False):
        """While the empty name field has the focus, a caret blinks over its placeholder (every 530 ms, like the
        system's); typing shows the field's own."""
        if self._caret_job:
            self.after_cancel(self._caret_job)
            self._caret_job = None
        if stop or self.macro_name.get() or self.page != "macroname" or self.focus_get() is not self.macro_entry:
            self.macro_caret.place_forget()
            return
        if on:
            self.put(self.macro_caret, 540, 260)
        else:
            self.macro_caret.place_forget()
        self._caret_job = self.after(530, self.blink_caret, not on)

    def macro_name_ok(self):
        name = self.macro_name.get()
        mode, old = self.macro_name_mode
        taken = name in book.names() and name != (old if mode == "rename" else None)
        if not name or taken:                       # the official page with the reason and OK
            self.macro_taken_text.configure(text=_("Já existe uma macro com esse nome") if name else
                                            _("Digite o nome da macro."))
            self.macro_taken.place(relx=0, rely=0, relwidth=1, relheight=1)
            return
        if mode == "new":
            self.edit_macro(book.blank(name), new=True)
        elif mode == "copy":
            book.save(dict(book.load(old), name=name))
            self.show("macros")
            self.macro_refresh()
        else:
            self.rename_macro(old, name)

    def rename_macro(self, old, new):
        """Rename in the library and in the open profile's records that play it."""
        if new != old:
            book.rename(old, new)
            used, _n = self.macro_used()
            keys = [k for k, (_i, n) in used.items() if n == old]
            if keys:
                doc = self.macro_doc()
                m = book.load(new)
                self.write_macros(doc, [book.activation(doc, self.slot, k, m) for k in keys])
        self.show("macros")
        self.macro_refresh()

    def delete_macro(self, name):
        def yes():
            used, _n = self.macro_used()
            keys = [k for k, (_i, n) in used.items() if n == name]
            book.delete(name)
            if keys:                                # it stops playing on the buttons that had it
                doc = self.macro_doc()
                self.write_macros(doc, [book.deactivation(doc, self.slot, k) for k in keys])
            self.macro_refresh()
        self.macro_dialog(_("Excluir esta macro?"), [(_("Sim"), yes), (_("Cancelar"), None)])

    # ------------------------------------------------------------ dialogs over the dimmed window
    def macro_dialog(self, text, buttons):
        """A message over the dimmed window, with its buttons (label, action or None) in a row."""
        s = self.s
        self.open_settings()                        # the gear dialog's dimmed picture of the window
        box = self.macro_box = tk.Frame(self.dialog, bg=TILE, width=int(520 * s), height=int(236 * s))
        win = self.dialog.create_window(int(280 * s), int(230 * s), window=box, anchor="nw", tags="macro")
        self.dialog.itemconfigure("settings", state="hidden")
        tk.Label(box, text=text, bg=TILE, fg=SUBTLE, font=theme.px(18), wraplength=int(320 * s),
                 justify="center").place(relx=.5, y=int(67 * s), anchor="n")

        def close(action):
            self.dialog.delete(win)
            box.destroy()
            self.dialog.itemconfigure("settings", state="normal")
            self.close_settings()
            if action:
                action()
        # official places: one button at 270, two at 183 and 337; the second (Cancel) darker
        places = [270] if len(buttons) == 1 else [183, 337]
        for k, (label, action) in enumerate(buttons):
            pill = self.dialog_pill(box, label, lambda a=action: close(a), 130, 40,
                                    (theme.MACRO_BTN, theme.BTN_OFF)[k], (theme.DIALOG_OK, theme.DIALOG_FG)[k])
            pill.place(x=int(places[k] * s), y=int(183 * s), anchor="center")

    def macro_loading(self, on):
        """The blue arc turning over the dimmed window while a macro is written."""
        s = self.s
        if not on:
            if getattr(self, "_spin", None):
                self.after_cancel(self._spin)
                self._spin = None
            self.dialog.delete("spin")
            self.dialog.itemconfigure("settings", state="normal")
            self.close_settings()
            return
        self.open_settings()
        self.dialog.itemconfigure("settings", state="hidden")
        x, y, r = 540 * s, 335 * s, 59.5 * s
        self.dialog.create_text(x, y + 79 * s, text=_("Carregando"), fill=ACCENT, font=theme.px(12), tags="spin")

        def turn(a=0):
            self.dialog.delete("arc")
            img = smooth_image(self.dialog, ("spin", a, s), 2 * r + 8 * s, 2 * r + 8 * s, lambda d, k: self.ring(d, k, a),
                               box=True)
            if img is not None:
                self.dialog.create_image(x, y, image=img, tags=("spin", "arc"))
            else:
                for start, extent in ((-a, -290), (-a - 305, -20)):
                    self.dialog.create_arc(x - r, y - r, x + r, y + r, start=start, extent=extent, style="arc",
                                           outline=ACCENT, width=max(2, round(5.6 * s)), tags=("spin", "arc"))
            self._spin = self.after(40, turn, (a + 12) % 360)
        turn()

    def ring(self, d, k, a):
        """The official spinner at angle ``a`` (clockwise): a 290° arc and a short dash behind it, round ends."""
        s = self.s
        c, r, w = (59.5 + 4) * s * k, 59.5 * s * k, 5.6 * s * k
        for start, end in ((a, a + 290), (a + 305, a + 325)):
            d.arc((c - r - w / 2, c - r - w / 2, c + r + w / 2, c + r + w / 2), start, end, fill=ACCENT, width=round(w))
            for t in (start, end):
                px, py = c + r * math.cos(math.radians(t)), c + r * math.sin(math.radians(t))
                d.ellipse((px - w / 2, py - w / 2, px + w / 2, py + w / 2), fill=ACCENT)

    # ------------------------------------------------------------ editor
    def _p_macro_edit(self, parent):
        s = self.s
        page = tk.Frame(parent, bg=TILE)
        back = self.back_link(page, _("Voltar"), lambda: (self.stop_recording(), self.show("macros")))
        back.configure(bg=TILE)
        self.edit_title = self.text(page, "", 540, 38, 16, FG, "center")
        self.mode_box = tk.Canvas(page, width=int(216 * s), height=int(46 * s), bg=TILE, highlightthickness=0,
                                  cursor="hand2")
        self.mode_box.bind("<Button-1>", lambda e: self.mode_menu())
        self.mode_box.bind("<Enter>", lambda e: None if self.mode_open else self.paint_mode_box(lit=True))
        self.mode_box.bind("<Leave>", lambda e: None if self.mode_open else self.paint_mode_box())
        self.mode_open = False
        self.put(self.mode_box, 48, 127)
        self.edit_vars = {k: tk.StringVar() for k in ("interval", "repeat", "uniform_ms")}
        self.uniform = tk.BooleanVar()
        self.interval_widgets = []
        self.pages_parent_edit = page
        for key in ("interval", "repeat"):
            self.edit_vars[key].trace_add("write", lambda *_a, k=key: self.edit_number(k))
        self.uniform_box = tk.Canvas(page, width=int(29 * s), height=int(29 * s), bg=TILE, highlightthickness=0,
                                     cursor="hand2")
        self.uniform_box.bind("<Button-1>", lambda e: self.set_uniform(not self.uniform.get()))
        self.put(self.uniform_box, 48, 190)
        lab = self.text(page, _("Usar intervalo uniforme de"), 86, 202, 20, FG)
        lab.configure(bg=TILE)
        self.uniform_parts = [self.ms_entry(page, "uniform_ms", 18), ("text", self.text(page, "ms", 0, 204, 20, FG), -1)]
        self.uniform_parts[1][1].configure(bg=TILE)
        self.uniform_entry = self.uniform_parts[0][2]
        self.interval_parts = []
        self.record_btn = tk.Canvas(page, width=int(138 * s), height=int(46 * s), bg=TILE, highlightthickness=0,
                                    cursor="hand2")
        self.record_btn.bind("<Button-1>", lambda e: self.toggle_recording())
        self.record_hover = False                   # lit under the pointer, like the official one
        for seq, on in (("<Enter>", True), ("<Leave>", False)):
            self.record_btn.bind(seq, lambda e, on=on: (setattr(self, "record_hover", on), self.paint_record()))
        self.put(self.record_btn, 891, 127)
        self.delete_btn = tk.Canvas(page, width=int(138 * s), height=int(46 * s), bg=TILE, highlightthickness=0,
                                    cursor="hand2")
        self.delete_btn.bind("<Button-1>", lambda e: self.delete_event())
        self.delete_hover = False
        for seq, on in (("<Enter>", True), ("<Leave>", False)):
            self.delete_btn.bind(seq, lambda e, on=on: (setattr(self, "delete_hover", on), self.paint_record()))
        self.row = tk.Canvas(page, bg=TILE, highlightthickness=0, width=int(1010 * s), height=int(412 * s))
        self.put(self.row, 30, 232)
        self.row.bind("<MouseWheel>", lambda e: self.row.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        for b in (4, 5):
            self.row.bind(f"<Button-{b}>", lambda e, d=b: self.row.yview_scroll(-1 if d == 4 else 1, "units"))
        self.row_hint = self.text(page, _('Clique em "Iniciar" para começar a gravar'), 540, 428, 20, theme.MACRO_INK,
                                  "center")
        self.row_hint.configure(bg=TILE)
        self.clear_btn = self.dialog_pill(page, _("Limpar"), self.clear_events, 92, 46, TILE_HI)
        self.put(self.clear_btn, 721, 669)
        self.save_btn = self.dialog_pill(page, _("Salvar"), self.save_macro, 191, 46, TILE_HI)
        self.put(self.save_btn, 838, 669)
        page.bind("<KeyPress-BackSpace>", lambda e: self.delete_event())
        page.bind("<KeyPress-Delete>", lambda e: self.delete_event())
        self.recording = None
        self.editing = None
        return page

    def ms_entry(self, parent, key, size, trace=True):
        """A number field drawn like the official ones, digits ``size`` px tall centred over a white line; placed by
        :meth:`flow`. Returns ``("field", key, entry, line)``."""
        e = tk.Entry(parent, textvariable=self.edit_vars[key], bg=TILE, fg=FG, insertbackground=FG, relief="flat",
                     highlightthickness=0, borderwidth=0, justify="center", font=theme.px(size), width=1,
                     disabledbackground=TILE, disabledforeground=MUTED)
        line = tk.Frame(parent, bg=FG, height=max(1, round(self.s)))
        if trace:
            self.edit_vars[key].trace_add("write", lambda *_a, k=key: self.edit_number(k))
        return ("field", key, e, line, size)

    def flow(self, parts, x, y):
        """Lay a row of fields and labels out from ``x``, growing with their text like the official ones: a field's
        white line spans its digits plus 26 px, the next label starts 3 px after it, a field 5 px after a label.
        Smaller digits sit lower, on a lower line."""
        s = self.s
        for part in parts:
            if part[0] == "text":
                _kind, w, dy = part
                self.put(w, x, y + dy, "w")
                x += int(self.tk.call("font", "measure", w.cget("font"), w.cget("text"))) + 5
                continue
            _kind, key, e, line, size = part
            digits = int(self.tk.call("font", "measure", e.cget("font"), self.edit_vars[key].get()))
            w = digits + 26
            self.put(e, x + w / 2, y + 8 - size / 2, "center", width=int(w * s))
            line.place(x=int(x * s), y=int((y + 26 - size) * s), width=int(w * s))
            x += w + 3

    def fit_fields(self):
        """The interval row and the uniform time laid out again (a field grows with what is typed)."""
        self.flow(self.interval_parts, 348, 151)
        self.flow(self.uniform_parts, 314, 204)

    def open_macro(self, name):
        m = book.load(name)
        if m is not None:
            self.edit_macro(m)

    def edit_macro(self, m, new=False):
        """Open the editor on macro ``m`` (a library macro, or a new one that Save creates)."""
        items = book.to_items(m["steps"])
        gaps = {it[1] for it in items if it[0] == "gap"}
        same = len(gaps) == 1                       # official: one time between all events reads as a uniform time
        self.editing = dict(m, items=items, new=new, selected=None, uniform=same,
                            uniform_ms=gaps.pop() if same else m.get("uniform_ms", 30))
        self.edit_title.configure(text=m["name"])
        self.edit_mode = book.mode(m)
        interval = m["interval_ms"]
        repeat = m["cycles"] if isinstance(m["cycles"], int) and m["cycles"] != macros.LOOP else 1
        self._edit_loading = True
        self.edit_vars["interval"].set(str(interval))
        self.edit_vars["repeat"].set(str(repeat))
        self.edit_vars["uniform_ms"].set(str(self.editing["uniform_ms"]))
        self._edit_loading = False
        self.uniform.set(same)
        self.paint_mode()
        self.paint_uniform()
        self.paint_record()
        self.paint_row(end=True)
        self.show("macroedit")
        self.pages["macroedit"].focus_set()

    def mode_menu(self):
        """The mode dropdown's list, 7 px under the box (drawn white while it is open)."""
        s = self.s
        self.paint_mode_box(opened=True)
        self.mode_open = True
        rows = [(_(label), self.image(f"mode-{icon}", 32), lambda k=key: self.set_mode(k), self.image(f"mode-{icon}-enter", 32))
                for key, label, icon in MODES]
        self.popup = Popup(self, s, rows, self.mode_box.winfo_rootx(), self.mode_box.winfo_rooty() + round(52 * s),
                           216, TILE, icons="left", pad=1, fg=theme.MENU_FG,
                           on_close=lambda: (setattr(self, "mode_open", False), self.paint_mode_box()))

    def set_mode(self, key):
        """A mode from the dropdown; like the official one, a new choice starts from a 30 ms interval."""
        if key != self.edit_mode and key != "single":
            self.edit_vars["interval"].set("30")
        self.edit_mode = key
        if key == "repeated":
            self.editing["cycles"] = "loop"
        elif key == "single":
            self.editing.update(cycles=1, interval_ms=0)
        else:
            self.editing["cycles"] = max(1, self.number("repeat"))
        self.paint_mode()

    def paint_mode_box(self, opened=False, lit=False):
        """The mode box: icon, name and arrow, grey (white while its list is open; brighter under the pointer, its
        border unchanged)."""
        c, s, ink = self.mode_box, self.s, FG if opened or lit else theme.MACRO_INK
        border = FG if opened else theme.MACRO_INK
        c.delete("all")
        arrow = ((187, 18), (199, 18), (193.9, 27), (192.1, 27))        # the official one: a 2 px flat tip

        def frame(d, k):
            d.rounded_rectangle((0, 0, 216 * s * k - 1, 46 * s * k - 1), 5 * s * k, fill=TILE, outline=border,
                                width=max(1, round(s * k)))
            d.polygon([(px * s * k, py * s * k) for px, py in arrow], fill=ink)
        img = smooth_image(c, ("mode-box", s, ink, border), 216 * s, 46 * s, frame, box=True)
        if img is not None:
            c.create_image(0, 0, image=img, anchor="nw")
        else:
            rounded(c, 0, 0, 215 * s, 45 * s, 3 * s, fill=TILE, outline=border)
            c.create_polygon([v * s for p in arrow for v in p], fill=ink, outline="")
        icon = {k: i for k, _l, i in MODES}[self.edit_mode]
        img = self.image(f"mode-{icon}" + ("-enter" if opened or lit else ""), 24)
        if img is not None:
            c.create_image(25 * s, 23 * s, image=img)
        c.create_text(51 * s, 22 * s, text=_({k: lbl for k, lbl, _i in MODES}[self.edit_mode]), anchor="w",
                      fill=ink, font=theme.px(18))

    def paint_mode(self):
        """The mode box and the fields that mode has: Repeated an interval, Multiple an interval and a count, Single
        neither."""
        self.paint_mode_box()
        for w in self.interval_widgets:
            w.destroy()
        self.interval_widgets, self.interval_parts = [], []
        if self.edit_mode == "single":
            return
        page = self.pages_parent_edit
        label = lambda text, size: ("text", self.text(page, text, 0, 151, size, FG), 1 if size == 20 else -1)
        # "Interval", its field, "ms"; Multiple: "Interval", a field, "ms, repeat", a field, "times" (official sizes)
        parts = [self.ms_entry(page, "interval", 16, trace=False)]
        if self.edit_mode == "multiple":
            parts += [label(_("ms, repetir"), 20), self.ms_entry(page, "repeat", 16, trace=False), label(_("vezes"), 18)]
        else:
            parts.append(label("ms", 20))
        self.interval_widgets = [self.text(page, _("Intervalo"), 281, 150, 18, FG)]
        self.interval_widgets += [w for part in parts for w in part if isinstance(w, tk.Widget)]
        for w in self.interval_widgets:
            if isinstance(w, tk.Label):
                w.configure(bg=TILE)
        self.interval_parts = parts
        self.flow(parts, 348, 151)

    def set_uniform(self, on):
        self.uniform.set(on)
        self.editing["uniform"] = on
        if on:
            self.apply_uniform()
        self.paint_uniform()
        self.paint_row()

    def paint_uniform(self):
        c, s = self.uniform_box, self.s
        c.delete("all")
        check = ((3.5, 14.5), (10.5, 21.8), (23.5, 8.3))
        on = self.uniform.get()

        def box(d, k):
            d.rounded_rectangle((0, 0, 29 * s * k - 1, 29 * s * k - 1), 5 * s * k, fill=BG, outline=FG, width=round(s * k))
            d.rounded_rectangle((s * k, s * k, 28 * s * k - 1, 28 * s * k - 1), 4 * s * k, outline=theme.CHECK_RING,
                                width=round(s * k))
            if on:
                d.line([(px * s * k, py * s * k) for px, py in check], fill=ACCENT, width=round(2.4 * s * k),
                       joint="curve")
        img = smooth_image(c, ("checkbox", s, on), 29 * s, 29 * s, box, box=True)
        if img is not None:
            c.create_image(0, 0, image=img, anchor="nw")
        else:
            rounded(c, 0, 0, 28 * s, 28 * s, 3 * s, fill=BG, outline=FG)
            if on:
                c.create_line([v * s for p in check for v in p], fill=ACCENT, width=max(2, round(2.4 * s)))
        # read-only (dimmed digits) while recording, or unchecked on a macro with events
        off = self.recording or not self.uniform.get() and bool(self.editing and self.editing["items"])
        self.uniform_entry.configure(state="disabled" if off else "normal")
        self.flow(self.uniform_parts, 314, 204)

    def number(self, key):
        try:
            return max(0, min(0xFFFF, int(self.edit_vars[key].get())))
        except ValueError:
            return 0

    def edit_number(self, key):
        """A typed interval, count or uniform time (digits only, up to 65535)."""
        if getattr(self, "_edit_loading", False) or self.editing is None:
            return
        v = self.edit_vars[key]
        digits = "".join(ch for ch in v.get() if ch.isdigit())[:5]
        if digits != v.get():
            v.set(digits)                           # Tk does not run this trace again for it
        if key == "interval":
            self.editing["interval_ms"] = self.number("interval")
        elif key == "repeat" and self.edit_mode == "multiple":
            self.editing["cycles"] = max(1, self.number("repeat"))
        elif key == "uniform_ms" and self.uniform.get():
            self.apply_uniform()
            self.paint_row()
        self.fit_fields()

    def apply_uniform(self):
        ms = self.editing["uniform_ms"] = self.number("uniform_ms")
        self.editing["items"] = [("gap", ms) if it[0] == "gap" else it for it in self.editing["items"]]

    def paint_record(self):
        """Start (a red dot) or, while recording, Stop (a red square); the Delete button when there are events. In
        English the official pictures (their words are drawn in them), else the same look with our words."""
        empty = not (self.editing and self.editing["items"])
        c, s, english = self.record_btn, self.s, _("Iniciar") == "Start"
        lit = self.record_hover or (empty and not self.recording)     # official: Start stands out on an empty macro
        c.delete("all")
        key = ("macro-stop" if self.recording else "macro-start") + ("-enter" if lit else "")
        img = self.image(key, 46) if english else None
        if img is not None:
            c.create_image(0, 0, image=img, anchor="nw")
        else:
            rounded(c, 0, 0, 138 * s, 46 * s, 2 * s, fill=theme.RECORD["lit"] if lit else theme.MACRO_BTN, outline="")
            shape = c.create_rectangle if self.recording else c.create_oval
            shape(31 * s, 14 * s, 49 * s, 32 * s, fill=theme.RECORD["dot"], outline=theme.RECORD["ring"])
            c.create_text(60 * s, 23 * s, text=_("Parar") if self.recording else _("Iniciar"), anchor="w",
                          fill=FG if lit else theme.RECORD["fg"], font=theme.px(22))
        # official: Clear and Save keep, while recording, the look they had when it started
        has = self.recording["had"] if self.recording else not empty
        if has and not self.recording and self.editing["selected"] is not None:   # official: only with an event chosen
            self.put(self.delete_btn, 735, 127)
            c, s = self.delete_btn, self.s
            c.delete("all")
            img = self.image("macro-delete" + ("-enter" if self.delete_hover else ""), 46) if english else None
            if img is not None:
                c.create_image(0, 0, image=img, anchor="nw")
            else:
                rounded(c, 0, 0, 138 * s, 46 * s, 2 * s, fill=theme.RECORD["lit"] if self.delete_hover else
                        theme.DELETE["bg"], outline="")
                c.create_polygon(22 * s, 23 * s, 30 * s, 15 * s, 46 * s, 15 * s, 46 * s, 31 * s, 30 * s, 31 * s,
                                 fill=theme.DELETE["mark"], outline="")
                c.create_text(58 * s, 23 * s, text=_("Excluir"), anchor="w", fill=theme.DELETE["fg"], font=theme.px(22))
        else:
            self.delete_btn.place_forget()
        for b in (self.save_btn, self.clear_btn):
            b.hover, b.hover_fg = (theme.LINE, FG) if has else (theme.BTN_OFF, None)
            b.set(fill=TILE_HI if has else theme.BTN_OFF, fg=MUTED if has else theme.BTN_OFF_FG)

    def paint_row(self, end=False, start=0):
        """The editor's row: event chips (official pictures when available) and the time fields between them, 14
        per line, scrolled to the end after a recording or on opening. ``start``: draw only the items from there on
        (what a recording adds; redrawing the whole row on every press makes it flicker)."""
        c, s = self.row, self.s
        if not start:
            for w in c.winfo_children():
                w.destroy()
            c.delete("all")
        items = self.editing["items"] if self.editing else []
        if items:
            self.row_hint.place_forget()
        else:
            self.put(self.row_hint, 540, 428, "center")
        left = 0
        for n, it in enumerate(items):
            # official flow: chips and fields 45 px wide, stick chips 69, 23 px apart (21 after a stick chip)
            stick = it[0] == "event" and "_" in it[1]
            w = 69 if stick else 45
            left = -.5 if n % PER_ROW == 0 else left
            x, y = (left + w / 2) * s, (49 + ROW_STEP * (n // PER_ROW)) * s
            if n < start:
                pass
            elif it[0] == "gap":
                self.gap_field(c, n, it[1], x, y)
            else:
                self.chip(c, n, it[1], it[2], x, y)
            left += w + (21 if stick else 23)
        lines = -(-len(items) // PER_ROW)
        c.configure(scrollregion=(0, 0, 1010 * s, max(412, ROW_STEP * lines + 20) * s))
        if end:
            c.yview_moveto(1.0)
        if not start:
            self.paint_record()
            self.paint_uniform()

    def chip(self, c, n, key, down, x, y):
        s = self.s
        sel = self.editing["selected"] == n
        side, _sep, direction = key.partition("_")
        if direction:
            chip = f"chip-{side[0].lower()}{direction.lower()}"
        else:
            chip = f"chip-{CHIP_NAMES.get(key, key.lower())}"
        img = self.image(f"{chip}-{'down' if down else 'up'}-{'selection' if sel else 'normal'}", 45)
        tag = f"ev{n}"
        if img is not None:
            c.create_image(x, y, image=img, tags=tag)
        else:
            w = 34.5 * s if direction else 22.5 * s
            box = (x - w, y - 22 * s, x + w, y + 22 * s)
            fill = ACCENT_DEEP if down else ""
            outline = ACCENT if sel else ACCENT_DEEP
            if direction:
                rounded(c, *box, 3 * s, fill=fill or TILE, outline=outline, width=max(1, round(2 * s)), tags=tag)
                label = f"{side[0]} {STICK_ARROWS[direction]}"
            else:
                c.create_oval(*box, fill=fill, outline=outline, width=max(1, round(2 * s)), tags=tag)
                label = self.glyph(key)
            c.create_text(x, y, text=label, fill=FG, font=theme.px(16, "bold"), tags=tag)
        c.tag_bind(tag, "<Button-1>", lambda e: self.select_event(n))
        c.tag_bind(tag, "<Enter>", lambda e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda e: c.configure(cursor=""))

    def gap_field(self, c, n, ms, x, y):
        """The time after an event: digits over a 2 px grey line and "ms"; under a uniform time the official white box
        that cannot be typed in, else a field."""
        s = self.s
        for k, ink in enumerate(theme.FIELD_LINE):
            c.create_line(x - 22 * s, y + (k - 2) * s, x + 23 * s, y + (k - 2) * s, fill=ink, width=max(1, round(s)))
        c.create_text(x, y + 10 * s, text="ms", fill=theme.FIELD_UNIT, font=theme.px(14))
        if self.uniform.get():                       # set by the uniform time: dimmed, not a field
            c.create_text(x, y - 9 * s, text=str(ms), fill=MUTED, font=theme.px(16, "bold"))
            return
        var = tk.StringVar(value=str(ms))
        e = tk.Entry(c, textvariable=var, bg=TILE, fg=FG, insertbackground=FG, relief="flat", highlightthickness=0,
                     borderwidth=0, justify="center", font=theme.px(16, "bold"), width=5)
        c.create_window(x, y - 10 * s, window=e, width=int(41 * s), height=int(15 * s))     # clear of its line

        def typed(*_a):
            digits = "".join(ch for ch in var.get() if ch.isdigit())[:5]
            if digits != var.get():
                var.set(digits)                     # Tk does not run this trace again for it
            self.editing["items"][n] = ("gap", min(0xFFFF, int(digits or 0)))
        var.trace_add("write", typed)

    def select_event(self, n):
        self.editing["selected"] = n
        self.paint_row()
        self.pages["macroedit"].focus_set()

    def delete_event(self):
        """Remove the selected event and the time after it (or before it, at the end of the row)."""
        if self.recording or self.editing is None or self.editing["selected"] is None:
            return
        items, n = self.editing["items"], self.editing["selected"]
        del items[n]
        if n < len(items) and items[n][0] == "gap":
            del items[n]
        elif n > 0 and items[n - 1][0] == "gap":
            del items[n - 1]
        self.editing["selected"] = None
        self.paint_row()

    def clear_events(self):
        if self.recording or not self.editing["items"]:
            return
        self.editing.update(items=[], selected=None)
        self.paint_row()

    def save_macro(self):
        """Save the macro in the library (and on the buttons of this profile that play it), then back to the tab."""
        m = self.editing
        if self.recording or not m["items"]:
            return
        steps = book.to_steps(m["items"])[:macros.APP_MAX_STEPS]
        out = {k: m[k] for k in ("name", "cycles", "interval_ms", "uniform", "uniform_ms")}
        out["steps"] = steps
        book.save(out)
        used, _n = self.macro_used()
        keys = [k for k, (_i, n) in used.items() if n == out["name"]]
        if keys:
            doc = self.macro_doc()
            self.write_macros(doc, [book.activation(doc, self.slot, k, out) for k in keys])
        back = lambda: (self.save_btn.set(fill=TILE_HI, fg=MUTED), self.show("macros"), self.macro_refresh())
        if not m["new"]:                            # official: an edited macro goes straight back to the tab
            back()
            return
        self.save_btn.set(fill=ACCENT_DEEP, fg=FG)  # a new one shows Save in blue for a moment
        self.after(3000, back)

    # ------------------------------------------------------------ recording from the controller
    def toggle_recording(self):
        if self.recording:
            self.stop_recording()
        elif self.editing is not None:
            self.recording = {"state": self.pad_state(), "t": time.monotonic(), "had": bool(self.editing["items"])}
            self.editing["selected"] = None
            self.paint_record()
            self.paint_uniform()
            self._rec_job = self.after(RECORD_MS, self.sample_recording)

    def stop_recording(self):
        if not self.recording:
            return
        self.after_cancel(self._rec_job)
        self.recording = None
        if self.editing["uniform"]:
            self.apply_uniform()
        self.paint_uniform()
        self.paint_row(end=True)

    def pad_state(self):
        """What the controller holds now, as the macro editor names it: buttons and stick directions."""
        held = {b for b in book.BUTTON_ORDER if b in self.pad_down}

        def direction(ax, ay):
            x, y = (self.pad_axes.get(a, 0) for a in (ax, ay))
            zone = lambda v: 0 if v < -16000 else 255 if v > 16000 else 127
            return book.DIRECTIONS.get((zone(x), zone(y)))
        return frozenset(held), direction(0, 1), direction(3, 4)

    def sample_recording(self):
        """One recording tick: events for what changed since the last one, after the time it lasted."""
        rec = self.recording
        now, state = time.monotonic(), self.pad_state()
        if state != rec["state"]:
            events = book._changes(rec["state"], state)
            items = self.editing["items"]
            first = len(items)
            if items:
                gap = self.number("uniform_ms") if self.editing["uniform"] else round((now - rec["t"]) * 1000)
                items.append(("gap", min(0xFFFF, gap)))
            items += [("event", k, d) for k, d in events]
            rec.update(state=state, t=now)
            if len(book.to_steps(items)) >= macros.APP_MAX_STEPS:
                self.stop_recording()
                return
            self.paint_row(end=True, start=first)
        self._rec_job = self.after(RECORD_MS, self.sample_recording)
