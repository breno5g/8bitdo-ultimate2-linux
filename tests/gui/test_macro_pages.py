"""The Macros tab: picking a button, the library and its menu, writing macros to the controller, the name page, the
dialogs, the editor and recording from the controller."""
import re
import time
import tkinter as tk

import pytest

from ultimate2 import config, macros, models
from ultimate2.gui import i18n, macro_book as book, macro_pages, theme
from ultimate2.gui.widgets import Pill
from ultimate2.protocol import MACRO_AREA

from .conftest import BACKUP, cfg_with, click, fire, pump, texts, walk


def step(ms, buttons=(), ls=(127, 127)):
    return {"ms": ms, "buttons": list(buttons), "ls": list(ls), "rs": [127, 127]}


STEPS = [step(100, ["B"]), step(50, ["A", "B"]), step(0)]


@pytest.fixture
def lib(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path


def on_controller(fake, assign, slot_cfg=None):
    """Config bytes whose slot 0 plays ``assign`` (``{button: (record, name, steps)}``), steps put in the fake's flash."""
    doc = config.decode(slot_cfg or cfg_with(0))
    entries = [{"slot": 0, "macro": i, "name": n, "trigger": k, "cycles": 1, "interval_ms": 0, "steps": st}
               for k, (i, n, st) in assign.items()]
    for s, i, data in macros.plan(doc, entries):
        fake.macros(doc["gamepad_mode"], s)[i * MACRO_AREA:i * MACRO_AREA + len(data)] = data
    return config.encode(doc, BACKUP)[0]


@pytest.fixture(autouse=True)
def reset(shared_app):
    """The shared App back to the tab's first state: no button chosen, no macro open, not recording."""
    yield
    a = shared_app
    if getattr(a, "popup", None) is not None and a.popup.winfo_exists():
        a.popup.close()
    if a.recording:
        a.stop_recording()
    a.macro_key, a.editing = None, None
    a.macro_side.place_forget()
    a.put(a.macro_hint, 46, 211 - 170)
    a.paint_labels()


@pytest.fixture
def tab(mk, lib):
    """The Macros tab of an enabled profile, with the library macro ``teste``."""
    book.save(dict(book.blank("teste"), cycles=3, interval_ms=40, uniform=False, steps=STEPS))
    a = mk(cfg_with(0))
    a.show("macros")
    return a


def sample(a):
    """One recording tick now (the pending one cancelled, so a single tick chain stays)."""
    a.after_cancel(a._rec_job)
    a.sample_recording()


@pytest.fixture
def pics(shared_app, icons):
    """The official pictures (fake ones) for the images the macro pages ask for on the fly."""
    shared_app.pictures, shared_app._photos = icons, {}
    yield shared_app
    shared_app.pictures = {}
    shared_app.apply_skin(shared_app.skin)                  # no label left showing one of those pictures
    shared_app._photos = {}


def menu_labels(a):
    """The labels of the open popup menu."""
    return [a.popup.canvas.itemcget(t, "text") for t in a.popup.labels]


def outside(a):
    """A click elsewhere, which the popup's grab hands to the popup itself."""
    script = a.popup.bind("<Button-1>")
    a.tk.eval(re.sub(r"%.", lambda m: str(a.popup) if m.group() == "%W" else "0", script))
    a.update()


def choose(a, i):
    a.popup.choose(i)
    a.update()


def dialog_pills(a):
    return {w.text: w for w in a.macro_box.winfo_children() if isinstance(w, Pill)}


def dialog_text(a):
    return next(w.cget("text") for w in a.macro_box.winfo_children() if isinstance(w, tk.Label))


def list_texts(a):
    c = a.macro_list
    return [(c.itemcget(i, "text"), c.itemcget(i, "fill")) for i in c.find_all() if c.type(i) == "text"]


def label(a, b, store="macro_label_items"):
    it = getattr(a, store)[b]
    c = it["canvas"]
    return c.itemcget(it["text"], "text"), c.itemcget(it["text"], "fill"), c.itemcget(it["sel"], "outline")


# ---------------------------------------------------------------- tab
def test_a_click_on_a_button_lists_the_library(tab):
    a = tab
    assert a.macro_hint.winfo_manager() == "place" and not a.macro_side.winfo_manager()
    for key in ("Home", "Star", "Nope"):                   # no macro on Home and Star
        a.macro_key_clicked(key)
    assert a.macro_key is None
    a.part_clicked("A", "macro")
    assert a.macro_key == "A" and a.macro_title.cget("text") == a.display.get("A", "A")
    assert not a.macro_hint.winfo_manager() and a.macro_side.winfo_manager() == "place"
    assert label(a, "A")[2] == theme.FG and label(a, "B")[2] == ""           # the chosen button is framed
    assert list_texts(a) == [("teste", theme.GLYPH)]
    book.save(book.blank("Alpha"))
    a.paint_macro_list()
    assert [t for t, _f in list_texts(a)] == ["Alpha", "teste"]
    c = a.macro_list
    fire(a, c, "dots1")
    assert menu_labels(a) == ["Ativar neste botão", "Renomear", "Copiar", "Excluir"]
    assert c.find_withtag("lit")                             # the ••• of the row stays lit while it is open
    fire(a, a.popup.canvas, "row1", "<Enter>")
    assert a.popup.canvas.itemcget(a.popup.labels[1], "fill") == theme.FG
    fire(a, a.popup.canvas, "row1", "<Leave>")
    assert a.popup.canvas.itemcget(a.popup.labels[1], "fill") == theme.SUBTLE
    click(a, a.popup, "<Escape>")
    assert not a.popup.winfo_exists() and not c.find_withtag("lit")
    fire(a, c, "dots0")
    click(a, a.popup.canvas)                                 # inside it: still open
    assert a.popup.winfo_exists()
    outside(a)
    assert not a.popup.winfo_exists()
    fire(a, c, "row1")                                       # teste, the second row
    assert a.page == "macroedit" and a.edit_title.cget("text") == "teste"
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        click(a, c, seq)


def test_view_buttons_switch_the_render(tab):
    a = tab
    a.macro_view("back")
    assert a.page_canvas["macros"] is a.macro_back and not a.macro_canvas.winfo_manager()
    click(a, a.macro_view_btns["front"][0])
    assert a.page_canvas["macros"] is a.macro_canvas and not a.macro_back.winfo_manager()


def test_the_tab_over_the_official_renders(oapp):
    oapp.show("macros")
    assert oapp.macro_back.find_withtag("photo") and oapp.macro_view_btns["back"][0].master.winfo_manager() == "place"
    assert set(oapp.macro_label_items) >= {"A", "LB", "P1"}               # front and back views labelled


def test_macro_used_only_on_models_with_macro_steps(tab, monkeypatch):
    a = tab
    with monkeypatch.context() as m:
        m.setattr(a, "model", models.ULTIMATE_24G)
        assert a.macro_used() == ({}, {})
    doc, a.doc = a.doc, None
    assert a.macro_used() == ({}, {})
    a.doc = doc


# ---------------------------------------------------------------- writing to the controller
def test_activate_and_deactivate(tab, fake):
    a = tab
    a.activate_macro("teste")                               # no button chosen yet
    a.macro_key_clicked("A")
    a.activate_macro("nada")                                # not in the library
    assert not a.busy
    a._save_job = a.after(10 ** 6, lambda: None)            # a pending autosave goes with the macro
    fire(a, a.macro_list, "dots0")
    choose(a, 0)
    assert a._save_job is None
    pump(a)
    assert book.assignments(a.doc, 0) == {"A": (0, "teste")}
    assert fake.macros(a.doc["gamepad_mode"], 0)[:30] == macros.encode_steps(STEPS)
    assert label(a, "A")[:2] == ("M1", theme.ACCENT) and label(a, "A", "label_items")[:2] == ("M1", theme.ACCENT)
    assert list_texts(a) == [("teste", theme.ACCENT)] and a.status.cget("text") == "✓ Salvo no controle."
    fire(a, a.macro_list, "dots0")
    assert menu_labels(a)[0] == "Desativar"
    choose(a, 0)
    pump(a)
    assert book.assignments(a.doc, 0) == {} and list_texts(a) == [("teste", theme.GLYPH)]


def test_a_disabled_profile_becomes_custom(mk, lib):
    book.save(dict(book.blank("teste"), steps=STEPS))
    a = mk(BACKUP)
    a.show("macros")
    a.macro_key_clicked("X")
    assert not a.v["enabled"].get()
    a.activate_macro("teste")
    pump(a)
    assert a.doc["slots"][0]["flag"] == "enabled" and book.assignments(a.doc, 0) == {"X": (0, "teste")}


def test_the_four_macro_limit(mk, lib, fake):
    book.save(dict(book.blank("teste"), steps=STEPS))
    a = mk(on_controller(fake, {k: (i, "teste", STEPS) for i, k in enumerate(("Up", "A", "B", "X"))}))
    a.show("macros")
    assert [label(a, k)[0] for k in ("Up", "A", "B", "X")] == ["M1"] * 4
    a.macro_key_clicked("Y")
    a.activate_macro("teste")
    assert not a.busy and dialog_text(a) == "O limite de macros que o controle carrega foi atingido."
    click(a, dialog_pills(a)["OK"])
    assert not a.dialog.winfo_manager() and not a.dialog.find_withtag("macro")


def test_a_failed_write_says_so(tab, monkeypatch):
    a = tab
    a.macro_key_clicked("A")
    with monkeypatch.context() as m:
        m.setattr(macro_pages.config, "same", lambda new, old: False)
        a.activate_macro("teste")
        pump(a)
    assert dialog_text(a) == "Falha ao salvar. Tente de novo." and a.status.cget("text") == ""
    click(a, dialog_pills(a)["Sim"])
    monkeypatch.setattr(macro_pages.macros, "plan", lambda doc, entries: [(0, 0, b"\x01" * 10)])
    monkeypatch.setattr(type(a), "run", lambda self, label, job, done, fail=None: job(type("D", (), {
        "write_macro": lambda *x: None, "read_macro": lambda *x: b"\x02" * 10})()))
    with pytest.raises(IOError):                            # the steps read back differ
        a.activate_macro("teste")
    a.macro_loading(False)


def test_loading_spins_until_done(tab):
    a = tab
    a.macro_loading(True)
    ring = lambda: a.dialog.itemcget(a.dialog.find_withtag("arc")[0], "image")
    first = ring()
    pump(a, lambda: ring() != first, timeout=1)              # the next frame of the turning ring
    assert len(a.dialog.find_withtag("arc")) == 1 and "Carregando" in texts(a.dialog)
    a.macro_loading(False)
    a.macro_loading(False)                                  # nothing turning: nothing to stop
    assert not a.dialog.find_withtag("spin") and not a.dialog.winfo_manager()


def test_controller_macros_join_the_library(mk, lib, fake):
    book.save(book.blank("teste"))
    cfg = on_controller(fake, {"A": (0, "teste", STEPS), "B": (1, "Outra", [step(20, ["X"]), step(0)])})
    a = mk(cfg)
    assert book.names() == ["Outra", "teste"] and book.load("teste")["steps"] == []        # kept as it was
    assert book.load("Outra")["steps"] == [step(20, ["X"]), step(0)]
    book.delete("Outra")
    a.import_device_macros(a.doc, {})
    a.import_device_macros(a.doc, {(0, 0): macros.encode_steps(STEPS)})                    # B's steps were not read
    assert book.names() == ["teste"]


# ---------------------------------------------------------------- name page
def test_new_macro_name(tab):
    a = tab
    a.macro_key_clicked("A")
    a.macro_name_page("new")
    assert a.page == "macroname" and a.macro_name.get() == ""
    assert a.macro_placeholder.winfo_manager() == "place"
    a.macro_name.set("ab-c")                                 # dropped silently
    assert a.macro_name.get() == "abc" and not a.macro_placeholder.winfo_manager()
    assert a.macro_ok.fg == theme.DIALOG_OK                  # the official OK keeps its colour
    a.macro_name.set("")
    assert a.macro_placeholder.winfo_manager() == "place" and a.macro_ok.fg == theme.DIALOG_OK
    a.macro_name_ok()                                        # no name: a page says so
    assert a.page == "macroname" and a.macro_taken_text.cget("text") == "Digite o nome da macro."
    click(a, next(w for w in a.macro_taken.winfo_children() if isinstance(w, Pill)))
    a.macro_name.set("teste")
    click(a, a.macro_entry, "<Return>")
    assert a.macro_taken.winfo_manager() == "place"
    assert a.macro_taken_text.cget("text") == "Já existe uma macro com esse nome"
    click(a, next(w for w in a.macro_taken.winfo_children() if isinstance(w, Pill)))
    assert not a.macro_taken.winfo_manager()
    click(a, a.macro_placeholder)
    a.macro_name.set("nova")
    a.macro_name_ok()
    assert a.page == "macroedit" and a.editing["new"] and a.editing["items"] == [] and "nova" not in book.names()
    cancel = next(w for w in walk(a.pages["macroname"]) if isinstance(w, Pill) and w.text == "Cancelar")
    click(a, cancel)
    assert a.page == "macros"


def test_copy(tab):
    a = tab
    a.macro_key_clicked("A")
    fire(a, a.macro_list, "dots0")
    choose(a, 2)
    assert a.page == "macroname" and a.macro_name.get() == "teste1"
    a.macro_name_ok()
    assert a.page == "macros" and book.names() == ["teste", "teste1"] and book.load("teste1")["steps"] == STEPS


def test_rename_follows_the_buttons_that_play_it(mk, lib, fake):
    book.save(dict(book.blank("teste"), steps=STEPS))
    book.save(book.blank("solta"))
    a = mk(on_controller(fake, {"A": (0, "teste", STEPS)}))
    a.show("macros")
    a.macro_key_clicked("A")
    a.macro_name_page("rename", "teste")
    a.macro_name_ok()                                        # the same name
    assert a.page == "macros" and not a.busy
    a.macro_name_page("rename", "solta")
    a.macro_name.set("livre")
    a.macro_name_ok()
    assert not a.busy and book.names() == ["livre", "teste"]
    fire(a, a.macro_list, "dots0")
    choose(a, 1)
    a.macro_name.set("novo")
    a.macro_name_ok()
    pump(a)
    assert book.names() == ["livre", "novo"] and book.assignments(a.doc, 0) == {"A": (0, "novo")}


def test_delete_asks_and_stops_the_buttons_that_play_it(mk, lib, fake):
    book.save(dict(book.blank("teste"), steps=STEPS))
    book.save(book.blank("solta"))
    a = mk(on_controller(fake, {"A": (0, "teste", STEPS), "B": (1, "teste", STEPS)}))
    a.show("macros")
    a.macro_key_clicked("A")
    fire(a, a.macro_list, "dots0")
    choose(a, 3)
    assert dialog_text(a) == "Excluir esta macro?"
    click(a, dialog_pills(a)["Cancelar"])
    assert book.names() == ["solta", "teste"]
    a.delete_macro("solta")
    click(a, dialog_pills(a)["Sim"])
    assert book.names() == ["teste"] and not a.busy
    a.delete_macro("teste")
    click(a, dialog_pills(a)["Sim"])
    pump(a)
    assert book.names() == [] and book.assignments(a.doc, 0) == {}
    assert a.macro_list.find_all() == () and label(a, "A")[1] != theme.ACCENT


# ---------------------------------------------------------------- editor
def chips(a):
    tags = [a.row.gettags(i)[0] for i in a.row.find_all() if a.row.gettags(i)]
    return list(dict.fromkeys(t for t in tags if t.startswith("ev")))


def gap_entries(a):
    return [w for w in a.row.winfo_children() if isinstance(w, tk.Entry)]


def test_editor_opens_a_library_macro(tab):
    a = tab
    a.open_macro("nada")
    assert a.page == "macros"
    a.open_macro("teste")
    e = a.editing
    assert a.page == "macroedit" and e["items"] == book.to_items(STEPS) and not e["new"]
    assert a.edit_mode == "multiple" and a.edit_vars["interval"].get() == "40" and a.edit_vars["repeat"].get() == "3"
    assert "Várias vezes" in texts(a.mode_box) and len(a.interval_widgets) == 7
    assert [w.cget("state") for w in gap_entries(a)] == ["normal"] * 2          # no uniform time
    assert a.row_hint.winfo_manager() == "" and a.delete_btn.winfo_manager() == ""
    click(a, a.mode_box)
    assert menu_labels(a) == ["Uma vez", "Repetida", "Várias vezes"]
    box_ink = lambda: next(a.mode_box.itemcget(i, "fill") for i in a.mode_box.find_all() if a.mode_box.type(i) == "text")
    assert box_ink() == theme.FG                                              # white while open
    choose(a, 1)
    assert box_ink() == theme.MACRO_INK
    assert a.edit_mode == "repeated" and e["cycles"] == "loop" and a.edit_vars["interval"].get() == "30"
    assert len(a.interval_widgets) == 4
    a.mode_menu()
    choose(a, 0)
    assert e["cycles"] == 1 and e["interval_ms"] == 0 and a.interval_widgets == []
    a.set_mode("single")
    a.mode_menu()
    choose(a, 2)
    assert a.edit_mode == "multiple" and e["cycles"] == 3 and e["interval_ms"] == 30


def test_editor_fields(tab):
    a = tab
    a.open_macro("teste")
    e, v = a.editing, a.edit_vars
    v["interval"].set("12a")
    assert v["interval"].get() == "12" and e["interval_ms"] == 12
    v["repeat"].set("5")
    assert e["cycles"] == 5
    v["repeat"].set("")
    assert a.number("repeat") == 0 and e["cycles"] == 1
    v["uniform_ms"].set("77")                               # no uniform time: nothing follows it
    assert e["uniform_ms"] == 30 and a.uniform_entry.cget("state") == "disabled"
    click(a, a.uniform_box)
    assert e["uniform"] and [it[1] for it in e["items"] if it[0] == "gap"] == [77, 77]
    assert gap_entries(a) == [] and "77" in texts(a.row)      # under a uniform time: white boxes, not fields
    v["uniform_ms"].set("99999")
    assert a.number("uniform_ms") == 0xFFFF and e["uniform_ms"] == 0xFFFF
    a.set_mode("repeated")
    v["repeat"].set("4")                                    # only Multiple counts repetitions
    assert e["cycles"] == "loop"
    a.set_uniform(False)
    gap = gap_entries(a)[0]
    gap.delete(0, "end")
    gap.insert(0, "8x")
    assert gap.get() == "8" and e["items"][1] == ("gap", 8)
    a.editing = None
    v["interval"].set("1")                                  # nothing open: nothing to update


def test_events_are_selected_and_deleted(tab):
    a = tab
    a.open_macro("teste")
    e = a.editing
    first = list(e["items"])                                # Bv, 100, Av, 50, and the two releases
    assert chips(a) == ["ev0", "ev2", "ev4", "ev5"]
    a.delete_event()                                        # nothing selected
    fire(a, a.row, "ev2")
    assert e["selected"] == 2 and a.delete_btn.winfo_manager() == "place"
    click(a, a.pages["macroedit"], "<KeyPress-Delete>")     # the event and the time after it
    assert e["items"] == [first[0], first[1], first[4], first[5]]
    assert e["selected"] is None and not a.delete_btn.winfo_manager()
    a.select_event(3)
    click(a, a.pages["macroedit"], "<KeyPress-BackSpace>")  # the last one: nothing after it
    assert e["items"] == [first[0], first[1], first[4]]
    a.select_event(2)
    click(a, a.delete_btn)                                  # the time before it goes with it
    assert e["items"] == [("event", "B", True)]
    a.select_event(0)
    a.delete_event()
    assert e["items"] == [] and a.row_hint.winfo_manager() == "place"
    a.clear_events()                                        # nothing to clear
    a.save_macro()                                          # nothing to save
    assert book.load("teste")["steps"] == STEPS


def test_clear_and_save(tab, mk, fake, monkeypatch):
    a = mk(on_controller(fake, {"A": (0, "teste", STEPS)}))
    a.show("macros")
    a.open_macro("teste")
    later = []
    monkeypatch.setattr(a, "after", lambda ms, f=None, *args: later.append(f) if ms == 3000 else
                        tk.Misc.after(a, ms, f, *args))
    click(a, a.clear_btn)
    assert a.editing["items"] == [] and a.save_btn.fill == theme.BTN_OFF
    a.editing["items"] = [("event", "X", True), ("gap", 20), ("event", "X", False), ("gap", 5)]
    click(a, a.save_btn)                                    # an edited macro: straight back to the tab
    assert a.page == "macros" and a.save_btn.fill == theme.TILE_HI and not later
    pump(a)
    assert book.load("teste")["steps"] == [step(20, ["X"]), step(5)]
    assert fake.macros(a.doc["gamepad_mode"], 0)[:20] == macros.encode_steps([step(20, ["X"]), step(5)])
    a.macro_name_page("new")
    a.macro_name.set("longa")
    a.macro_name_ok()
    a.editing["items"] = [it for k in range(150) for it in (("event", "A", True), ("gap", 1), ("event", "A", False),
                                                             ("gap", 1))]
    a.save_macro()                                          # a new one: Save in blue for a moment
    assert len(book.load("longa")["steps"]) == macros.APP_MAX_STEPS and not a.busy
    assert a.save_btn.fill == theme.ACCENT_DEEP and a.page == "macroedit"
    later[-1]()
    assert a.page == "macros" and a.save_btn.fill == theme.TILE_HI


def test_record_and_delete_buttons_in_english(tab, pics):
    a = tab
    i18n.LANG = "en"
    a.open_macro("teste")
    a.select_event(0)
    for c in (a.record_btn, a.delete_btn):
        assert [c.type(i) for i in c.find_all()] == ["image"]
    assert all(a.row.type(a.row.find_withtag(t)[0]) == "image" for t in chips(a))
    assert a.mode_box.find_all() and any(a.mode_box.type(i) == "image" for i in a.mode_box.find_all())
    a.toggle_recording()
    assert a.record_btn.itemcget(a.record_btn.find_all()[0], "image") == str(a.image("macro-stop", 46))
    a.stop_recording()
    a.macro_key_clicked("A")
    a.macro_menu(0, "teste", on=False)
    assert len(a.popup.canvas.find_withtag("row0")) == 3                # its icon beside the label
    a.popup.close()
    a.mode_menu()
    assert len(a.popup.canvas.find_withtag("row2")) == 3


def test_record_and_delete_buttons_drawn(tab):
    a = tab
    a.open_macro("teste")
    a.select_event(0)
    assert "Iniciar" in texts(a.record_btn) and "Excluir" in texts(a.delete_btn)
    a.editing["items"] = [("event", "LS_Up", True), ("gap", 5), ("event", "LS_Up", False)]
    a.paint_row()
    assert "L ↑" in texts(a.row)


# ---------------------------------------------------------------- recording
def test_recording_from_the_controller(tab):
    a = tab
    a.open_macro("teste")
    e = a.editing
    a.clear_events()
    a.stop_recording()                                      # not recording
    click(a, a.record_btn)
    assert a.recording and "Parar" in texts(a.record_btn)
    a.clear_events()                                        # not while recording
    a.delete_event()
    a.save_macro()
    a.pad_down.add("A")
    sample(a)
    assert e["items"] == [("event", "A", True)]
    a.recording["t"] = time.monotonic() - 0.25
    a.pad_down.discard("A")
    a.pad_axes[0] = 32767
    sample(a)
    gap = e["items"][1][1]
    assert 250 <= gap < 1000 and e["items"][2:] == [("event", "A", False), ("event", "LS_Right", True)]
    a.sample_recording()                                    # nothing changed
    assert len(e["items"]) == 4
    click(a, a.record_btn)
    assert a.recording is None and "Iniciar" in texts(a.record_btn)
    a.set_uniform(True)
    a.toggle_recording()
    a.pad_axes[0] = 0
    sample(a)
    assert e["items"][-2:] == [("gap", 30), ("event", "LS_Right", False)]
    back = next(w for w in walk(a.pages["macroedit"]) if isinstance(w, tk.Canvas) and "Voltar" in texts(w))
    click(a, back)
    assert a.recording is None and a.page == "macros"
    a.editing = None
    a.toggle_recording()                                    # no macro open
    assert a.recording is None


def test_recording_stops_at_the_step_limit(tab):
    a = tab
    a.open_macro("teste")
    e = a.editing
    e["items"] = [it for k in range(macros.APP_MAX_STEPS - 1) for it in (("event", "A", k % 2 == 0), ("gap", 1))]
    a.toggle_recording()
    a.pad_down.add("B")
    sample(a)
    assert a.recording is None and len(book.to_steps(e["items"])) > macros.APP_MAX_STEPS   # Save keeps 200
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        click(a, a.row, seq)


def test_drawn_without_pillow(tab, no_pillow):
    a = tab
    a.macro_key_clicked("A")
    assert [a.macro_list.type(i) for i in a.macro_list.find_withtag("dots0")].count("oval") == 3
    a.macro_menu(0, "teste", on=False)
    assert {a.macro_list.type(i) for i in a.macro_list.find_withtag("lit")} == {"polygon", "oval"}
    assert a.popup.canvas.type(a.popup.canvas.find_all()[0]) == "polygon"
    a.popup.close()
    a.macro_loading(True)
    assert [a.dialog.type(i) for i in a.dialog.find_withtag("arc")] == ["arc", "arc"]
    a.macro_loading(False)
    a.open_macro("teste")
    a.set_uniform(True)
    assert {a.uniform_box.type(i) for i in a.uniform_box.find_all()} == {"polygon", "line"}
    assert a.mode_box.type(a.mode_box.find_all()[0]) == "polygon"


def test_the_chosen_frame_never_takes_a_label_click(tab):
    """The 40 px frame lies over every label: Tk would count it as solid (no fill, no outline) and swallow the click."""
    a = tab
    for store in (a.macro_label_items, a.label_items):
        for it in store.values():
            assert it["canvas"].itemcget(it["sel"], "state") == "disabled"
    a.macro_key_clicked("A")
    it = a.macro_label_items["A"]
    assert it["canvas"].itemcget(it["sel"], "outline") == theme.FG          # still drawn on the chosen button


def test_hover_brightens_and_shows_the_hand(tab, pics):
    """Under the pointer: brighter, never a border, and the hand cursor (the user's rule)."""
    a = tab
    i18n.LANG = "en"
    a.macro_key_clicked("A")
    it = a.macro_label_items["Y"]
    fire(a, it["canvas"], "co:Y", "<Enter>")
    assert it["hover"] and it["canvas"].cget("cursor") == "hand2"
    assert it["canvas"].itemcget(it["sel"], "outline") == ""          # no frame: that one marks the chosen button
    fire(a, it["canvas"], "co:Y", "<Leave>")
    assert not it["hover"] and it["canvas"].cget("cursor") == ""
    c = a.macro_list
    fire(a, c, "row0", "<Enter>")
    assert c.find_withtag("rowlit") and c.cget("cursor") == "hand2"
    fire(a, c, "row0", "<Leave>")
    assert not c.find_withtag("rowlit") and c.cget("cursor") == ""
    dots = c.find_withtag("dots0")[-1]
    before = c.itemcget(dots, "image")
    fire(a, c, "dots0", "<Enter>")
    assert c.itemcget(dots, "image") != before and c.cget("cursor") == "hand2"
    fire(a, c, "dots0", "<Leave>")
    assert c.itemcget(dots, "image") == before
    front, _label = a.macro_view_btns["front"]
    click(a, front, "<Enter>")
    assert front.hovered
    click(a, front, "<Leave>")
    a.macro_menu(0, "teste", on=False)
    p = a.popup
    fire(a, p.canvas, "row1", "<Enter>")                                 # Rename: lit box, white label and icon
    assert p.canvas.find_withtag("lit") and p.canvas.itemcget(p.labels[1], "fill") == theme.FG
    fire(a, p.canvas, "row0", "<Enter>")                                 # Activate: no white icon of its own
    fire(a, p.canvas, "row0", "<Leave>")
    assert not p.canvas.find_withtag("lit")
    p.close()
    a.open_macro("teste")
    click(a, a.mode_box, "<Enter>")
    assert next(a.mode_box.itemcget(i, "fill") for i in a.mode_box.find_all() if a.mode_box.type(i) == "text") == theme.FG
    a.mode_menu()
    click(a, a.mode_box, "<Leave>")                                      # its list is open: it stays white
    click(a, a.mode_box, "<Enter>")
    a.popup.close()
    click(a, a.mode_box, "<Leave>")
    a.select_event(0)
    click(a, a.delete_btn, "<Enter>")
    assert a.delete_hover
    click(a, a.delete_btn, "<Leave>")
    fire(a, a.row, "ev0", "<Enter>")
    assert a.row.cget("cursor") == "hand2"
    fire(a, a.row, "ev0", "<Leave>")
    assert a.row.cget("cursor") == ""
    click(a, a.save_btn, "<Enter>")
    assert a.save_btn.hovered
    click(a, a.save_btn, "<Leave>")


def test_hover_drawn_without_pillow(tab, no_pillow):
    a = tab
    a.macro_key_clicked("A")
    c = a.macro_list
    fire(a, c, "row0", "<Enter>")
    assert [c.type(i) for i in c.find_withtag("rowlit")] == ["polygon"]
    fire(a, c, "dots0", "<Enter>")
    assert {c.itemcget(i, "fill") for i in c.find_withtag("dots0") if c.type(i) == "oval"} == {theme.GLYPH}
    a.macro_menu(0, "teste", on=False)
    fire(a, a.popup.canvas, "row1", "<Enter>")
    assert a.popup.canvas.type(a.popup.canvas.find_withtag("lit")[0]) == "polygon"
    a.popup.close()
    a.open_macro("teste")
    a.select_event(0)
    click(a, a.delete_btn, "<Enter>")
    assert a.delete_btn.find_all()
    click(a, a.delete_btn, "<Leave>")
    front, _label = a.macro_view_btns["front"]
    click(a, front, "<Enter>")
    click(a, front, "<Leave>")


def test_the_empty_name_field_shows_its_caret(tab, monkeypatch):
    """The placeholder hides Tk's caret: a blinking one over it says the field has the focus."""
    a = tab
    monkeypatch.setattr(a, "focus_get", lambda: a.macro_entry)
    a.macro_name_page("new")
    click(a, a.macro_entry, "<FocusIn>")
    assert a.macro_caret.winfo_manager() == "place" and a._caret_job
    a.blink_caret(False)                                     # the next blink: off
    assert not a.macro_caret.winfo_manager() and a._caret_job
    a.macro_name.set("ab")                                   # typing: the field's own caret
    assert not a.macro_caret.winfo_manager() and a._caret_job is None
    a.macro_name.set("")
    assert a.macro_caret.winfo_manager() == "place"
    click(a, a.macro_entry, "<FocusOut>")
    assert not a.macro_caret.winfo_manager() and a._caret_job is None
    a.blink_caret()
    a.show("macros")
    a.blink_caret()                                          # the page is gone: no caret
    assert not a.macro_caret.winfo_manager() and a._caret_job is None


def test_recording_adds_to_the_row_without_redrawing_it(tab):
    """Every press used to rebuild the whole row (it flickered): only the new items are drawn."""
    a = tab
    a.open_macro("teste")
    a.toggle_recording()
    kept = [str(w) for w in a.row.winfo_children()]             # teste's time fields (no uniform time)
    a.pad_down.add("X")
    sample(a)
    now = [str(w) for w in a.row.winfo_children()]
    assert kept and now[:len(kept)] == kept and len(now) == len(kept) + 1
    assert a.uniform_entry.cget("state") == "disabled" and a.uniform_entry.cget("disabledbackground") == theme.TILE
    a.stop_recording()
