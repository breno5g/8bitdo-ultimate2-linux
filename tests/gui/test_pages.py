"""pages mixin: layout helpers, home, Profiles, Firmware, the settings header and pages, the function picker, the
Settings dialog, navigation and the profile banner. Pages are placed at the official app's coordinates."""
import sys
import tkinter as tk

import pytest

from ultimate2 import models
from ultimate2.gui import catalog, pages, theme, widgets

from .conftest import active_row, cfg_with, click, make_app, row_text, slot_states, smooth_key, texts, walk


def placed(w):
    return w.winfo_manager() == "place"


# ---------------------------------------------------------------- helpers
def test_font(app):
    assert app.font(10) == (theme.FAMILY, 10, "normal")
    assert app.font(9, "bold")[2] == "bold"


def test_put_and_text_use_the_official_coordinates(app, scratch):
    lbl = app.text(scratch, "x", 10, 20, 19, theme.FG, "center")
    info = lbl.place_info()
    assert (int(info["x"]), int(info["y"]), info["anchor"]) == (round(10 * app.s), round(20 * app.s), "center")
    assert lbl.cget("font") and lbl.cget("fg") == theme.FG


def test_button_click_hover_and_primary(app, scratch):
    hits = []
    b = app.button(scratch, "x", lambda: hits.append(1))
    click(app, b)
    assert hits == [1] and isinstance(b, widgets.Pill)
    click(app, b, "<Enter>")
    assert b.fill == theme.TILE_HI
    click(app, b, "<Leave>")
    assert b.fill == theme.PANEL
    p = app.button(scratch, "p", lambda: None, primary=True)
    assert p.fill == theme.ACCENT_DEEP and p.fg == theme.FG and p.hover == "#33799b"


def test_panel_grows_with_its_content(app, scratch):
    inner = app.panel(scratch, 0, 0, 100, 40)
    tk.Label(inner, text="x", height=8).pack()
    app.update()
    click(app, inner, "<Configure>")                     # withdrawn window: fit by hand
    canvas = inner.master
    assert inner.cget("bg") == theme.PANEL and int(canvas["height"]) > inner.winfo_reqheight()
    assert canvas.itemcget("bg", "fill") == theme.PANEL                 # the rounded background


def test_column_helpers(app, scratch):
    col = app.column(scratch, 300)
    assert isinstance(col.master.master, widgets.ScrollColumn)
    x, top, w, h = pages.COLUMN
    assert int(col.master.master.place_info()["height"]) == round(h * app.s)
    a, b = tk.IntVar(master=app, value=16), tk.IntVar(master=app, value=128)
    r = app.range_at(col, 50, a, b, 128, start_min=16)
    assert (r.lo, r.hi, r.start_min) == (0, 128, 16) and r.fmt(16) == "0" and r.fmt(128) == "100"
    r2 = app.range_at(col, 50, a, b, 255)                # no minimum: 0-255 shown as 0-100
    assert r2.fmt(255) == "100" and r2.fmt(0) == "0"
    assert int(r.place_info()["y"]) == round((50 - int(widgets.Slider.TRACK_Y)) * app.s)
    sl = app.slider_at(col, 50, tk.IntVar(master=app, value=2), 0, 5, ticks=True)
    assert sl.ticks
    left, right = tk.BooleanVar(master=app), tk.BooleanVar(master=app)
    app.toggle_pair(col, "Invert", 100, left, right)
    pair = [w for w in walk(col) if isinstance(w, widgets.Toggle)]
    click(app, pair[1])
    assert right.get() and not left.get()
    assert [w.cget("text") for w in walk(col) if isinstance(w, tk.Label)] == ["Invert", "L", "R"]


