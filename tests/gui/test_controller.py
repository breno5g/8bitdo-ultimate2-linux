"""controller mixin: drawing, skins, callouts, icons, per-frame styling and the mapping highlight."""
import time
import tkinter as tk

import pytest

from ultimate2.gui import catalog, geometry, theme
from ultimate2.gui.drawing import mix

from .conftest import fire, leds_canvas, pump, px


# ---------------------------------------------------------------- drawing
def test_every_page_has_a_drawing(app):
    assert set(app.page_canvas) == {"home"} | {k for _t, k in catalog.SECTIONS} - {"gyro"}      # Motion: a panel only
    assert set(app.ctrl) == set(app.page_canvas.values()) | {app.map_back, app.macro_back}
    modes = {page: app.ctrl[c][1] for page, c in app.page_canvas.items()}
    assert modes == {"home": "home", "buttons": "map", "macros": "macro", "leds": "leds", "sticks": "view",
                     "triggers": "view", "rumble": "view"}
    assert app.ctrl[app.map_back] == ({}, "back") and not app.map_back.find_all()     # no back render here
    assert app.ctrl[app.macro_back] == ({}, "macroback") and not app.macro_back.find_all()


def test_draw_controller_map_and_home_clicks(app):
    for cv, parts, mode in ((app.map_canvas, app.map_items, "map"), (app.home_canvas, app.home_items, "home")):
        assert set(parts) == set(geometry.PARTS) and app.ctrl[cv] == (parts, mode)
    app.show("buttons")
    fire(app, app.map_canvas, "b:Y")                                     # Buttons page: the function picker
    assert app.sel_btn == "Y" and "Y" in app.press_t and app.page == "picker"
    app.show("home")
    fire(app, app.home_canvas, "b:X")
    assert app.sel_btn == "X" and "X" in app.press_t and app.page == "buttons"
    assert app.pages["buttons"].winfo_manager() == "place"
    sticks = app.page_canvas["sticks"]
    assert not sticks.tag_bind("b:A")                                    # view drawings only show input


def test_home_click_ignored_in_dinput_preview(app):
    app.show("home")
    app.preview_only = True
    try:
        fire(app, app.home_canvas, "b:B")
        assert app.page == "home" and app.sel_btn != "B"
    finally:
        app.preview_only = False


def test_leds_canvas_arcs_pick_leds(app):
    cv = leds_canvas(app)
    assert len(app.led_items) == len(app.ctrl)
    assert all(len(items) == (0 if c in (app.map_back, app.macro_back) else 24) for c, items in app.led_items)
    _, items = next(x for x in app.led_items if x[0] is cv)
    fire(app, cv, items[5])
    pump(app)
    assert app.led_sel == {5} and app.v["theme"].get() == 4


def test_labels_one_per_button_on_its_side(app):
    c = app.map_canvas
    assert set(app.label_items) == set(app.buttons) and all(it["canvas"] is c for it in app.label_items.values())
    assert not app.home_canvas.find_withtag("callout")                  # only the Buttons page has labels
    middle = c.winfo_reqwidth() / 2
    for b, it in app.label_items.items():
        assert len(c.find_withtag(f"co:{b}")) == 3                       # hit box, text and official glyph
        x = geometry.anchor(*geometry.PARTS[b][:2])[0]
        assert (c.coords(it["text"])[0] < middle) == (x < geometry.WIDTH / 2), b
        line = c.coords(it["line"])
        assert len(line) == 6 and line[1] == line[3]                    # horizontal, then straight to the button
    ys = [c.coords(app.label_items[b]["text"])[1] for b in ("LT", "LB", "L3", "Down")]
    assert ys == sorted(ys)                                              # top to bottom like their buttons


def test_label_click_hover_and_press(app):
    c = app.map_canvas
    app.show("buttons")
    fire(app, c, "co:LB")
    assert app.sel_btn == "LB" and "LB" in app.press_t and app.page == "picker"
    it = app.label_items["RB"]
    fire(app, c, "co:RB", "<Enter>")
    assert c.itemcget(it["text"], "fill") == theme.FG and c.itemcget(it["line"], "fill") == theme.LEADER
    fire(app, c, "co:RB", "<Leave>")
    assert c.itemcget(it["text"], "fill") == theme.GLYPH
    app.pad_down.add("RB")                                               # like the official app: no press feedback
    app.paint_labels()
    assert c.itemcget(it["text"], "fill") == theme.GLYPH
    app.pad_down.discard("RB")


