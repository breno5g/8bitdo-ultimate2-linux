"""Official renders under the controller drawing: placement, hit testing, outline-only styling, the back view of the
Buttons page, the stick and trigger overlays, fallbacks."""
import sys
import time

import pytest
from PIL import Image

from ultimate2 import models
from ultimate2.gui import controller, geometry, official, theme

from .conftest import fire, make_app


@pytest.fixture(scope="module")
def renders(tmp_path_factory):
    """A front render (opaque body inside transparent margins) and a top/back view, at a tenth of the real size."""
    d = tmp_path_factory.mktemp("renders")
    front = Image.new("RGBA", (96, 74), (0, 0, 0, 0))
    front.paste((240, 240, 240, 255), (1, 4, 96, 71))
    front.save(d / "front.png")
    top = Image.new("RGBA", (96, 74), (0, 0, 0, 0))
    top.paste((200, 200, 200, 255), (0, 4, 96, 71))
    top.save(d / "top.png")
    pics = {k: str(d / "front.png") for k in controller.FRONT_PICTURES}
    return {**pics, "triggers": str(d / "top.png"), "back": str(d / "top.png")}


@pytest.fixture
def papp(app, renders):
    """The shared App redrawn over the renders, put back to the vector drawing afterwards."""
    app.pictures, app._photos = renders, {}
    app.apply_skin(app.skin)
    yield app
    app.pictures, app._photos = {}, {}
    app.apply_skin(app.skin)


def test_pages_draw_the_render_with_the_parts_on_top(papp):
    for page, c in papp.page_canvas.items():
        parts, mode = papp.ctrl[c]
        assert len(c.find_withtag("photo")) == 1, page
        leds = next(items for cv, items in papp.led_items if cv is c)
        assert len(leds) == (24 if mode == "leds" else 0) and papp.led_glow[c] == []
        if page == "triggers":                                           # top view: nothing laid over
            assert parts == {} and len(c.find_withtag("arcs")) == 4
            continue
        assert set(parts) == set(geometry.PARTS) - set(controller.PHOTO_HIDDEN), page
        assert all(p["base"] == ("", "", "") for p in parts.values())
        assert len(parts["L3"]["extra"]) == (mode == "view")             # stick position dot on the input pages
    c = papp.map_canvas
    front = {b for b, it in papp.label_items.items() if it["canvas"] is c}
    assert front == set(papp.buttons) - set(controller.UNLABELLED)       # like the official front view
    assert c.find_withtag("callout")[0] > c.find_withtag("photo")[0]     # leaders over the render


def test_back_view_labels_the_shoulders_and_paddles(papp):
    c = papp.map_back
    assert papp.ctrl[c] == ({}, "back") and c.find_withtag("photo")
    back = {b for b, it in papp.label_items.items() if it["canvas"] is c}
    assert back == set(controller.BACK_BUTTONS)
    photo = papp.photo("back", papp.ctrl_spec[c][2])
    end = c.coords(papp.label_items["P1"]["line"])[-2:]
    assert end == pytest.approx(list(papp.render_point(c, photo, *geometry.BACK_ANCHORS["P1"])))
    fire(papp, c, "co:LT")
    assert papp.sel_btn == "LT" and papp.page == "picker"


def test_back_view_buttons_shown_with_a_back_render(monkeypatch, renders):
    monkeypatch.setattr(official, "pictures", lambda: renders)
    a = make_app(monkeypatch)
    try:
        assert a.pictures == renders and not a.skin_row.winfo_manager()  # no drawing colour with the renders
        assert a.view_row.winfo_manager() == "pack" and a.page_canvas["home"].find_withtag("photo")
    finally:
        a.destroy()


