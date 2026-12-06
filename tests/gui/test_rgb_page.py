"""rgb_page: the RGB tab (Default / Custom tabs, the rings on the picture, the colour editor)."""
import re
from types import SimpleNamespace

import pytest

from ultimate2 import config
from ultimate2.gui import rgb_page, theme
from ultimate2.gui.drawing import hsv_to_hex, mix

from .conftest import click, fire, leds_canvas, pump

COLORS = {"dyn_color": "#ff0000", "dyn_bg": "#0000ff", "hot_color": "#00ff00", "hot_bg": "#000000",
          **{f"single{i}": f"#1000{i:02x}" for i in range(24)}}


@pytest.fixture
def rgb(eapp):
    """The RGB tab open on Custom with nothing picked and known colours."""
    eapp.show("leds")
    eapp.colors.update(COLORS)
    eapp.led_sync = False
    eapp.led_row = "color"
    eapp.v["theme"].set(4)
    eapp.led_clear()
    return eapp


def items(app):
    c = leds_canvas(app)
    return c, next(l for cv, l in app.led_items if cv is c)


def rings(app):
    """The colours the rings were last drawn with."""
    return list(app._rings_state[0])


def marks(app):
    """The LEDs the rings were last drawn with a rim on."""
    return set(app._rings_state[2])


def own(i):
    return COLORS[f"single{i}"]


def texts(app):
    v = app.rgb_view
    return [v.itemcget(i, "text") for i in v.find_all() if v.type(i) == "text"]


def tab_text(app, custom):
    c = app.rgb_panel
    return c.itemcget(c.find_withtag(f"tab{int(custom)}-text")[0], "fill")


def run(app, script, **subs):
    """Run a bound script with chosen event fields (``state=4``: Ctrl held)."""
    for field, code in (("state", "%s"), ("x", "%x"), ("y", "%y")):
        script = script.replace(code, str(subs.get(field, 0)))
    app.tk.eval(re.sub(r"%.", "0", script))
    app.update()


def press(app, widget, tag, seq="<Button-1>", **subs):
    """Run a canvas tag's handler."""
    run(app, widget.tag_bind(tag, seq), **subs)


def mouse(app, seq, **subs):
    """Run the panel's own mouse binding (the drags on the wheel and the bar)."""
    run(app, app.rgb_view.bind(seq), **subs)


@pytest.fixture
def saves(rgb, monkeypatch):
    """The saves asked for (``changed`` calls)."""
    got = []
    monkeypatch.setattr(rgb, "changed", lambda *a: got.append(a))
    return got


# ---------------------------------------------------------------- tabs and effects
def test_custom_tab_without_a_pick_is_the_short_panel(rgb):
    s = rgb.s
    assert int(rgb.rgb_panel.cget("height")) == int(rgb_page.SHORT * s)
    assert texts(rgb) == ["Sincronizar RGB esquerdo/direito"]
    assert tab_text(rgb, True) == theme.ACCENT and tab_text(rgb, False) == theme.RGB_FG
    assert rings(rgb) == [own(i) for i in range(24)] and marks(rgb) == set()     # the LEDs' colours


def test_tabs_switch_the_theme_and_brighten_under_the_pointer(rgb, fake):
    c = rgb.rgb_panel
    fire(rgb, c, "tab1", "<Enter>")                       # the open tab stays as it is
    assert tab_text(rgb, True) == theme.ACCENT and c.cget("cursor") == ""
    fire(rgb, c, "tab0", "<Enter>")
    assert tab_text(rgb, False) == theme.FG and c.cget("cursor") == "hand2"
    fire(rgb, c, "tab0", "<Leave>")
    assert tab_text(rgb, False) == theme.RGB_FG and c.cget("cursor") == ""
    rgb.led_effect.set(3)
    fire(rgb, c, "tab0")
    pump(rgb, lambda: fake.theme == 3 and not rgb.busy)
    assert rgb.v["theme"].get() == 3 and tab_text(rgb, False) == theme.ACCENT
    fire(rgb, c, "tab1")
    pump(rgb, lambda: fake.theme == 4 and not rgb.busy)
    assert rgb.v["theme"].get() == 4


