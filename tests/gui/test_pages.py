"""pages mixin: layout helpers, home, Profiles, Firmware, the settings header and pages, the function picker, the
Settings dialog, navigation and the profile banner."""
import tkinter as tk

from ultimate2.gui import catalog, pages, theme, widgets

from .conftest import active_row, cfg_with, click, row_text, slot_states, texts, walk


# ---------------------------------------------------------------- helpers
def test_font(app):
    assert app.font(10) == (theme.FAMILY, 10, "normal")
    assert app.font(9, "bold")[2] == "bold"


def test_row(app, scratch):
    r = app.row(scratch)
    assert r.winfo_manager() == "pack"


def test_button_click_hover_and_primary(app, scratch):
    hits = []
    b = app.button(scratch, "x", lambda: hits.append(1))
    click(app, b)
    assert hits == [1]
    assert isinstance(b, widgets.Pill)
    click(app, b, "<Enter>")
    assert b.fill == theme.TILE_HI
    click(app, b, "<Leave>")
    assert b.fill == theme.PANEL
    p = app.button(scratch, "p", lambda: None, primary=True)
    assert p.fill == theme.ACCENT_DEEP and p.fg == theme.FG and p.hover == "#33799b"


def test_card_and_panel(app, scratch):
    f1 = app.card(scratch)
    f2 = app.card(scratch, "T")
    assert f1.master is scratch and f1.cget("bg") == scratch.cget("bg")     # flat, like the official app
    assert f1.pack_info()["fill"] == "x" and not f1.winfo_children()
    assert f2.winfo_children()[0].cget("text") == "T"
    inner = app.panel(scratch)
    tk.Label(inner, text="x", height=3).pack()
    app.update()
    click(app, inner, "<Configure>")                     # withdrawn window: fit by hand
    canvas = inner.master
    assert inner.cget("bg") == theme.PANEL and int(canvas["height"]) > inner.winfo_reqheight()
    assert canvas.itemcget("bg", "fill") == theme.PANEL                 # the rounded background


def test_slider_helpers(app, scratch):
    var = tk.IntVar(master=app, value=3)
    app.slider(scratch, "lbl", var, 0, 10, lambda v: f"<{v}>")
    assert any(isinstance(w, widgets.Slider) for w in walk(scratch))
    var.set(7)
    vals = [w for w in walk(scratch) if isinstance(w, tk.Label) and w.cget("text").startswith("<")]
    assert vals[0].cget("text") == "<7>"
    app.slider(scratch, "default fmt", var, 0, 10)      # fmt=str default
    var.set(2)
    app.slider(scratch, "steps", var, 0, 5, ticks=True)  # numbered steps: no value label
    stepped = [w for w in walk(scratch) if isinstance(w, widgets.Slider)][-1]
    assert stepped.ticks and len(stepped.master.winfo_children()[0].winfo_children()) == 1


def test_range_slider_helper(app, scratch):
    a, b = tk.IntVar(master=app, value=32), tk.IntVar(master=app, value=128)
    app.range_slider(scratch, "Range", a, b, 128)
    r = next(w for w in walk(scratch) if isinstance(w, widgets.RangeSlider))
    assert (r.lo, r.hi, r.start_max, r.end_min) == (0, 128, 128, 0) and r.fmt(64) == "50"
    app.range_slider(scratch, "Limits", a, b, 100, fmt=str, start_max=91, end_min=9)
    r = [w for w in walk(scratch) if isinstance(w, widgets.RangeSlider)][-1]
    assert (r.start_max, r.end_min, r.fmt(7)) == (91, 9, "7")


def test_toggle_helpers(app, scratch):
    var = tk.BooleanVar(master=app)
    app.toggle(scratch, "lbl", var)
    t = next(w for w in walk(scratch) if isinstance(w, widgets.Toggle))
    click(app, t)
    assert var.get()
    left, right = tk.BooleanVar(master=app), tk.BooleanVar(master=app)
    app.toggle_pair(scratch, "Invert", left, right)
    pair = [w for w in walk(scratch) if isinstance(w, widgets.Toggle)][-2:]
    click(app, pair[1])
    assert right.get() and not left.get()