def test_back_link_square_tile_and_gear(app, scratch):
    hits = []
    back = app.back_link(scratch, "Back", lambda: hits.append("back"))       # no official arrow: a drawn one
    bg = back.find_all()[0]
    click(app, back, "<Enter>")
    assert back.itemcget(bg, "fill") == theme.TILE_HI
    click(app, back, "<Leave>")
    assert back.itemcget(bg, "fill") == theme.BG and "Back" in texts(back)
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
    assert placed(app.dialog)
    app.close_settings()


# ---------------------------------------------------------------- the official pictures
def test_official_icons_are_used(oapp):
    a = oapp
    back = a.back_btn                                    # the official arrow, its grey square on hover
    arrow = back.find_all()[0]
    assert back.type(arrow) == "image"
    normal = back.itemcget(arrow, "image")
    click(a, back, "<Enter>")
    assert back.itemcget(arrow, "image") != normal
    click(a, back, "<Leave>")
    assert back.itemcget(arrow, "image") == normal
    for c in a.home_buttons + [a.fw_cards[0], a.fw_cards[1]]:
        assert any(c.type(i) == "image" for i in c.find_all())
    help_ = next(w for w in a.pages["home"].winfo_children() if isinstance(w, tk.Canvas) and w.cget("cursor") == "hand2"
                 and w not in a.home_buttons and w.find_all() and w.type(w.find_all()[0]) == "image")
    assert help_
    assert not a.skin_row.winfo_manager()                # no drawing colour with the official renders
    assert placed(a.view_row)
    a.show("buttons")
    for key in a.tiles:
        assert a.tiles[key].type(a.tiles[key].find_all()[0]) == "image"
    a.show("profiles")
    assert a.slot_rows[0].type(a.slot_rows[0].find_all()[1]) == "image"
    a.open_picker("A")                                   # the picker's own glyphs, white on hover
    cell = a.map_chips[0].winfo_children()[0]
    first = cell.itemcget(cell.find_all()[0], "image")
    click(a, cell, "<Enter>")
    assert cell.itemcget(cell.find_all()[0], "image") != first
    click(a, cell, "<Leave>")


def test_without_pillow_shapes_replace_the_pictures(monkeypatch, renders, icons):
    """No Pillow: no official pictures and every antialiased shape drawn by the canvas instead."""
    monkeypatch.setitem(sys.modules, "PIL", None)
    a = make_app(monkeypatch)
    try:
        m = a.slot_menus[0]
        assert [m.type(i) for i in m.find_all()][:3] == ["oval"] * 3              # the ••• dots
        a.map_view("back")
        b, _text = a.view_btns["back"]
        assert b.type(b.find_all()[0]) == "polygon"
        assert a.fw_cards[0].type(a.fw_cards[0].find_all()[0]) == "polygon"
        a.show("picker")
        a.sel_btn = "A"
        a.map_choice.set("A")
        cell = a.map_chips[0].winfo_children()[0]
        assert [cell.type(i) for i in cell.find_all()] == ["text", "oval"]      # glyph name and the current dot
        c = a.page_canvas["sticks"]
        it = a.overlay_items[c]["L3"]
        assert c.type(it["mark"]) == "oval"
    finally:
        a.destroy()


# ---------------------------------------------------------------- home
def test_home_tiles_open_their_pages(app):
    profiles, firmware = app.home_buttons
    for tile, page in ((profiles, "profiles"), (firmware, "firmware")):
        app.show("home")
        click(app, tile)
        assert app.page == page and placed(app.pages[page])
        assert app.settings.winfo_manager() == "" and app.pages["home"].winfo_manager() == ""


def test_home_help_opens_the_docs(app, monkeypatch):
    opened = []
    monkeypatch.setattr(pages.webbrowser, "open", opened.append)
    help_ = next(w for w in app.pages["home"].winfo_children()
                 if isinstance(w, tk.Canvas) and "?" in texts(w))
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
        assert label_color(t) == theme.SUBTLE
        click(app, t)
        assert placed(app.pages[key]) and app.page == key and placed(app.settings)
        assert app.pages["home"].winfo_manager() == ""
        assert label_color(t) == theme.ACCENT and any(t.type(i) == "line" for i in t.find_all())   # underline
    weights = {key: next(t.itemcget(i, "font") for i in t.find_all() if t.type(i) == "text") for key, t in app.tiles.items()}
    assert "bold" in weights["gyro"] and "bold" not in weights["sticks"]                # Motion's label is bold