def test_labels_show_the_function(eapp):
    c = eapp.map_canvas
    eapp.v["keys"]["Y"].set("Home")
    eapp.v["keys"]["P2"].set("Up")
    y, pl, a = (eapp.label_items[b] for b in ("Y", "P2", "A"))
    assert c.itemcget(y["text"], "text") == "♥" and c.itemcget(y["text"], "fill") == theme.GLYPH     # its glyph
    assert c.itemcget(pl["text"], "text") == "↑" and c.itemcget(a["text"], "text") == "A"
    eapp.v["keys"]["P4"].set("None")
    assert c.itemcget(eapp.label_items["P4"]["text"], "text") == "N"
    assert eapp.glyph("P1") == "PR" and eapp.glyph("LS_Up") == "LS↑" and eapp.glyph("B") == "B"
    eapp.v["keys"]["Y"].set("Y")


def combo_texts(c, b):
    return [c.itemcget(i, "text") for i in c.find_withtag(f"combo:{b}") if c.type(i) == "text"]


@pytest.mark.parametrize("b", ["P1", "P2"])
def test_a_combo_label_grows_away_from_its_leader(eapp, b):
    """A combo: its first three functions joined by "+" and a +N chip, growing away from the leader (each side);
    the label's box widens with it, hovering whitens it and a single function puts the plain label back."""
    c, it = eapp.map_canvas, eapp.label_items[b]
    eapp.v["keys"][b].set("A+B+X+Y+LB")
    assert combo_texts(c, b) == ["A", "+", "B", "+", "X", "+2"] and c.itemcget(it["text"], "text") == ""
    x0, _y0, x1, _y1 = c.coords(it["box"])
    x, k = it["xy"][0], it["size"] / 37 * eapp.s
    assert (abs(x1 - (x + 12 * k)) < 1 < x - x0) if it["side"] == "e" else (abs(x0 - (x - 12 * k)) < 1 < x1 - x)
    assert (it["side"] == "e") == (it["line"] and c.coords(it["line"])[0] > x)          # the leader's side
    fire(eapp, c, f"co:{b}", "<Enter>")
    first = c.find_withtag(f"combo:{b}")[0]
    assert c.itemcget(first, "fill") == theme.FG
    fire(eapp, c, f"co:{b}", "<Leave>")
    eapp.v["keys"][b].set("A")
    assert not c.find_withtag(f"combo:{b}") and c.coords(it["box"]) == it["box0"]
    assert c.itemcget(it["text"], "text") == "A"


def test_macros_tab_shows_a_combos_first_function(eapp):
    """The Macros tab's labels sit near the window's edge: a combo shows its first function and the chip."""
    c = eapp.macro_canvas
    eapp.v["keys"]["P4"].set("Up+Down+Left")
    assert combo_texts(c, "P4") == ["↑", "+2"]
    eapp.v["keys"]["P4"].set("None")


def test_a_macro_label_replaces_a_combo(eapp, monkeypatch):
    eapp.v["keys"]["P1"].set("A+B")
    monkeypatch.setattr(type(eapp), "macro_used", lambda self: ({"P1": (0, "x")}, {"x": 1}))
    eapp.paint_labels()
    c = eapp.map_canvas
    assert not c.find_withtag("combo:P1") and c.itemcget(eapp.label_items["P1"]["text"], "text") == "M1"


def test_combo_chip_without_pillow(eapp, no_pillow):
    c = eapp.map_canvas
    eapp.v["keys"]["P1"].set("A+B+X+Y")
    kinds = [c.type(i) for i in c.find_withtag("combo:P1")]
    assert kinds[-2:] == ["polygon", "text"]                     # the chip drawn by the canvas