def test_effect_list_sets_the_theme_and_follows_the_controller(rgb, fake):
    rgb.led_effect.set(3)
    rgb.show_tab(False)
    assert rgb.effect_box.labels == {5: "Desligado", 3: "Rastro RGB", 2: "Fundo RGB"}
    rgb.led_effect.set(2)                                 # chosen in the list: the controller switches
    pump(rgb, lambda: fake.theme == 2 and not rgb.busy)
    assert rgb.v["theme"].get() == 2
    rgb.v["theme"].set(5)                                 # read from the controller: the list follows
    assert rgb.led_effect.get() == 5
    rgb.v["theme"].set(4)                                 # Custom: the list keeps its effect
    assert rgb.led_effect.get() == 5
    rgb.led_effect.set(3)                                 # chosen while Custom is open: kept for the Default tab
    assert rgb.v["theme"].get() == 4
    rgb.show_tab(False)
    assert rgb.v["theme"].get() == 3


def test_off_shows_black_rings_and_no_editor(rgb):
    rgb.v["theme"].set(5)
    assert rgb.rgb_key() is None and int(rgb.rgb_panel.cget("height")) == int(rgb_page.SHORT * rgb.s)
    assert rings(rgb) == [theme.RGB_OFF] * 24 and texts(rgb) == []


def test_tracing_shows_speed_two_colour_rows_and_its_colour_on_the_rings(rgb):
    rgb.v["hot_speed"].set(7)
    rgb.v["theme"].set(3)
    assert int(rgb.rgb_panel.cget("height")) == int(rgb_page.TALL * rgb.s)
    shown = texts(rgb)
    assert shown[:3] == ["Velocidade", "7", "Padrão"] and "Cor" in shown and "Fundo" in shown
    assert rings(rgb) == ["#00ff00"] * 24 and rgb.rgb_key() == "hot_color"
    assert rgb.rgb_fields["hex"].get() == "00FF00"
    rgb.v["hot_speed"].set(12)                            # the number follows the slider
    assert "12" in texts(rgb)


def test_background_rgb_edits_its_colour_or_its_background(rgb, fast):
    rgb.v["theme"].set(2)
    assert "Velocidade" not in texts(rgb) and rgb.rgb_key() == "dyn_color"
    v = rgb.rgb_view
    fire(rgb, v, "row-bg")                                # the Background row: the wheel edits that colour
    assert rgb.rgb_key() == "dyn_bg" and rgb.rgb_fields["hex"].get() == "0000FF"
    rgb.pick_rgb("#123456")
    assert rgb.colors["dyn_bg"] == "#123456" and rgb.colors["dyn_color"] == "#ff0000"
    assert rings(rgb) == ["#ff0000"] * 24                # the rings show the effect's colour
    fire(rgb, v, "row-color")
    assert rgb.rgb_key() == "dyn_color"
    pump(rgb, lambda: "Salvo" in rgb.status.cget("text") and not rgb.busy)


# ---------------------------------------------------------------- LEDs on the picture
def test_click_picks_one_led_and_ctrl_adds_or_removes(rgb):
    c, arcs = items(rgb)
    press(rgb, c, arcs[3])
    assert rgb.led_sel == {3} and rgb.led_last == 3 and marks(rgb) == {3} and rings(rgb)[3] == own(3)
    assert int(rgb.rgb_panel.cget("height")) == int(rgb_page.TALL * rgb.s) and rgb.rgb_fields["hex"].get() == "100003"
    press(rgb, c, arcs[15], state=4)                      # Ctrl: added
    assert rgb.led_sel == {3, 15} and rgb.led_last == 15
    press(rgb, c, arcs[3], state=4)                       # Ctrl on a picked one: removed, the last stays
    assert rgb.led_sel == {15} and rgb.led_last == 15
    press(rgb, c, arcs[3], state=4)
    press(rgb, c, arcs[3], state=4)
    press(rgb, c, arcs[15], state=4)                      # the last one removed: the editor shows another
    assert rgb.led_sel == set() and rgb.led_last is None
    press(rgb, c, arcs[1])
    press(rgb, c, arcs[2], state=4)
    press(rgb, c, arcs[2], state=4)
    assert rgb.led_sel == {1} and rgb.led_last == 1
    press(rgb, c, arcs[9])                                # a plain click: that one alone
    assert rgb.led_sel == {9}