def test_layout_tabs_hides_the_missing_pages(app):
    app.layout_tabs(["buttons", "sticks"])
    assert placed(app.tiles["sticks"]) and not placed(app.tiles["gyro"])
    assert float(app.tiles["sticks"].place_info()["x"]) > float(app.tiles["buttons"].place_info()["x"])
    app.layout_tabs([key for _t, key in catalog.sections(app.model)])


def test_back_link_goes_to_the_profiles(app):
    app.show("sticks")
    click(app, app.back_btn)
    assert app.page == "profiles" and app.settings.winfo_manager() == "" and app.pages["sticks"].winfo_manager() == ""


def picker_cell(app, fn):
    return next(c for c in app.map_chips[0].winfo_children() if fn in texts(c))


def test_picker_sets_the_function_and_returns(eapp):
    eapp.show("buttons")
    eapp.open_picker("B")
    assert eapp.page == "picker" and eapp.sel_btn == "B" and not eapp.picker_all
    assert eapp.picker_shown == catalog.OFFICIAL_ORDER                   # the official app's functions first
    rt = picker_cell(eapp, "RT")
    click(eapp, rt, "<Enter>")
    assert rt.itemcget(rt.find_all()[0], "fill") == theme.FG
    click(eapp, rt, "<Leave>")
    click(eapp, rt)
    assert eapp.v["keys"]["B"].get() == "RT" and eapp.page == "buttons"
    back = eapp.pages["picker"].winfo_children()[0]
    eapp.open_picker("A")
    click(eapp, back)
    assert eapp.page == "buttons" and eapp.v["keys"]["A"].get() == "A"


def test_picker_shows_the_other_functions_on_request(eapp):
    eapp.open_picker("A")
    assert eapp.more_link.cget("text") == "Mais funções" and placed(eapp.more_link)
    click(eapp, eapp.more_link)
    assert eapp.picker_all and set(catalog.OFFICIAL_ORDER) < set(eapp.picker_shown)
    assert eapp.more_link.cget("text") == "Menos funções"
    assert "LS_Up" not in eapp.picker_shown              # the Ultimate 2 ignores stick directions: not offered
    click(eapp, picker_cell(eapp, "Auto"))
    eapp.open_picker("A")                                # its function is one of the others: they show at once
    assert eapp.picker_all and eapp.v["keys"]["A"].get() == "TurboAuto"
    eapp.v["keys"]["A"].set("A")
    eapp.open_picker("A")
    assert not eapp.picker_all


def test_picker_without_other_functions_has_no_link(eapp, monkeypatch):
    monkeypatch.setitem(catalog.PICKER_ORDER, eapp.model.key, list(catalog.OFFICIAL_ORDER))
    monkeypatch.setattr(pages, "PICKER_ORDER", catalog.PICKER_ORDER)
    eapp.build_map_chips(True)
    assert not eapp.picker_all and not placed(eapp.more_link)


def dot_ink(cell):
    """Colour of the dot under a picker glyph (an antialiased picture), or None."""
    dots = [i for i in cell.find_all() if cell.type(i) == "image"]
    return smooth_key(cell, dots[0])[2] if dots else None