def test_combo_label_with_the_official_glyphs(oapp):
    a = oapp
    a.map_view("back")
    a.v["keys"]["P1"].set("A+B+X+Y")
    c = a.map_back
    items = c.find_withtag("combo:P1")
    assert [c.type(i) for i in items] == ["image", "text", "image", "text", "image", "image", "text"]
    assert c.itemcget(items[0], "image") == str(a.image("glyph-A-normal", a.label_items["P1"]["size"], ink=True))
    fire(a, c, "co:P1", "<Enter>")                               # hovered: the white glyphs, on the same items
    assert c.find_withtag("combo:P1") == items
    assert c.itemcget(items[0], "image") == str(a.image("glyph-A-enter", a.label_items["P1"]["size"], ink=True))
    fire(a, c, "co:P1", "<Leave>")


def test_repainting_a_combo_keeps_its_items(eapp):
    """New items under the pointer made Tk send Leave and Enter, which repainted them again: a loop that froze the
    window once a combo label was hovered. An unchanged combo is recoloured in place; another one is drawn anew."""
    c = eapp.map_canvas
    eapp.v["keys"]["P1"].set("A+B")
    items = c.find_withtag("combo:P1")
    fire(eapp, c, "co:P1", "<Enter>")
    assert c.find_withtag("combo:P1") == items and c.itemcget(items[0], "fill") == theme.FG
    fire(eapp, c, "co:P1", "<Leave>")
    assert c.find_withtag("combo:P1") == items and c.itemcget(items[0], "fill") == theme.GLYPH
    eapp.v["keys"]["P1"].set("A+X")
    assert c.find_withtag("combo:P1") != items and combo_texts(c, "P1") == ["A", "+", "X"]
    eapp.v["keys"]["P1"].set("None")


@pytest.mark.parametrize("kind", [k for _, k in catalog.SECTIONS] + ["settings", "other"])
def test_icon_kinds(app, kind, scratch):
    cv = tk.Canvas(scratch)
    app.icon(cv, kind, 50, 50)
    assert cv.find_all()


# ---------------------------------------------------------------- live state
def test_flash_and_trigger_level(app):
    app.flash("A")
    assert time.time() - app.press_t["A"] < 1
    assert app.trigger_level("A") is None
    assert app.trigger_level("LT") == 0 and app.trigger_level("RT") == 0
    app.pad_axes[2], app.pad_axes[5] = 32767, 0
    assert app.trigger_level("LT") == 1 and abs(app.trigger_level("RT") - .5) < 1e-3


def test_style_states(app):
    cv, parts = app.map_canvas, app.map_items
    now = time.time()
    app.sel_btn = "B"
    app.style(cv, parts, "map", now)
    assert parts["B"]["st"] == (theme.SEL_FILL, theme.ACCENT, theme.ACCENT)
    assert parts["Y"]["st"] == parts["Y"]["base"]          # skin colors: no constants here
    app.pad_down.add("Y")
    app.pad_axes[2] = 0                                    # LT half pressed
    app.pad_axes[5] = -32767 + 100                         # RT below the threshold
    app.style(cv, parts, "map", now)
    assert parts["Y"]["st"] == (theme.ACCENT, theme.ACCENT, theme.BG)
    lt = parts["LT"]
    assert lt["st"] == (mix(lt["base"][0], theme.ACCENT, .5), theme.ACCENT, lt["base"][2])
    assert parts["RT"]["st"] == parts["RT"]["base"]
    assert cv.itemcget(parts["Y"]["body"], "fill") == theme.ACCENT
    assert cv.itemcget(lt["body"], "fill") == lt["st"][0] != lt["base"][0]
    assert cv.itemcget(parts["L3"]["body"], "fill") == parts["L3"]["base"][0]        # L3 has no text item
    # selected highlight only exists in map mode
    app.style(app.home_canvas, app.home_items, "home", now)
    assert app.home_items["B"]["st"] == app.home_items["B"]["base"]


def test_home_shows_a_pixel_heart_recoloured_with_the_button(app):
    cv, parts = app.map_canvas, app.map_items
    icon = parts["Home"]["icon"]
    assert len(icon) == sum(row.count("X") for row in geometry.HEART) == 22
    app.pad_down.add("Home")
    app.style(cv, parts, "map", time.time())
    assert {cv.itemcget(i, "fill") for i in icon} == {theme.BG}