def test_chips_click_and_paint(app, scratch):
    var = tk.StringVar(master=app, value="b")
    app.chips(scratch, var, [("a", "A"), ("b", "B"), ("c", "C")], 2)
    chips = [w for w in walk(scratch) if isinstance(w, widgets.Pill)]
    assert [c.fill for c in chips] == [theme.TILE, theme.ACCENT_DEEP, theme.TILE]
    assert [c.fg for c in chips] == [theme.SUBTLE, theme.FG, theme.SUBTLE]
    click(app, chips[2])
    assert var.get() == "c"
    assert chips[2].fill == theme.ACCENT_DEEP and chips[1].fill == theme.TILE


def test_glyph_chips_and_after(app, scratch):
    var, done = tk.StringVar(master=app, value="b"), []
    app.chips(scratch, var, [("a", "A"), ("b", "B")], 2, glyphs=True, after=lambda: done.append(var.get()))
    chips = [w for w in walk(scratch) if isinstance(w, widgets.Pill)]
    assert [c.fg for c in chips] == [theme.GLYPH, theme.ACCENT] and {c.fill for c in chips} == {theme.BG}
    click(app, chips[0])
    assert done == ["a"] and chips[0].fg == theme.ACCENT


def test_back_link_square_tile_and_gear(app, scratch):
    hits = []
    back = app.back_link(scratch, "Back", lambda: hits.append("back"))
    click(app, back, "<Enter>")
    assert back.itemcget("bg", "fill") == theme.TILE_HI
    click(app, back, "<Leave>")
    assert back.itemcget("bg", "fill") == theme.BG and "Back" in texts(back)
    click(app, back)
    tile = app.square_tile(scratch, "Tile", "profiles", lambda: hits.append("tile"))
    click(app, tile, "<Enter>")
    assert tile.itemcget("bg", "fill") == theme.LINE
    click(app, tile, "<Leave>")
    click(app, tile)
    tile.configure(state="disabled")
    click(app, tile, "<Enter>")
    click(app, tile)                                     # disabled: no hover, no action
    assert tile.itemcget("bg", "fill") == theme.TILE_HI and hits == ["back", "tile"]
    gear = app.gear(scratch)
    click(app, gear)
    assert app.dialog.winfo_manager() == "place"
    app.close_settings()


# ---------------------------------------------------------------- home
def test_home_tiles_open_their_pages(app):
    profiles, firmware = app.home_buttons
    for tile, page in ((profiles, "profiles"), (firmware, "firmware")):
        app.show("home")
        click(app, tile)
        assert app.page == page and app.pages[page].winfo_manager() == "pack"
        assert app.settings.winfo_manager() == "" and app.pages["home"].winfo_manager() == ""


def test_home_help_opens_the_docs(app, monkeypatch):
    opened = []
    monkeypatch.setattr(pages.webbrowser, "open", opened.append)
    help_ = next(w for w in app.pages["home"].winfo_children() if w.winfo_manager() == "place")
    click(app, help_)
    assert opened == [pages.HELP_URL]


# ---------------------------------------------------------------- settings header and pages
def label_color(tab):
    return next(tab.itemcget(i, "fill") for i in tab.find_all() if tab.type(i) == "text")


def test_tab_bar_click_and_hover(app):
    assert list(app.tiles) == [key for _t, key in catalog.SECTIONS]
    for _t, key in catalog.SECTIONS:
        t = app.tiles[key]
        app.show("home")
        click(app, t, "<Enter>")
        assert label_color(t) == theme.FG
        click(app, t, "<Leave>")
        assert label_color(t) == theme.TAB_FG
        click(app, t)
        assert app.pages[key].winfo_manager() == "pack" and app.page == key and app.settings.winfo_manager() == "pack"
        assert app.pages["home"].winfo_manager() == ""
        assert label_color(t) == theme.ACCENT and any(t.type(i) == "line" for i in t.find_all())   # underline