def test_removing_the_last_shown_led_shows_the_lowest_left(rgb):
    for i in (5, 8, 11):
        rgb.led_click(i, ctrl=True)
    rgb.led_click(11, ctrl=True)
    assert rgb.led_sel == {5, 8} and rgb.led_last == 5


def test_click_on_the_default_tab_opens_custom(rgb, fake):
    rgb.led_click(4)
    rgb.v["theme"].set(3)
    rgb.led_click(6, ctrl=True)                           # a new pick: the old one is dropped
    pump(rgb, lambda: fake.theme == 4 and not rgb.busy)
    assert rgb.v["theme"].get() == 4 and rgb.led_sel == {6}


def test_hover_brightens_an_led_with_the_hand_cursor(rgb):
    c, arcs = items(rgb)
    fire(rgb, c, arcs[2], "<Enter>")
    assert rings(rgb)[2] == mix(own(2), theme.FG, .3) and c.cget("cursor") == "hand2"
    fire(rgb, c, arcs[2], "<Leave>")
    assert rings(rgb)[2] == own(2) and c.cget("cursor") == ""


def test_rings_are_pictures_under_invisible_arcs(rgb):
    c, arcs = items(rgb)
    pics = c.find_withtag("rings")
    assert len(pics) == 2 and all(c.itemcget(a, "outline") == "" for a in arcs)
    order = c.find_all()
    assert order.index(pics[0]) < order.index(arcs[0]) and order.index(pics[1]) < order.index(arcs[12])  # arcs on top
    assert float(c.itemcget(arcs[0], "extent")) == 27.5                   # Custom: 12 segments
    shown = [c.itemcget(p, "image") for p in pics]
    rgb.paint_rings()                                     # nothing changed: not drawn again
    assert [c.itemcget(p, "image") for p in pics] == shown
    rgb.v["theme"].set(3)                                 # one ring, drawn on the same items (nothing blinks)
    assert float(c.itemcget(arcs[0], "extent")) == 30.5 and c.find_withtag("rings") == pics
    assert [c.itemcget(p, "image") for p in pics] != shown


def test_rings_without_pillow_colour_the_arcs(rgb, no_pillow):
    rgb._rings_state = None
    rgb.led_click(0)
    c, arcs = items(rgb)
    assert not c.find_withtag("rings") and c.itemcget(arcs[0], "outline") == theme.ACCENT
    assert c.itemcget(arcs[1], "outline") == own(1)


def test_escape_clears_the_pick_on_the_rgb_tab_only(rgb):
    rgb.led_click(3)
    rgb.show("buttons")
    click(rgb, rgb, "<Escape>")
    assert rgb.led_sel == {3}
    rgb.show("leds")
    click(rgb, rgb, "<Escape>")
    assert rgb.led_sel == set() and rgb.led_last is None


def test_sync_picks_the_matching_led_of_the_other_ring(rgb):
    rgb.led_click(2)
    fire(rgb, rgb.rgb_view, "sync")                       # the LEDs picked so far bring theirs
    assert rgb.led_sync and rgb.led_sel == {2, 14}
    rgb.led_click(20)
    assert rgb.led_sel == {20, 8}
    rgb.led_click(21, ctrl=True)
    assert rgb.led_sel == {20, 8, 21, 9}
    rgb.led_click(9, ctrl=True)
    assert rgb.led_sel == {20, 8}
    rgb.toggle_sync()
    assert not rgb.led_sync and rgb.led_sel == {20, 8}
    rgb.led_click(1)
    assert rgb.led_sel == {1}


# ---------------------------------------------------------------- the colour editor
def test_editing_paints_every_picked_led_and_saves(rgb, fake, fast):
    rgb.led_click(3)
    rgb.led_click(15, ctrl=True)
    fire(rgb, rgb.rgb_view, "preset2")
    assert rgb.colors["single3"] == rgb.colors["single15"] == rgb_page.PRESETS[2]
    assert rgb.colors["single4"] == "#100004"
    pump(rgb, lambda: "Salvo" in rgb.status.cget("text") and not rgb.busy)
    led = config.decode(bytes(fake.cfg))["slots"][0]["led_single"]["colors"]
    assert led[3].startswith(rgb_page.PRESETS[2]) and led[15].startswith(rgb_page.PRESETS[2])


