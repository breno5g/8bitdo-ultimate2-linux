"""The Profiles page's ••• menu: move, copy, rename, deactivate and delete a profile (macros included)."""
import pytest

from ultimate2 import config, macros
from ultimate2.gui import theme
from ultimate2.gui.widgets import Pill
from ultimate2.protocol import MACRO_AREA

from .conftest import BACKUP, click, pump, row_text

STEPS = [{"ms": 80, "buttons": ["B"], "ls": [127, 127], "rs": [127, 127]},
         {"ms": 0, "buttons": [], "ls": [127, 127], "rs": [127, 127]}]


@pytest.fixture(autouse=True)
def lib(monkeypatch, tmp_path):
    """A private macro library (the controller's macros join it when the record is read)."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))


def record(fake, custom=(0,), macro=False):
    """Config bytes with the ``custom`` slots enabled (named "P<n>"); ``macro`` puts a macro on A of slot 0, its
    steps in the fake's flash."""
    doc = config.decode(BACKUP)
    for n in custom:
        config.default_slot(doc, n, f"P{n + 1}")
    if macro:
        entry = {"slot": 0, "macro": 1, "name": "turbo", "trigger": "A", "cycles": 1, "interval_ms": 0, "steps": STEPS}
        for s, i, data in macros.plan(doc, [entry]):
            fake.macros(doc["gamepad_mode"], s)[i * MACRO_AREA:i * MACRO_AREA + len(data)] = data
    return config.encode(doc, BACKUP)[0]


def saved(fake):
    return config.decode(bytes(fake.cfg))["slots"]


def labels(a):
    return [a.popup.canvas.itemcget(t, "text") for t in a.popup.labels]


def answer(a, text):
    click(a, {w.text: w for w in a.macro_box.winfo_children() if isinstance(w, Pill)}[text])


def written(a):
    pump(a, lambda: "Salvo no controle" in a.status.cget("text") and not a.busy)


def lit(m):
    return any(m.itemcget(i, "fill") == theme.SLOT_LIT for i in m.find_all() if m.type(i) == "rectangle")


def test_menus_of_an_empty_and_a_custom_profile(mk, fake):
    a = mk(record(fake))
    a.show("profiles")
    m = a.slot_menus[2]
    click(a, m)                                           # an empty slot: rename or turn it on
    assert labels(a) == ["Renomear", "Ativar"] and lit(m)
    assert a.popup.winfo_x() == m.winfo_rootx() + m.winfo_width() + round(12 * a.s)
    a.popup.choose(1)
    a.update()
    assert not lit(m) and a.slot == 2 and a.v["enabled"].get() and row_text(a, 2) == "Perfil 3"
    a.slot_menu(0)                                        # a custom profile: the official rows, plus Copy to
    assert labels(a) == ["Mover para o Perfil 2", "Mover para o Perfil 3", "Copiar para o Perfil 2",
                         "Copiar para o Perfil 3", "Renomear", "Desativar", "Excluir"]
    a.popup.choose(4)                                     # rename in place
    entry = a.rename_entry
    entry.delete(0, "end")
    entry.insert(0, "Racing")
    click(a, entry, "<Return>")
    assert a.rename_entry is None and row_text(a, 0) == "Racing"
    a.slot_menu(0)
    a.popup.choose(5)                                     # Deactivate: the profile is kept, turned off
    a.update()
    assert a.slot == 0 and not a.v["enabled"].get()


def test_copy_to_an_empty_slot_brings_its_macros(mk, fake):
    a = mk(record(fake, macro=True))
    mode = a.doc["gamepad_mode"]
    a.copy_slot(0, 2)
    written(a)
    slots = saved(fake)
    assert slots[2] == slots[0] and slots[0]["flag"] == "enabled" and slots[0]["name"] == "P1"
    data = macros.encode_steps(STEPS)
    assert fake.macros(mode, 2)[MACRO_AREA:MACRO_AREA + len(data)] == data
    assert row_text(a, 2) == "P1"


def test_move_empties_the_source(mk, fake):
    a = mk(record(fake))
    a.v["name"].set("Corrida")                            # an edit not saved yet goes along
    a.copy_slot(0, 1, move=True)
    written(a)
    slots = saved(fake)
    assert slots[1]["name"] == "Corrida" and slots[1]["flag"] == "enabled"
    assert slots[0]["flag"] != "enabled" and slots[0]["name"] == ""
    assert row_text(a, 0) == "Null" and row_text(a, 1) == "Corrida"


def test_replacing_a_custom_profile_asks_first(mk, fake):
    a = mk(record(fake, custom=(0, 1)))
    before = bytes(fake.cfg)
    a.copy_slot(0, 1)
    assert "Substituir o Perfil 2 pelo Perfil 1?" in [w.cget("text") for w in a.macro_box.winfo_children()
                                                      if not isinstance(w, Pill)]
    answer(a, "Cancelar")
    pump(a)
    assert bytes(fake.cfg) == before
    a.copy_slot(0, 1)
    answer(a, "Sim")
    written(a)
    assert saved(fake)[1]["name"] == "P1"


def test_delete_asks_then_empties_the_slot(mk, fake):
    a = mk(record(fake, custom=(0, 1)))
    a.delete_slot(1)
    answer(a, "Sim")
    written(a)
    slots = saved(fake)
    assert slots[1]["flag"] != "enabled" and slots[1]["name"] == "" and slots[0]["flag"] == "enabled"
    assert row_text(a, 1) == "Null"


def test_write_waits_for_a_running_job_and_refuses_on_bluetooth(mk, fake):
    a = mk(record(fake))
    doc = a.slot_doc()
    a.empty_slot(doc, 0)
    a.readonly = True
    try:
        a.write_record(doc)
        assert "Somente leitura" in a.status.cget("text")
    finally:
        a.readonly = False
    a.busy = True
    a.write_record(doc)
    a.busy = False
    written(a)
    assert saved(fake)[0]["flag"] != "enabled"


def test_menu_icons_from_the_official_app(shared_app, mk, fake, tmp_path, monkeypatch):
    """The move rows use the official tray picture without its transparent margin."""
    from PIL import Image
    tray = tmp_path / "plat.png"
    pic = Image.new("RGBA", (52, 52), (0, 0, 0, 0))
    pic.paste((180, 180, 180, 255), (16, 17, 36, 35))       # 20 x 18 of picture in a 52 px square
    pic.save(tray)
    a = mk(record(fake))
    monkeypatch.setattr(a, "pictures", {"menu-plat-2": str(tray), "menu-plat-3": str(tray)})
    monkeypatch.setattr(a, "_photos", {})
    a.slot_menu(0)
    img = a.popup.rows[0][1]
    assert (img.width(), img.height()) == (round(20 * 18 / 18 * a.s), round(18 * a.s))
    a.popup.close()


@pytest.mark.parametrize("bad", ["macro", "record"])
def test_a_write_the_controller_did_not_keep_is_reported(mk, fake, monkeypatch, bad):
    from ultimate2 import device
    a = mk(record(fake, macro=True))
    if bad == "macro":
        real, calls = device.Device.read_macro, []

        def read_macro(self, *args):
            calls.append(args)
            return real(self, *args) if len(calls) == 1 else b"junk"
        monkeypatch.setattr(device.Device, "read_macro", read_macro)
    else:
        monkeypatch.setattr(config, "same", lambda *args: False)
    a.copy_slot(0, 2)
    pump(a, lambda: not a.busy and "verificação falhou" in a.status.cget("text"))
