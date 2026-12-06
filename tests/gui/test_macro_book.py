"""The Macros tab's model: library on disk, events <-> steps, which button plays which macro."""
import struct

import pytest

from ultimate2 import config, macros
from ultimate2.gui import macro_book as mb
from ultimate2.protocol import CFG_SIZE


def step(ms, buttons=(), ls=(127, 127), rs=(127, 127)):
    return {"ms": ms, "buttons": list(buttons), "ls": list(ls), "rs": list(rs)}


def test_clean_name_keeps_what_the_official_field_accepts():
    assert mb.clean_name("teste-1 ç.中文abcdefghijklmnop") == "teste1中文abcdefgh"
    assert len(mb.clean_name("x" * 30)) == mb.MAX_NAME


def test_library_round_trip(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert mb.names() == []                                   # no folder yet
    m = dict(mb.blank("beta"), steps=[step(100, ["B"]), step(0)])
    mb.save(m)
    mb.save(mb.blank("Alpha"))
    (tmp_path / "ultimate2" / "macros" / "broken.json").write_text("{not json")
    (tmp_path / "ultimate2" / "macros" / "notes.txt").write_text("x")
    assert mb.names() == ["Alpha", "beta"] and mb.load("beta") == m and mb.load("broken") is None
    mb.rename("beta", "gamma")
    assert mb.names() == ["Alpha", "gamma"] and mb.load("gamma")["steps"] == m["steps"]
    mb.delete("gamma")
    mb.delete("gamma")                                        # already gone: nothing to do
    assert mb.names() == ["Alpha"]
    assert mb.library_dir() == str(tmp_path / "ultimate2" / "macros")
    monkeypatch.delenv("XDG_DATA_HOME")
    assert mb.library_dir().endswith(".local/share/ultimate2/macros")


def test_copy_name_and_blank():
    assert mb.copy_name("teste", {"teste"}) == "teste1"
    assert mb.copy_name("teste", {"teste", "teste1", "teste2"}) == "teste3"
    assert mb.copy_name("x" * 16, set()) == "x" * 15 + "1"
    assert mb.blank("n") == {"name": "n", "cycles": 1, "interval_ms": 0, "uniform": True, "uniform_ms": 30, "steps": []}


# the macro recorded with the official app (A, B, A+B, RT, LS up; uniform 30 ms), as it sits in its library
RECORDED = [step(30, ["A"]), step(30), step(30, ["B"]), step(30), step(30, ["B"]), step(30, ["B", "A"]),
            step(30, ["B"]), step(30), step(30, ["RT"]), step(30), step(30, ls=(127, 0)), step(30)]


def test_to_items_matches_the_official_row():
    items = mb.to_items(RECORDED)
    shown = [f"{i[1]}{'v' if i[2] else '^'}" if i[0] == "event" else i[1] for i in items]
    assert shown == ["Av", 30, "A^", 30, "Bv", 30, "B^", 30, "Bv", 30, "Av", 30, "A^", 30, "B^", 30, "RTv", 30, "RT^",
                     30, "LS_Upv", 30, "LS_Up^", 30]             # the last state's 30 ms: a last time field
    assert mb.to_steps(items) == RECORDED


def test_events_details():
    assert mb.to_items([]) == [] and mb.to_steps([]) == []
    # a step that changes nothing adds its time to the gap; a stick turning fires a release and a press; a last step
    # of 0 ms (what the official app records) shows no last time
    items = mb.to_items([step(100, ["B"]), step(50, ["B"]), step(0, ls=(255, 127)), step(20, ls=(127, 0)), step(0)])
    assert items == [("event", "B", True), ("gap", 150), ("event", "B", False), ("event", "LS_Right", True), ("gap", 0),
                     ("event", "LS_Right", False), ("event", "LS_Up", True), ("gap", 20), ("event", "LS_Up", False)]
    # a gap first keeps the neutral state; a stick released in another direction stays where it is; events after
    # the last gap end with a step of 0 ms
    assert mb.to_steps([("gap", 40), ("event", "RS_Down", True), ("event", "RS_Up", False)]) == [
        step(40), step(0, rs=(127, 255))]
    assert mb.to_steps([("event", "A", True), ("gap", 10)]) == [step(10, ["A"])]   # nothing after the last gap


def test_exact():
    assert mb.exact(RECORDED) and mb.exact([step(1, ls=(0, 0))])
    assert not mb.exact([step(1, ls=(100, 127))])                       # between two directions
    assert not mb.exact([dict(step(1), trigger_value=255)])
    assert mb.to_items([step(0, ls=(100, 30))]) == [("event", "LS_Up", True)]     # read as the nearest one


def test_mode():
    assert [mb.mode(dict(mb.blank("m"), cycles=c, interval_ms=i)) for c, i in
            ((1, 0), ("loop", 200), (macros.LOOP, 0), (3, 30), (1, 30))] == ["single", "repeated", "repeated",
                                                                               "multiple", "multiple"]


@pytest.fixture
def doc():
    base = bytearray(b"\xff" * CFG_SIZE)
    struct.pack_into("<H", base, 16, 3)
    return config.default_slot(config.decode(bytes(base)), 0, "P1")


def put(doc, entries):
    return macros.plan(doc, entries)


def test_assignments_numbers_activation(doc):
    m = dict(mb.blank("teste"), cycles="loop", interval_ms=200, steps=[step(100, ["B"]), step(0)])
    other = dict(m, name="outra")
    assert mb.assignments(doc, 0) == {} and mb.numbers(doc, 0) == {}
    for key in ("Up", "A", "B"):
        put(doc, [mb.activation(doc, 0, key, m)])
    put(doc, [mb.activation(doc, 0, "X", other)])
    assert mb.assignments(doc, 0) == {"Up": (0, "teste"), "A": (1, "teste"), "B": (2, "teste"), "X": (3, "outra")}
    assert mb.numbers(doc, 0) == {"teste": 1, "outra": 2}
    with pytest.raises(mb.LimitReached):
        mb.activation(doc, 0, "Y", m)
    assert mb.activation(doc, 0, "X", m)["macro"] == 3              # a button keeps its record
    put(doc, [mb.deactivation(doc, 0, "A")])
    assert mb.activation(doc, 0, "Y", m)["macro"] == 1              # the first free record
    assert doc["slots"][0]["macros"]["total_cnt"] == 4


def test_imported():
    rec = {"name": "Ex-terna", "cycles_num": macros.LOOP, "interval_ms": 40}
    assert mb.imported(rec, [step(5)], set()) == {"name": "Externa", "cycles": "loop", "interval_ms": 40,
                                                  "uniform": False, "uniform_ms": 30, "steps": [step(5)]}
    assert mb.imported(dict(rec, name="", cycles_num=0), [], {"Macro1"})["name"] == "Macro2"
    assert mb.imported(dict(rec, cycles_num=0), [], set())["cycles"] == 1