def test_apply_without_a_target_does_nothing(rgb):
    before = dict(rgb.colors)
    rgb.apply_color("#ffffff")
    assert rgb.colors == before


def test_wheel_drag_previews_and_saves_on_release(rgb, saves, monkeypatch):
    rgb.led_click(0)
    rgb.pick_rgb("#808080")                               # a preset or a typed colour is saved at once
    assert len(saves) == 1
    cx, cy = rgb.wheel_centre
    r = rgb_page.KNOB_R * rgb.s
    monkeypatch.setattr(rgb.rgb_view, "gettags", lambda *_: ("wheel",))
    mouse(rgb, "<Button-1>", x=round(cx), y=round(cy - r))             # the top: red, full saturation
    hue, sat, val = rgb.rgb_hsv
    assert min(hue, 1 - hue) < .01 and sat == 1 and abs(val - .5) < .01
    assert rgb.colors["single0"] == hsv_to_hex(hue, sat, val) == rings(rgb)[0]          # previewed on the rings
    rgb.rgb_view.configure(cursor="hand2")
    fire(rgb, rgb.rgb_view, "wheel", "<Leave>")           # the handle moved under the pointer: the hand stays
    assert rgb.rgb_view.cget("cursor") == "hand2"
    mouse(rgb, "<B1-Motion>", x=round(cx + 3 * r), y=round(cy))        # right, far out: clamped
    assert abs(rgb.rgb_hsv[0] - .25) < .01 and rgb.rgb_hsv[1] == 1 and len(saves) == 1   # not saved while dragging
    mouse(rgb, "<ButtonRelease-1>")
    assert len(saves) == 2 and rgb.rgb_dragging is None
    mouse(rgb, "<ButtonRelease-1>")                       # a release with no drag: nothing
    mouse(rgb, "<B1-Motion>", x=0, y=0)
    assert len(saves) == 2
    mouse(rgb, "<Button-1>", x=round(cx), y=round(cy))                 # the middle: white
    assert rgb.rgb_hsv[1] < .02


def test_press_elsewhere_in_the_panel_drags_nothing(rgb, saves, monkeypatch):
    rgb.led_click(0)
    monkeypatch.setattr(rgb.rgb_view, "gettags", lambda *_: ("preset1",))
    mouse(rgb, "<Button-1>", x=10, y=10)
    mouse(rgb, "<B1-Motion>", x=20, y=20)
    mouse(rgb, "<ButtonRelease-1>")
    assert rgb.colors["single0"] == own(0) and not saves


def test_bar_drag_sets_the_brightness_and_keeps_the_hue(rgb, saves, monkeypatch):
    rgb.led_click(0)
    rgb.pick_rgb("#ff0000")
    monkeypatch.setattr(rgb.rgb_view, "gettags", lambda *_: ("bar",))
    mouse(rgb, "<Button-1>", x=round(rgb.bar_x0 + rgb_page.BAR_W * rgb.s / 2))
    assert abs(rgb.rgb_hsv[2] - .5) < .01 and rgb.colors["single0"][1:3] in ("7f", "80")
    mouse(rgb, "<B1-Motion>", x=-500)                     # black: hue and saturation are kept for the bar
    assert rgb.colors["single0"] == "#000000" and rgb.rgb_hsv[:2] == (0, 1)
    rgb.paint_rgb()
    assert rgb.rgb_hsv[:2] == (0, 1)
    mouse(rgb, "<B1-Motion>", x=5000)
    assert rgb.colors["single0"] == "#ff0000" and len(saves) == 1
    mouse(rgb, "<ButtonRelease-1>")
    assert len(saves) == 2


@pytest.mark.parametrize("field, text, color", [
    ("hex", "#00ff7f", "#00ff7f"), ("hex", "abc", "#100000"), ("hex", "zzzzzz", "#100000"),
    ("r", "300", "#ff0000"), ("g", "18", "#101200"), ("b", "-4", "#100000"), ("b", "x", "#100000"),
])
def test_typed_fields(rgb, field, text, color):
    rgb.deiconify()                                       # focus needs a mapped window
    try:
        rgb.led_click(0)
        e = rgb.rgb_entries[field]
        e.focus_force()
        rgb.update()
        rgb.rgb_fields[field].set(text)
        rgb.paint_rgb()                                   # what is being typed stays
        assert rgb.rgb_fields[field].get() == text
        click(rgb, e, "<Return>")
        assert rgb.colors["single0"] == color and rgb.rgb_fields["hex"].get() == color[1:].upper()
    finally:
        rgb.withdraw()