def test_extras_press_several_functions_at_once(eapp):
    """L4/R4/PL/PR of an Ultimate 2: the switch marks functions, OK writes them joined by "+" (upstream PR #24)."""
    eapp.v["keys"]["P1"].set("A")
    eapp.open_picker("P1")
    assert placed(eapp.combo_row) and not eapp.map_combo.get() and not placed(eapp.combo_ok)
    widgets_ = [w for w in eapp.combo_row.winfo_children() if isinstance(w, widgets.Toggle)]
    click(eapp, widgets_[0])                                     # the switch
    assert eapp.map_combo.get() and eapp.combo_pick == {"A"} and not eapp.picker_all
    assert placed(eapp.combo_ok) and placed(eapp.combo_cancel) and not placed(eapp.more_link)
    a = picker_cell(eapp, "A")
    assert a.itemcget(a.find_all()[0], "fill") == theme.ACCENT and dot_ink(a) == theme.ACCENT
    click(eapp, picker_cell(eapp, "RB"))
    click(eapp, picker_cell(eapp, "B"))
    assert eapp.combo_pick == {"A", "B", "RB"} and eapp.page == "picker"            # marking stays on the page
    assert texts(eapp.combo_show) == ["A", "+", "B", "+", "RB"]       # the protocol's order, not the clicks'
    home = picker_cell(eapp, "♥")                                     # Home cannot be combined: dimmed, ignored
    click(eapp, home, "<Enter>")
    assert home.itemcget(home.find_all()[0], "fill") == theme.BTN_OFF_FG and home.cget("cursor") == ""
    click(eapp, home)
    assert eapp.combo_pick == {"A", "B", "RB"}
    assert eapp.combo_ok.fill == theme.ACCENT_DEEP
    click(eapp, eapp.combo_ok)
    assert eapp.v["keys"]["P1"].get() == "A+B+RB" and eapp.page == "buttons"
    eapp.open_picker("P1")                                       # a combo opens with the switch on
    assert eapp.map_combo.get() and eapp.combo_pick == {"A", "B", "RB"}
    eapp.v["keys"]["P1"].set("A")


def test_combo_switch_off_cancel_and_nothing_marked(eapp):
    eapp.v["keys"]["P3"].set("X+Y")
    eapp.open_picker("P3")
    click(eapp, picker_cell(eapp, "X"))
    click(eapp, picker_cell(eapp, "Y"))
    assert not eapp.combo_pick and texts(eapp.combo_show) == ["Escolha as funções que o botão vai apertar juntas"]
    assert eapp.combo_ok.fill == theme.BTN_OFF and eapp.combo_ok.fg == theme.BTN_OFF_FG
    click(eapp, eapp.combo_ok)                                   # nothing marked: OK does nothing
    assert eapp.page == "picker" and eapp.v["keys"]["P3"].get() == "X+Y"
    eapp.map_combo.set(False)                                    # off: the marks are dropped, one function per click
    assert eapp.combo_pick == {"X", "Y"} and not placed(eapp.combo_ok) and placed(eapp.more_link)
    assert dot_ink(picker_cell(eapp, "X")) == dot_ink(picker_cell(eapp, "Y")) == theme.FG     # each of the combo's
    eapp.map_combo.set(True)
    click(eapp, picker_cell(eapp, "B"))
    click(eapp, eapp.combo_cancel)
    assert eapp.page == "buttons" and eapp.v["keys"]["P3"].get() == "X+Y"
    eapp.open_picker("A")                                        # the face buttons have no switch
    assert not placed(eapp.combo_row) and not eapp.map_combo.get()
    eapp.v["keys"]["P3"].set("None")


def test_combo_picker_with_the_official_glyphs(oapp):
    """Marked: the accent glyph; cannot be combined: the picker glyph dimmed; under the grid the glyphs' ink."""
    a = oapp
    a.v["keys"]["P2"].set("None")
    a.open_picker("P2")
    a.map_combo.set(True)
    a.picker_click("A", None)
    cell = a.map_chips[0].winfo_children()[a.picker_shown.index("A")]
    assert cell.itemcget(cell.find_all()[0], "image") == str(a.image("glyph-A-selection", 56))
    home = a.map_chips[0].winfo_children()[a.picker_shown.index("Home")]
    assert home.itemcget(home.find_all()[0], "image") == str(a.image("pick-Home-normal", 56, .53))
    c = a.combo_show
    assert [c.itemcget(i, "image") for i in c.find_all()] == [str(a.image("glyph-A-selection", 45, ink=True))]