def test_back_link_goes_to_the_profiles(app):
    app.show("sticks")
    click(app, app.back_btn)
    assert app.page == "profiles" and app.settings.winfo_manager() == "" and app.pages["sticks"].winfo_manager() == ""


def test_picker_sets_the_function_and_returns(eapp):
    eapp.show("buttons")
    eapp.open_picker("B")
    assert eapp.page == "picker" and eapp.sel_btn == "B" and eapp.map_title.cget("text") == "Botão B"
    rt = next(w for w in walk(eapp.pages["picker"]) if isinstance(w, widgets.Pill) and w.text == "RT")
    click(eapp, rt)
    assert eapp.v["keys"]["B"].get() == "RT" and eapp.page == "buttons"
    back = eapp.pages["picker"].winfo_children()[0].winfo_children()[0]
    eapp.open_picker("A")
    click(eapp, back)
    assert eapp.page == "buttons" and eapp.v["keys"]["A"].get() == "A"


def test_map_choice_sets_selected_key(eapp):
    eapp.select_button("B")
    eapp.map_choice.set("RT")
    assert eapp.v["keys"]["B"].get() == "RT"


def test_map_view_switches_front_and_back(app):
    app.map_view("back")
    assert app.map_back.winfo_manager() == "pack" and app.map_canvas.winfo_manager() == ""
    assert app.page_canvas["buttons"] is app.map_back and app.view_btns["back"].fill == theme.ACCENT_DEEP
    app.map_view("front")
    assert app.map_canvas.winfo_manager() == "pack" and app.page_canvas["buttons"] is app.map_canvas
    assert app.view_row.winfo_manager() == ""              # the back view needs the official back render


def test_reset_mapping_button(eapp):
    btns = [w for w in walk(eapp.pages["buttons"]) if isinstance(w, widgets.Pill) and "Restaurar" in w.text]
    eapp.v["keys"]["A"].set("B")
    click(eapp, btns[0])
    assert eapp.v["keys"]["A"].get() == "A"


def test_page_widgets_follow_variables(eapp):
    sw = [w for w in walk(eapp.pages["sticks"]) if isinstance(w, widgets.Toggle)]
    assert len(sw) == 6
    ranges = [w for w in walk(eapp.pages["sticks"]) if isinstance(w, widgets.RangeSlider)]
    assert len(ranges) == 2 and ranges[0].start is eapp.v["sticks"]["left_start"]
    c = eapp.page_canvas["sticks"]
    before = c.coords(c.find_withtag("range")[0])
    eapp.v["sticks"]["left_end"].set(32)                  # the range drawing follows
    after = c.coords(c.find_withtag("range")[0])
    assert after[2] - after[0] < before[2] - before[0]


def underlined(t):
    return any(t.type(i) == "line" and t.itemcget(i, "fill") == theme.ACCENT for i in t.find_all())


def test_led_theme_tabs(eapp):
    tab, _name = eapp.theme_tabs[3]
    click(eapp, tab)
    assert eapp.v["theme"].get() == 3
    assert underlined(tab) and not underlined(eapp.theme_tabs[2][0])


# ---------------------------------------------------------------- profiles
def test_profile_rows_open_their_slot(eapp):
    eapp.show("profiles")
    r = eapp.slot_rows[1]
    click(eapp, r, "<Enter>")
    assert r.itemcget("bg", "fill") == theme.ROW_HOVER
    click(eapp, r, "<Leave>")
    assert r.itemcget("bg", "fill") == theme.BG
    eapp.v["name"].set("changed")
    click(eapp, r)
    assert eapp.slot == 1 and eapp.page == "buttons"
    assert eapp.doc["slots"][0]["name"] == "changed"          # gathered before switching
    assert row_text(eapp, 0) == "changed" and row_text(eapp, 2) == "Vazio"