def test_leaving_a_field_applies_it(rgb):
    rgb.led_click(1)
    rgb.rgb_fields["g"].set("255")
    click(rgb, rgb.rgb_entries["g"], "<FocusOut>")
    assert rgb.colors["single1"] == "#10ff01"


def test_scrolling_moves_the_editor_and_its_bar(rgb):
    rgb.deiconify()
    rgb.led_click(0)
    rgb.update()
    v, c = rgb.rgb_view, rgb.rgb_panel
    bar = lambda: c.coords(c.find_withtag("scroll")[0])
    first = bar()
    for event in (SimpleNamespace(num=5, delta=0), SimpleNamespace(num=0, delta=-120)):
        rgb.scroll_rgb(event)
    assert v.canvasy(0) > 0 and bar()[1] > first[1]
    rgb.scroll_rgb(SimpleNamespace(num=4, delta=0))
    rgb.scroll_rgb(SimpleNamespace(num=0, delta=120))
    assert v.canvasy(0) == 0
    for _ in range(30):
        rgb.scroll_rgb(SimpleNamespace(num=5, delta=0))
    rgb.v["theme"].set(3)                                 # another layout starts at its top
    assert v.canvasy(0) == 0
    rgb.withdraw()


def test_speed_slider_draws_the_official_thumb(rgb, no_pillow):
    rgb.v["theme"].set(3)
    sp = rgb.speed
    sp.configure(width=300)
    sp.draw()
    assert [sp.type(i) for i in sp.find_all()] == ["line", "line", "oval"]
    assert sp.itemcget(sp.find_all()[2], "fill") == theme.RGB_KNOB


def test_without_pillow_the_panel_uses_plain_shapes(rgb, no_pillow):
    rgb.led_click(0)
    rgb.v["theme"].set(4)
    v = rgb.rgb_view
    kinds = {v.type(i) for i in v.find_all()}
    assert "image" not in kinds and {"oval", "rectangle"} <= kinds
    assert rgb.rgb_panel.type(rgb.rgb_panel.find_all()[0]) == "polygon"
    rgb.v["theme"].set(3)                                 # two rows, the speed slider
    rgb.speed.configure(width=300)
    rgb.speed.draw()
    assert "image" not in {v.type(i) for i in v.find_all()}


def test_sync_box_without_pillow(rgb, no_pillow):
    rgb.led_sync = True
    rgb.paint_rgb()
    box = [i for i in rgb.rgb_view.find_withtag("sync") if rgb.rgb_view.type(i) == "rectangle"]
    assert rgb.rgb_view.itemcget(box[0], "fill") == theme.ACCENT
    rgb.led_sync = False


def test_load_repaints_the_tab(rgb):
    rgb.led_click(5)
    rgb.doc["slots"][0]["led_single"]["colors"][5] = "#abcdefff"
    rgb.load()
    assert rgb.rgb_fields["hex"].get() == "ABCDEF"


def test_drags_and_other_leds_change_the_panel_in_place(rgb, saves, monkeypatch):
    """No rebuild while the layout stays: rebuilt, the fields and the list blink and the drag loses its items."""
    rgb.led_click(0)
    v = rgb.rgb_view
    before, knob = v.find_all(), v.coords("knob")
    monkeypatch.setattr(v, "gettags", lambda *_: ("wheel",))
    cx, cy = rgb.wheel_centre
    mouse(rgb, "<Button-1>", x=round(cx + 30), y=round(cy))
    mouse(rgb, "<B1-Motion>", x=round(cx), y=round(cy - 30))
    assert v.coords("knob") != knob
    rgb.led_click(5)                                      # another LED: the same layout
    assert v.find_all() == before and rgb.rgb_fields["hex"].get() == own(5)[1:].upper()
    rgb.led_click(5, ctrl=True)                           # nothing picked: the short panel
    assert v.find_all() != before