def test_extras_light_with_the_function_they_output(app):
    cv, parts = app.map_canvas, app.map_items
    app.v["keys"]["P3"].set("LB")                          # L4 -> LB, PR -> LT, PL -> None
    app.v["keys"]["P1"].set("LT")
    app.v["keys"]["P2"].set("None")
    app.pad_down.add("LB")
    app.pad_axes[2] = 32767
    app.press_t["LB"] = now = time.time()
    app.style(cv, parts, "map", now)
    assert parts["P3"]["st"] == (theme.ACCENT, theme.ACCENT, theme.BG) and parts["P3"]["glowing"]
    assert parts["P1"]["st"][0] == theme.ACCENT != parts["P1"]["base"][0]
    assert parts["P2"]["st"] == parts["P2"]["base"]


def test_a_combo_lights_when_all_its_functions_arrive(app):
    cv, parts = app.map_canvas, app.map_items
    app.v["keys"]["P1"].set("A+B")
    app.pad_down.add("A")
    app.style(cv, parts, "map", time.time())
    assert parts["P1"]["st"] == parts["P1"]["base"]
    app.pad_down.add("B")
    app.style(cv, parts, "map", time.time())
    assert parts["P1"]["st"] == (theme.ACCENT, theme.ACCENT, theme.BG)

def test_style_badges_follow_remap(eapp):
    eapp._remapped = {"Y"}
    now = time.time()
    eapp.style(eapp.map_canvas, eapp.map_items, "map", now)
    eapp.style(leds_canvas(eapp), eapp.ctrl[leds_canvas(eapp)][0], "leds", now)
    assert eapp.map_canvas.itemcget(eapp.map_items["Y"]["badge"], "state") == "normal"
    assert eapp.map_canvas.itemcget(eapp.map_items["A"]["badge"], "state") == "hidden"
    lc = leds_canvas(eapp)
    assert lc.itemcget(eapp.ctrl[lc][0]["Y"]["badge"], "state") == "hidden"


def test_style_ripple_and_stick_motion(app):
    cv, parts = app.map_canvas, app.map_items
    app.flash("A")                                          # circle
    app.flash("LT")                                         # polygon
    app.flash("P1")                                         # rounded rectangle
    app.style(cv, parts, "map", time.time())
    assert cv.itemcget(parts["A"]["glow"], "state") == "normal" and parts["A"]["glowing"]
    assert cv.itemcget(parts["LT"]["glow"], "state") == "normal"
    assert cv.itemcget(parts["P1"]["glow"], "state") == "normal"
    gx = cv.coords(parts["LT"]["glow"])                     # poly glow: the outline scaled up around its center
    px_ = parts["LT"]["pts"]
    assert len(gx) == len(px_) and max(gx[::2]) - min(gx[::2]) > max(px_[::2]) - min(px_[::2])
    app.press_t["A"] = app.press_t["LT"] = time.time() - 5       # ripple over
    app.style(cv, parts, "map", time.time())
    assert cv.itemcget(parts["A"]["glow"], "state") == "hidden" and not parts["A"]["glowing"]
    app.style(cv, parts, "map", time.time())                # nothing glowing: stays hidden
    # stick caps follow the axes
    app.pad_axes.update({0: 32767, 1: 0, 3: 0, 4: -32767})
    before = cv.coords(parts["L3"]["body"])
    app.style(cv, parts, "map", time.time())
    assert parts["L3"]["off"][0] > 5 and parts["R3"]["off"][1] < -5
    assert cv.coords(parts["L3"]["body"])[0] > before[0]
    app.pad_axes[0] += 0
    off = parts["L3"]["off"]
    app.style(cv, parts, "map", time.time())                # same position: below the movement threshold
    assert parts["L3"]["off"] == off
    app.pad_axes.update({0: 0, 1: 0, 3: 0, 4: 0})
    app.style(cv, parts, "map", time.time())
    assert parts["L3"]["off"] == (0, 0)


