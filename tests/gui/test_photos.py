"""Official renders under the controller drawing: placement, hit testing, outline-only styling, fallbacks."""
import sys
import time

import pytest
from PIL import Image

from ultimate2 import models
from ultimate2.gui import controller, geometry, official, theme

from .conftest import fire, make_app


@pytest.fixture(scope="module")
def renders(tmp_path_factory):
    """A front render (opaque body inside transparent margins) and a top view, at a tenth of the real size."""
    d = tmp_path_factory.mktemp("renders")
    front = Image.new("RGBA", (96, 74), (0, 0, 0, 0))
    front.paste((240, 240, 240, 255), (1, 4, 96, 71))
    front.save(d / "front.png")
    top = Image.new("RGBA", (96, 56), (0, 0, 0, 0))
    top.paste((200, 200, 200, 255), (10, 4, 86, 44))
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
        if page in ("triggers", "profile"):                              # top and back views: nothing laid over
            assert parts == {}
            continue
        chips = {"P1", "P2"} if mode in ("map", "home") else set()       # back paddles, not on the front render
        assert set(parts) == set(geometry.PARTS) - set(controller.PHOTO_HIDDEN) - {"P1", "P2"} | chips, page
        assert all(p["base"] == ("", "", "") for n, p in parts.items() if n not in chips)
        assert len(parts["L3"]["extra"]) == (mode == "view")             # stick position dot on the input pages
    assert set(papp.callout_items) == set(papp.buttons)                  # LT/RT/L4/R4 still have their callouts
    c, parts = papp.map_canvas, papp.map_items
    assert c.find_withtag("callout")[0] > c.find_withtag("photo")[0]     # leaders over the render


def test_render_is_placed_under_the_traced_outline(papp):
    ox, picture, zoom = papp.ctrl_spec[papp.map_canvas]
    img, dx, dy = papp.photo(picture, zoom)
    s = papp.s * zoom
    assert img.width() == pytest.approx(96 * geometry.WIDTH * s / 95, abs=1)   # body (95 px) spans the drawing
    assert dx == pytest.approx(-1 * geometry.WIDTH * s / 95) and dy == pytest.approx(18 * s - 4 * geometry.WIDTH * s / 95)
    top, dx, dy = papp.photo("triggers", 1.0)                           # other views: fitted and centred
    assert top.width() <= geometry.WIDTH * papp.s + 1 and dx >= 0 and dy >= 0
    assert papp.photo(picture, zoom)[0] is img                           # resized once


def test_click_on_the_render_hits_the_part_under_it(papp):
    c = papp.map_canvas
    ox, _picture, zoom = papp.ctrl_spec[c]
    s = papp.s * zoom
    x, y, _r = geometry.PARTS["Y"][1]
    papp.photo_clicked(c, (x + ox) * s, y * s)
    assert papp.sel_btn == "Y" and "Y" in papp.press_t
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
    papp.pad_down.update({"Y", "P1"})
    papp.pad_axes.update({0: 32767, 1: 0})
    papp.style(c, parts, "map", time.time())
    assert parts["B"]["st"] == ("", theme.ACCENT, theme.ACCENT) and c.itemcget(parts["B"]["body"], "fill") == ""
    assert parts["Y"]["st"] == ("", theme.ACCENT, theme.BG)
    assert parts["P1"]["st"][0] == theme.ACCENT                         # the paddle chips are filled like the drawing
    assert parts["A"]["st"] == ("", "", "")
    assert parts["L3"]["off"][0] == pytest.approx(14 * papp.s * papp.ctrl_spec[c][2])    # wider stick travel
    papp.pad_down.clear()
    papp.pad_axes.clear()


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


def test_profile_hides_the_drawing_colour_with_renders(monkeypatch, renders):
    monkeypatch.setattr(official, "pictures", lambda: renders)
    a = make_app(monkeypatch)
    try:
        assert a.pictures == renders and not a.skin_row.winfo_manager()
        assert a.page_canvas["home"].find_withtag("photo")
    finally:
        a.destroy()
