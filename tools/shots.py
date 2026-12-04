"""Render every u2gui page against the emulated controller and save one PNG per page.

    xvfb-run -a -s "-screen 0 1280x900x24" python tools/shots.py OUT_DIR [LANG]

Used to regenerate docs/screenshots and to review the interface without a controller plugged in. The official
renders are used when the official app is installed (see ultimate2.gui.official); set U2_OFFICIAL_APP=/nonexistent
to see the vector drawing instead.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests")]

from fake_device import FakeController  # noqa: E402
from ultimate2 import config, discovery  # noqa: E402
from ultimate2.gui import app as app_mod, catalog  # noqa: E402


class Patch:
    """The bit of pytest's monkeypatch FakeController.install needs."""

    @staticmethod
    def setattr(obj, name, value):
        setattr(obj, name, value)


def demo_config():
    """The blank fixture with a custom profile in slot 1, a couple of remapped buttons and LED colours."""
    base = open(os.path.join(ROOT, "tests", "fixtures", "blank_config.bin"), "rb").read()
    doc = config.decode(base)
    config.default_slot(doc, 0, "FPS")
    slot = doc["slots"][0]
    slot["mapping"]["P1"], slot["mapping"]["P2"] = "A", "B"
    return config.encode(doc, base)[0]


def main(out, lang="en"):
    from PIL import ImageGrab  # only this dev tool needs Pillow
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp()
    os.environ["XDG_CONFIG_HOME"] = os.environ["XDG_DATA_HOME"] = tmp
    app_mod.save_settings({"lang": lang})
    discovery.SYS = os.path.join(tmp, "no-sys")
    fake = FakeController(cfg=demo_config()).install(Patch)
    app = app_mod.App()
    app.geometry("+0+0")
    steps = [(p, lambda p=p: app.show(p)) for p in ["home", "profiles", "firmware"]]
    steps += [(key, lambda key=key: app.show(key)) for _t, key in catalog.sections(app.model)]
    steps += [("buttons-back", lambda: (app.show("buttons"), app.map_view("back"))),
              ("picker", lambda: (app.map_view("front"), app.open_picker("A"))),
              ("settings", lambda: (app.show("home"), app.open_settings()))]

    def shoot(i=0):
        if i:
            x, y = app.winfo_rootx(), app.winfo_rooty()
            ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()),
                           xdisplay=os.environ["DISPLAY"]).save(os.path.join(out, f"{steps[i - 1][0]}.png"))
            print(steps[i - 1][0], flush=True)
        if i == len(steps):
            app.destroy()
            return
        steps[i][1]()
        app.after(700, shoot, i + 1)

    app.after(2500, shoot)
    app.mainloop()
    fake.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