def test_animate_draws_visible_canvas_only(app):
    app.apply_skin(app.skin)                                # fresh LED arcs (earlier tests animated the shared ones)
    off = theme.SKINS[app.skin]["led_off"]
    app.colors = {}
    app.page = "home"
    app.animate()                                           # no colors loaded: LED fills untouched
    _, leds = next(it for it in app.led_items if it[0] is app.home_canvas)
    assert app.home_canvas.itemcget(leds[0], "outline") == off
    app.colors = {"dyn_color": "#ff0000", "dyn_bg": "#0000ff", "hot_color": "#00ff00", "hot_bg": "#000000",
                  **{f"single{i}": "#123456" for i in range(24)}}
    app.v["theme"].set(4)
    app.page = "sticks"
    app.animate()
    sc = app.page_canvas["sticks"]
    _, ledl = next(it for it in app.led_items if it[0] is sc)
    assert sc.itemcget(ledl[0], "outline") == "#123456"
    halo = mix(theme.SKINS[app.skin]["body"][1], "#000000", .35)
    assert sc.itemcget(app.led_glow[sc][0], "outline") == mix("#123456", halo, .7)
    assert app.home_canvas.itemcget(leds[0], "outline") == off          # not visible: untouched
    lc = leds_canvas(app)
    before = [lc.itemcget(i, "outline") for i in next(it for it in app.led_items if it[0] is lc)[1]]
    app.page = "leds"
    app.animate()                                           # the RGB tab's rings show what is picked, not the effect
    assert [lc.itemcget(i, "outline") for i in next(it for it in app.led_items if it[0] is lc)[1]] == before
    app.page = "buttons"
    app.animate()
    app.page = "profile"                                    # view drawing: input only, LEDs too
    app.animate()
    assert app.tk.splitlist(app.tk.call("after", "info"))   # re-armed


# ---------------------------------------------------------------- mapping highlight
def test_select_button_and_refresh_mapping_without_doc(app):
    app.doc = None
    app.refresh_mapping()                  # doc None: empty defaults, nothing "changed"
    assert not app._remapped
    assert app.map_canvas.itemcget(app.map_items["A"]["body"], "outline") == theme.ACCENT      # selected
    app.select_button("X")
    assert app.sel_btn == "X" and app.map_choice.get() == app.v["keys"]["X"].get()


def test_refresh_mapping_with_doc(eapp):
    eapp.v["keys"]["L3"].set("None")
    eapp.v["keys"]["Y"].set("Home")
    assert eapp._remapped == {"L3", "Y"}
    assert eapp.map_canvas.itemcget(eapp.map_items["L3"]["badge"], "state") == "normal"
    assert eapp.home_canvas.itemcget(eapp.home_items["Y"]["badge"], "state") == "hidden"    # Buttons page only
    eapp.select_button("Y")
    assert eapp.map_canvas.itemcget(eapp.map_items["Y"]["text"], "fill") == theme.ACCENT      # selected text
    eapp.v["keys"]["Y"].set("Y")
    assert eapp._remapped == {"L3"}
    assert eapp.map_canvas.itemcget(eapp.map_items["Y"]["badge"], "state") == "hidden"


# ---------------------------------------------------------------- skins
@pytest.fixture
def skinned(app):
    """The shared App may be left on any skin by other tests: put it back afterwards."""
    old = app.skin
    yield app
    app.apply_skin(old)