def test_slot_menu_rename_toggle_and_restore(eapp, monkeypatch):
    eapp.show("profiles")
    menus = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y: menus.append(self))
    click(eapp, eapp.slot_menus[2])
    menu = menus[-1]
    assert [menu.entrycget(i, "label") for i in range(3)] == ["Renomear", "Ativar", "Restaurar padrões"]
    menu.invoke(1)                                            # turn slot 3's custom profile on
    assert eapp.slot == 2 and eapp.v["enabled"].get() and row_text(eapp, 2) == "Perfil 3"
    menu = eapp.slot_menu(2)
    assert menu.entrycget(1, "label") == "Desativar"
    menu.invoke(0)                                            # rename in place
    entry = eapp.rename_entry
    entry.delete(0, "end")
    entry.insert(0, "Racing")
    click(eapp, entry, "<Return>")
    assert eapp.rename_entry is None and row_text(eapp, 2) == "Racing"
    eapp.v["keys"]["A"].set("B")
    eapp.slot_menu(2).invoke(2)                               # restore its defaults
    assert eapp.v["keys"]["A"].get() == "A" and "Padrões" in eapp.status.cget("text")


def test_slot_label_without_a_config(app):
    doc, app.doc = app.doc, None
    try:
        assert app.slot_label(1) == ("Perfil 2", False)
    finally:
        app.doc = doc


# ---------------------------------------------------------------- firmware and settings dialog
def test_firmware_page(eapp):
    eapp.show("firmware")
    assert eapp.fw_name.cget("text") == eapp.model.name and "1.10" in eapp.fw_label.cget("text")
    back = eapp.pages["firmware"].winfo_children()[0].winfo_children()[0]
    click(eapp, back)
    assert eapp.page == "home"


def test_settings_dialog_tabs_and_close(app):
    app.open_settings()
    assert app.dialog.winfo_manager() == "place"
    tab, frame = app.dialog_tabs["about"]
    click(app, tab)
    assert frame.winfo_manager() == "pack" and app.dialog_tabs["general"][1].winfo_manager() == ""
    assert tab.cget("bg") == theme.ACCENT_DEEP
    app.settings_tab("general")
    assert app.skin_row.winfo_manager() == "pack"            # no official renders here: the drawing's colour
    close = next(w for w in walk(app.dialog) if isinstance(w, tk.Label) and w.cget("text") == "✕")
    click(app, close)
    assert app.dialog.winfo_manager() == ""


# ---------------------------------------------------------------- slots
def test_select_slot_variants(mk):
    a = mk(cfg_with(0))
    a.doc = None
    a.select_slot(2)                       # doc None: no gather, no load
    assert a.slot == 2
    a = mk(cfg_with(0))
    a.select_slot(1, gather=False)
    assert a.slot == 1 and a.profile_note.cget("text")


def test_refresh_slots_cases(app):
    doc = app.doc
    app.doc, app.slot = None, 0
    app.active_slot = 1
    app.refresh_slots()                                     # no doc: no banner, but rows and subtitle
    assert slot_states(app) == ("", "") and active_row(app) == 1
    assert app.home_sub.cget("text") == "Perfil ativo no controle: 2"
    app.doc = doc
    app.active_slot = None
    app.refresh_slots()
    assert slot_states(app) == ("", "") and app.home_sub.cget("text") == "" and active_row(app) is None
    app.active_slot = 0                                     # editing the active profile
    app.refresh_slots()
    assert slot_states(app) == ("", "") and active_row(app) == 0
    assert any(app.slot_icon.itemcget(i, "fill") == theme.ACCENT_DEEP for i in app.slot_icon.find_all())
    app.active_slot = 2                                     # another custom profile is active
    app.refresh_slots()
    assert slot_states(app) == ("pack", "pack")
    assert "no Perfil 3" in app.banner_text.cget("text") and "Perfil 1" in app.banner_text.cget("text")
    app.active_slot = 3                                     # default profile: no button to switch to
    app.refresh_slots()
    assert slot_states(app) == ("pack", "")
    assert "padrão" in app.banner_text.cget("text") and app.home_sub.cget("text").endswith("padrão")
    app.active_slot = 1
    app.refresh_slots()
    assert slot_states(app) == ("pack", "pack")
    click(app, app.banner_btn)                              # "Editar o perfil ativo"
    assert app.slot == 1 and app.banner.winfo_manager() == ""