def test_map_choice_sets_selected_key(eapp):
    eapp.select_button("B")
    eapp.map_choice.set("RT")
    assert eapp.v["keys"]["B"].get() == "RT"


def test_map_view_switches_front_and_back(app):
    app.map_view("back")
    assert placed(app.map_back) and app.map_canvas.winfo_manager() == ""
    b, _text = app.view_btns["back"]
    assert app.page_canvas["buttons"] is app.map_back and smooth_key(b, b.find_all()[0])[1] == theme.ACCENT_DEEP
    app.map_view("front")
    assert placed(app.map_canvas) and app.page_canvas["buttons"] is app.map_canvas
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
    assert len(ranges) == 2 and ranges[0].start is eapp.v["sticks"]["left_start"] and ranges[0].start_min == 16
    assert len([w for w in walk(eapp.pages["rumble"]) if isinstance(w, widgets.Slider) and w.ticks]) == 2


def test_rumble_and_gyro_extras(eapp):
    eapp.show_xr(False)
    assert not placed(eapp.xr_card)
    eapp.show_xr(True)
    assert placed(eapp.xr_card)
    eapp.v["gyro_type"].set(1)                          # mapped: activation, button, sensitivity and dead zone
    assert eapp.gyro_more.winfo_manager() == "pack"
    eapp.v["gyro_type"].set(0)
    assert eapp.gyro_more.winfo_manager() == ""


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
    assert row_text(eapp, 0) == "changed" and row_text(eapp, 2) == "Null"       # an empty slot, like the official
    eapp.select_slot(0)
    eapp.v["name"].set("")
    assert row_text(eapp, 0) == "Perfil 1" and eapp.slot_name.cget("text") == "Perfil 1"     # no name: its number


def test_profiles_backup_and_restore(eapp, monkeypatch):
    calls = []
    monkeypatch.setattr(eapp, "restore", lambda: calls.append("restore"))
    backup, restore = eapp.backup_buttons
    click(eapp, restore)
    assert calls == ["restore"] and isinstance(backup, widgets.Pill)


def test_slot_label_without_a_config(app):
    doc, app.doc = app.doc, None
    try:
        assert app.slot_label(1) == ("Perfil 2", False)
    finally:
        app.doc = doc


# ---------------------------------------------------------------- firmware and settings dialog
def test_firmware_page(eapp):
    eapp.show("firmware")
    assert eapp.fw_name.cget("text") == f"{eapp.model.name} Controller" and "1.10" in eapp.fw_label.cget("text")
    assert placed(eapp.fw_cards[1])                          # the Ultimate 2's receiver has its own card
    eapp.set_model(models.ULTIMATE_BT)
    assert not placed(eapp.fw_cards[1])
    eapp.set_model(models.ULTIMATE2)
    back = eapp.pages["firmware"].winfo_children()[0]
    click(eapp, back)
    assert eapp.page == "home"


def test_settings_dialog_tabs_and_close(app):
    app.open_settings()
    assert placed(app.dialog) and app.dialog.find_withtag("shade")          # the dimmed window behind it
    tab, frame = app.dialog_tabs["about"]
    click(app, tab)
    assert placed(frame) and app.dialog_tabs["general"][1].winfo_manager() == ""
    assert tab.cget("bg") == theme.ACCENT_DEEP and "Dispositivo" in app.info_label.cget("text")
    app.settings_tab("general")
    assert placed(app.skin_row)                              # no official renders here: the drawing's colour
    close = next(w for w in walk(app.dialog) if isinstance(w, tk.Label) and w.cget("text") == "✕")
    click(app, close)
    assert app.dialog.winfo_manager() == ""


