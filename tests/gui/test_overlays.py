"""overlays mixin: the live Sticks, Triggers and Vibration overlays, as measured on the official app."""
import sys

import pytest

from ultimate2.gui import overlays

from .conftest import make_app


@pytest.fixture
def papp(app, renders, icons):
    """The shared App redrawn over the renders and the official icons, put back to the vector drawing afterwards."""
    app.pictures, app._photos = {**icons, **renders}, {}
    app.apply_skin(app.skin)
    yield app
    app.pictures, app._photos = {}, {}
    app.apply_skin(app.skin)
    app.pad_axes.clear()


def stick(a, part="L3"):
    c = a.page_canvas["sticks"]
    return c, a.overlay_items[c][part]


# ---------------------------------------------------------------- sticks
def test_sticks_at_rest_show_only_the_cursor_in_the_middle(app):
    c, it = stick(app)
    app.pad_axes.clear()
    app.stick_live(c)
    assert c.itemcget(it["line"], "state") == "hidden" and c.itemcget(it["mark"], "state") == "hidden"
    assert c.itemcget(it["label"], "text") == "" and it["disk"] is None          # the drawing: an outlined disk
    x1, y1, x2, y2 = c.coords(it["cursor"])
    assert ((x1 + x2) / 2, (y1 + y2) / 2) == pytest.approx(it["centre"])


@pytest.mark.parametrize("axes, side, below", [((32767, -12639), 1, False), ((-15634, 31943), -1, True),
                                                ((-32762, 2022), -1, True)])
def test_deflected_stick_shows_line_centre_and_value_beside_the_cursor(app, axes, side, below):
    c, it = stick(app)
    app.pad_axes.update({0: axes[0], 1: axes[1]})
    app.stick_live(c)
    (cx, cy), r = it["centre"], it["r"]
    assert c.itemcget(it["line"], "state") == "normal" and c.itemcget(it["mark"], "state") == "normal"
    assert c.itemcget(it["label"], "text") == "100"                                  # past the rim: 100
    lx, ly = c.coords(it["label"])
    px, py = c.coords(it["line"])[2:]
    assert (lx > px) == (side == 1) and (ly > py) == below
    assert ((px - cx) ** 2 + (py - cy) ** 2) ** .5 == pytest.approx(r)              # corners land on the rim
    app.pad_axes.clear()
    app.stick_live(c)


def test_half_deflection_reads_fifty(app):
    c, it = stick(app, "R3")
    app.pad_axes.update({3: 0, 4: 16384})
    app.stick_live(c)
    assert c.itemcget(it["label"], "text") == "50"
    app.pad_axes.clear()


def test_over_a_render_the_disk_gets_its_white_rim_when_deflected(papp):
    c, it = stick(papp)
    assert c.type(it["disk"]) == "image" and c.type(it["mark"]) == "image" and c.type(it["cursor"]) == "image"
    rest = c.itemcget(it["disk"], "image")
    papp.pad_axes.update({0: 32767})
    papp.stick_live(c)
    assert c.itemcget(it["disk"], "image") != rest
    assert str(papp.disk(it["r"], rim=True)) == c.itemcget(it["disk"], "image")
    papp.place(c, it["cursor"], 10, 20)
    assert c.coords(it["cursor"]) == [10, 20]


# ---------------------------------------------------------------- triggers
def test_trigger_cursors_climb_their_arcs_with_the_pressure(papp):
    c = papp.page_canvas["triggers"]
    lt, rt = (papp.overlay_items[c][k] for k in ("LT", "RT"))
    papp.pad_axes.update({2: 32767, 5: -32767})        # LT full, RT released
    papp.trigger_live(c)
    (cx, cy), r = lt["centre"], lt["r"]
    assert c.coords(lt["cursor"]) == pytest.approx([cx, cy - r])                     # top of its arc
    assert c.itemcget(lt["label"], "text") == "100" and c.itemcget(rt["label"], "text") == ""
    (rx, ry), rr = rt["centre"], rt["r"]
    assert c.coords(rt["cursor"]) == pytest.approx([rx - rr, ry])                    # released: its base
    assert c.coords(lt["label"])[0] == pytest.approx(cx + 45 * papp.s)
    papp.pad_axes.update({2: round(-32767 + 65534 * 17 / 255)})
    papp.trigger_live(c)
    assert c.itemcget(lt["label"], "text") == "6"                                    # rounded down, like the app
    assert len([i for i in c.find_withtag("overlay") if c.type(i) == "image"]) == 4   # 2 arcs, 2 cursors


def test_the_arc_shows_the_range_and_the_value_sent(papp):
    """Like the official arcs: dark outside the trigger's range; beside the cursor (still at the travel) the value
    the controller sends, the travel mapped through the range."""
    c = papp.page_canvas["triggers"]
    lt = papp.overlay_items[c]["LT"]
    t = papp.v["triggers"]
    arc = c.itemcget(lt["arc"], "image")
    t["left_start"].set(94)                                  # 37 %
    papp.pad_axes.update({2: round(-32767 + 65534 * .65), 5: -32767})
    papp.trigger_live(c)
    assert c.itemcget(lt["arc"], "image") != arc and lt["range"] == (94 / 255, 1.0)
    assert c.itemcget(lt["label"], "text") == "44"           # (65 - 36.9) / 63.1, rounded down
    papp.pad_axes.update({2: round(-32767 + 65534 * .3)})
    papp.trigger_live(c)
    assert c.itemcget(lt["label"], "text") == ""             # inside the dead zone: nothing sent
    t["left_end"].set(94)                                    # no range left: all or nothing at its point
    papp.pad_axes.update({2: 32767})
    papp.trigger_live(c)
    assert c.itemcget(lt["label"], "text") == "100"
    t["left_start"].set(0), t["left_end"].set(255)
    papp.pad_axes.clear()
    papp.trigger_live(c)