def test_render_is_placed_under_the_traced_outline(papp):
    ox, picture, zoom = papp.ctrl_spec[papp.map_canvas]
    photo = papp.photo(picture, zoom)
    s = papp.s * zoom
    assert photo["img"].width() == pytest.approx(96 * geometry.WIDTH * s / 95, abs=1)   # body (95 px) spans it
    assert photo["dx"] == pytest.approx(-1 * geometry.WIDTH * s / 95) and photo["ax"] == photo["dx"]
    assert photo["dy"] == pytest.approx(18 * s - 4 * geometry.WIDTH * s / 95)
    top = papp.photo("triggers", 1.0)                                    # other views: fitted, the top view low
    assert top["img"].width() <= geometry.WIDTH * papp.s + 1 and top["dx"] >= 0
    assert top["dy"] + top["img"].height() == pytest.approx((geometry.HEIGHT - 16) * papp.s, abs=1)
    assert top["ay"] == pytest.approx(top["dy"] - 4 * top["f"])         # crop of the transparent margin
    back = papp.photo("back", 1.0)
    assert back["dy"] == pytest.approx((geometry.HEIGHT * papp.s - back["img"].height()) / 2, abs=1)
    assert papp.photo(picture, zoom) is photo                            # resized once


def test_click_on_the_render_hits_the_part_under_it(papp):
    c = papp.map_canvas
    ox, _picture, zoom = papp.ctrl_spec[c]
    s = papp.s * zoom
    x, y, _r = geometry.PARTS["Y"][1]
    papp.photo_clicked(c, (x + ox) * s, y * s)
    assert papp.sel_btn == "Y" and "Y" in papp.press_t and papp.page == "picker"
    lb = geometry.PARTS["LB"][1][1]
    papp.photo_clicked(c, (lb[0] + ox) * s, lb[1] * s)                   # polygon part
    assert papp.sel_btn == "LB"
    papp.photo_clicked(c, 1, 1)                                          # nothing there
    fire(papp, c, "photo")
    assert papp.sel_btn == "LB"
    papp.show("home")
    hx, hy, _r = geometry.PARTS["X"][1]
    hox, _p, hzoom = papp.ctrl_spec[papp.home_canvas]
    papp.photo_clicked(papp.home_canvas, (hx + hox) * papp.s * hzoom, hy * papp.s * hzoom)
    assert papp.sel_btn == "X" and papp.page == "buttons"
    fire(papp, papp.map_canvas, "b:A")                                   # an outline itself is clickable too
    assert papp.sel_btn == "A"


def test_parts_over_the_render_only_get_outlines(papp):
    c, parts = papp.map_canvas, papp.map_items
    papp.sel_btn = "B"
    papp._remapped = {"A"}
    papp.pad_down.add("Y")
    papp.pad_axes.update({0: 32767, 1: 0})
    papp.style(c, parts, "map", time.time())
    assert parts["B"]["st"] == ("", "", "")                             # no selection ring: the picker shows it
    assert parts["Y"]["st"] == ("", theme.ACCENT, theme.BG) and c.itemcget(parts["Y"]["body"], "fill") == ""
    assert c.itemcget(parts["A"]["badge"], "state") == "hidden"         # the label says it is remapped
    assert parts["L3"]["off"][0] == pytest.approx(14 * papp.s * papp.ctrl_spec[c][2])    # wider stick travel
    papp.pad_down.clear()
    papp.pad_axes.clear()
    papp._remapped = set()


def test_stick_disks_follow_the_ranges(papp):
    c = papp.page_canvas["sticks"]
    disks = [i for i in c.find_withtag("range") if c.type(i) == "image"]
    assert len(disks) == 2 and c.find_withtag("range")[0] > c.find_withtag("photo")[0]
    big = papp.disk(40)
    assert papp.disk(40) is big and big.width() == 81
    papp.v["sticks"]["right_end"].set(10)                               # tiny range: the smallest disk
    assert len([i for i in c.find_withtag("range") if c.type(i) == "image"]) == 2


def test_without_a_usable_render_the_drawing_is_used(papp, monkeypatch, tmp_path):
    assert papp.photo(None, 1.0) is None
    monkeypatch.setattr(papp, "model", models.ULTIMATE_BT)               # renders are of the Ultimate 2 only
    assert papp.photo("front", 1.0) is None
    monkeypatch.undo()
    papp._photos.clear()
    monkeypatch.setitem(sys.modules, "PIL", None)                        # no Pillow
    assert papp.photo("front", 1.0) is None
    monkeypatch.undo()
    papp.pictures = {**papp.pictures, "home": str(tmp_path / "missing.png")}
    assert papp.photo("home", 2.0) is None