def test_settings_dialog_without_pillow_has_a_plain_background(app, monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)
    app.open_settings()
    assert placed(app.dialog) and not app.dialog.find_withtag("shade")
    app.close_settings()


# ---------------------------------------------------------------- navigation and slots
def test_preview_only_keeps_the_home_page(app):
    app.show("sticks")
    app.set_preview_only(True)
    try:
        assert app.page == "home" and all(b.cget("state") == "disabled" for b in app.home_buttons)
        app.show("sticks")                               # out of reach
        app.select_slot(2)
        assert app.page == "home" and app.slot != 2
    finally:
        app.set_preview_only(False)
    app.set_preview_only(True)                           # already home: stays there
    app.set_preview_only(False)
    assert all(b.cget("state") == "normal" for b in app.home_buttons)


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
    app.refresh_slots()                                     # no doc: no banner, but the rows
    assert slot_states(app) == ("", "") and active_row(app) == 1
    app.doc = doc
    app.active_slot = None
    app.refresh_slots()
    assert slot_states(app) == ("", "") and active_row(app) is None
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
    assert "padrão" in app.banner_text.cget("text")
    app.active_slot = 1
    app.refresh_slots()
    assert slot_states(app) == ("pack", "pack")
    click(app, app.banner_btn)                              # "Editar o perfil ativo"
    assert app.slot == 1 and app.banner.winfo_manager() == ""


BT_TEXT = ("Controle conectado pelo Bluetooth, que não permite ler nem gravar a configuração. Mostrando a última "
           "configuração lida pelo cabo, em 05/12/2026 10:00 (somente leitura); é a que vale no Bluetooth. Para mudar, "
           "ligue o cabo USB com a chave em D. Bateria: 77%.")


@pytest.mark.parametrize("act, extra", [(1, ()), (3, ()), (1, ("conflict",)), (None, ("btinfo",)),
                                        (None, ("dinput_info",))])       # profile banner with and without its button
@pytest.mark.parametrize("page", ["home", "profiles", "firmware", "picker", "buttons", "leds"])
def test_notices_float_clear_of_the_controls(app, page, act, extra):
    """The notices cover none of the open page's controls (gear, back link, tabs) and push nothing down."""
    if page == "leds" and extra == ("conflict",):
        pytest.skip("the X/D conflict is an Ultimate 2.4G notice, and it has no RGB tab")
    app.deiconify()                                         # geometry is only computed for a mapped window
    app.show(page)
    app.btinfo_text.configure(text=BT_TEXT)
    for name in extra:
        app.show_notice(getattr(app, name), True)
    app.active_slot = act
    app.refresh_slots()
    app.update()
    assert app.body.winfo_y() == 0

    def box(w):
        x, y = w.winfo_rootx(), w.winfo_rooty()
        return x, y, x + w.winfo_width(), y + w.winfo_height()
    nx0, ny0, nx1, ny1 = box(app.notices)
    shown = app.settings if page in app.tiles else app.pages[page]
    for w in walk(shown):
        if w["cursor"] == "hand2" and w.winfo_viewable():
            x0, y0, x1, y1 = box(w)
            assert x1 <= nx0 or x0 >= nx1 or y1 <= ny0 or y0 >= ny1, w


def test_notices_hide_when_none_is_left(app):
    app.active_slot = 3
    app.refresh_slots()
    app.show_notice(app.conflict, True)
    assert app.notices.winfo_manager() == "place"
    app.show_notice(app.conflict, False)
    app.active_slot = app.slot
    app.refresh_slots()
    assert app.notices.winfo_manager() == ""


@pytest.mark.parametrize("key", [k for _t, k in catalog.SECTIONS])
def test_every_settings_page_shows_under_the_header(app, key):
    app.show(key)
    info = app.pages[key].place_info()
    assert int(info["y"]) == round(pages.PAGE_TOP * app.s) and placed(app.settings)