def test_the_drawing_has_no_trigger_overlay(app):
    c = app.page_canvas["triggers"]
    assert c not in app.overlay_items
    app.page = "triggers"
    app.animate()                                       # nothing to move
    app.page = "home"


# ---------------------------------------------------------------- vibration
def test_vibration_rings_pulse_while_a_trigger_is_held(papp, monkeypatch):
    c = papp.page_canvas["rumble"]
    lt, rt = (papp.overlay_items[c][k] for k in ("LT", "RT"))
    papp.pad_axes.update({2: 32767})
    papp.vibration_live(c, 0.0)
    assert c.itemcget(lt, "state") == "normal" and c.itemcget(rt, "state") == "hidden"
    first = c.itemcget(lt, "image")
    papp.vibration_live(c, 1 / overlays.RING_FPS)       # next frame
    assert c.itemcget(lt, "image") != first
    papp.pad_axes.clear()
    papp.vibration_live(c, 0.0)
    assert c.itemcget(lt, "state") == "hidden"


def test_vibration_rings_of_the_drawing_are_circles(app):
    c = app.page_canvas["rumble"]
    lt = app.overlay_items[c]["LT"]
    assert c.type(lt) == "oval"
    app.pad_axes.update({2: 32767})
    app.vibration_live(c, 0.0)
    assert c.itemcget(lt, "state") == "normal"
    app.pad_axes.clear()


@pytest.mark.parametrize("page", ["sticks", "triggers", "rumble"])
def test_animate_moves_the_overlay_of_the_visible_page(papp, page):
    papp.page = page
    papp.pad_axes.update({0: 32767, 2: 32767})
    papp.animate()
    c = papp.page_canvas[page]
    items = papp.overlay_items[c]
    if page == "sticks":
        assert c.itemcget(items["L3"]["label"], "text") == "100"
    elif page == "triggers":
        assert c.itemcget(items["LT"]["label"], "text") == "100"
    else:
        assert c.itemcget(items["LT"], "state") == "normal"
    papp.page = "home"


# ---------------------------------------------------------------- the official icons without Pillow
def test_official_icons_without_pillow_are_not_shown(monkeypatch, icons):
    from ultimate2.gui import official
    monkeypatch.setattr(official, "pictures", lambda: dict(icons))
    a = make_app(monkeypatch)
    try:
        monkeypatch.setitem(sys.modules, "PIL", None)
        a._photos.clear()
        assert a.image("gear", 17) is None
    finally:
        a.destroy()


def test_link_icon_is_the_official_one_when_connected(papp):
    papp.set_connected(("1.10", None))
    assert papp.pill.find_withtag("link") and papp.fw_label.cget("text").endswith("V1.10")
    papp.set_connected(None)
    assert not papp.pill.find_withtag("link")
    papp.set_connected(False)


def test_disk_is_cached(papp):
    assert papp.disk(40) is papp.disk(40) and papp.disk(40).width() == 80
    assert papp.disk(40, rim=True) is not papp.disk(40)


def test_holding_a_trigger_runs_its_motor(app, monkeypatch):
    """The official vibration test: LT runs the left motor, RT the right one, until released or the page is left."""
    from ultimate2 import device, discovery
    motors = []

    class Motor:
        def __init__(self, node):
            self.node, self.sent, self.closed = node, [], False
            motors.append(self)

        def set(self, strong, weak):
            self.sent.append((strong, weak))

        def close(self):
            self.closed = True
    monkeypatch.setattr(device, "Rumble", Motor)
    app._rumble, app._rumble_retry = None, 0
    app.v["rumble_l"].set(5)
    app.v["rumble_r"].set(5)
    app.show("rumble")
    c = app.page_canvas["rumble"]
    app.vibration_live(c, 0.0)                          # no rumble node: nothing, looked for again in 2 s
    app.pad_axes[2] = 32767
    app.vibration_live(c, 0.0)
    assert motors == [] and app._rumble_retry > 0
    monkeypatch.setattr(discovery, "find_rumble_node", lambda usb_dir: "/dev/input/event9")
    app._rumble_retry = 0
    app.vibration_live(c, 0.0)
    app.pad_axes[5] = 32767
    app.vibration_live(c, 0.0)
    app.pad_axes.clear()
    app.vibration_live(c, 0.0)
    assert motors[0].node == "/dev/input/event9" and motors[0].sent == [(0xFFFF, 0), (0xFFFF, 0xFFFF), (0, 0)]
    app.pad_axes[5] = 32767
    app.vibration_live(c, 0.0)
    app.show("home")
    app.animate()                                       # the test ends with its page
    assert motors[0].sent[-2:] == [(0, 0xFFFF), (0, 0)]
    app.show("rumble")
    app.v["rumble_r"].set(2)                            # the strength follows the page's slider
    app.vibration_live(c, 0.0)
    assert motors[0].sent[-1] == (0, round(2 / 5 * 0xFFFF))
    app.show("home")
    app.animate()

    def gone(*a):
        raise OSError("unplugged")
    motors[0].set = gone
    app.show("rumble")
    app.vibration_live(c, 0.0)                          # unplugged: dropped, found again later
    assert app._rumble is None and motors[0].closed
    app._rumble_retry = 0
    app.vibration_live(c, 0.0)
    motors[1].set = gone
    motors[1].close = gone
    app.vibration_live(c, 0.0)                          # nothing to close either
    assert app._rumble is None
    monkeypatch.setattr(discovery, "find_devices", gone)
    app._rumble_retry = 0
    app.vibration_live(c, 0.0)                          # no device at all
    assert app._rumble is None and len(motors) == 2
    app.pad_axes.clear()
    app.show("home")