@pytest.mark.parametrize("name", ["dark", "lilac"])
def test_apply_skin_draws_skin_colors(skinned, name):
    app, sk = skinned, theme.SKINS[name]
    app.colors = {}                                                      # else the LED swatches get repainted with the config
    app.apply_skin(name)
    assert app.skin == name
    assert app.map_items is app.ctrl[app.map_canvas][0] and app.home_items is app.ctrl[app.home_canvas][0]
    n = len(app.page_canvas)                                             # + the two empty back views
    assert len(app.ctrl) == n + 2 and len(app.led_items) == n + 2 and len(app._imgs) == n and len(app.led_glow) == n + 2
    for c, (parts, mode) in app.ctrl.items():
        if mode in ("back", "macroback"):
            continue
        for pname, p in parts.items():
            assert p["base"] == sk[geometry.ROLES.get(pname, "btn")]
            chosen = (mode, pname) in (("map", app.sel_btn), ("macro", app.macro_key))
            shown = (theme.SEL_FILL, theme.ACCENT, theme.ACCENT) if chosen else p["base"]
            assert p["st"] == shown                                      # refresh_mapping restyled the new items
            assert c.itemcget(p["body"], "fill") == shown[0] and c.itemcget(p["body"], "outline") == shown[1]
            if p["text"]:
                assert c.itemcget(p["text"], "fill") == shown[2]
        assert len(parts["L3"]["extra"]) == 2 and not parts["LB"]["extra"]
        assert [c.type(i) for i in parts["A"]["extra"]] == ["arc", "oval"]  # dome: lower rim shade + specular spot
        assert c.type(parts["L3"]["extra"][1]) == "arc"                 # stick cap highlight
        _, leds = next(x for x in app.led_items if x[0] is c)
        assert len(leds) == 24 and len(app.led_glow[c]) == 24
        if mode != "leds":                                               # the RGB tab paints its own rings
            assert {c.itemcget(i, "outline") for i in leds + app.led_glow[c]} == {sk["led_off"]}
        assert float(c.itemcget(leds[0], "width")) > float(c.itemcget(app.led_glow[c][0], "width")) * 0.4
        image = [i for i in c.find_all() if c.type(i) == "image"
                 and not {"callout", "overlay", "rings"} & set(c.gettags(i))]
        assert len(image) == 1 and app._imgs[c].width() > 0
        for n in ("LT", "RT"):                                           # triggers sit behind the body image
            assert parts[n]["shape"] == "poly" and parts[n]["body"] < image[0] < parts["A"]["body"]
        for n in ("LB", "RB"):                                           # bumpers (poly too) are drawn over it
            assert parts[n]["shape"] == "poly" and parts[n]["body"] > image[0] and len(parts[n]["pts"]) % 2 == 0
        assert parts["A"]["pts"] is None and parts["A"]["shape"] == "circle"
        img = app._imgs[c]
        assert px(img, 0, 0) is None and px(img, int(220 * app.s), int(100 * app.s))     # body filled, corner not


def test_apply_skin_keeps_interaction_and_the_leds(skinned):
    app = skinned
    app.apply_skin("dark")
    app.apply_skin("lilac")
    assert len(app.led_items) == len(app.ctrl) and sum(1 for c, _ in app.led_items if c is leds_canvas(app)) == 1
    cv = leds_canvas(app)
    _, items = next(x for x in app.led_items if x[0] is cv)
    assert cv.type(items[7]) == "arc" and cv.find_withtag("rings")     # the rings drawn again
    fire(app, cv, items[7])
    pump(app)
    assert app.led_sel == {7} and app.v["theme"].get() == 4
    fire(app, app.map_canvas, "b:Y")                                    # redrawn parts are still clickable
    assert app.sel_btn == "Y" and app.page == "picker"
    fire(app, app.home_canvas, "b:X")
    assert app.sel_btn == "X" and app.page == "buttons"
    assert app.map_items["X"]["st"] == (theme.SEL_FILL, theme.ACCENT, theme.ACCENT)     # refresh_mapping restyled


def test_outline_skin_draws_strokes_only(skinned):
    app = skinned
    app.colors = {}
    app.apply_skin("line")
    sk = theme.SKINS["line"]
    for c, (parts, mode) in app.ctrl.items():
        if mode in ("back", "macroback"):
            continue
        assert not [i for i in c.find_all() if c.type(i) == "image"
                    and not {"callout", "overlay", "rings"} & set(c.gettags(i))]      # no shaded body image
        assert all(c.itemcget(p["body"], "fill") in (theme.BG, theme.SEL_FILL) for p in parts.values())
        assert not parts["A"]["extra"]                                   # no dome shading on outlines
        greys = [i for i in c.find_all() if c.type(i) == "line" and c.itemcget(i, "fill") == sk["detail"]]
        assert len(greys) == 3                                           # grip contours and the inner arch
        cross = [i for i in c.find_all() if c.type(i) == "polygon" and c.itemcget(i, "outline") == sk["line"]
                 and c.itemcget(i, "fill") == "" and len(c.coords(i)) == 2 * len(geometry.DPAD_CROSS)]
        assert len(cross) == 1                                           # hollow d-pad cross
    app.apply_skin("dark")
