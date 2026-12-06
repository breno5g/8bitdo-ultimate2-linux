"""The macros of the Macros tab, without Tk: a library of named macros kept on this computer (like the official app's
``Config/MacroData`` folder), the events its editor shows (press and release, with the time between them) converted to
and from the steps the controller plays, and which button of a profile plays which macro."""
import json
import os

from .. import macros

MAX_NAME = 16                       # the record holds 16 UTF-16 characters
NEUTRAL = (127, 127)
# stick position -> the direction the official editor names it by (its macro chips: lup, lupright, ...)
DIRECTIONS = {(127, 0): "Up", (255, 0): "UpRight", (255, 127): "Right", (255, 255): "RightDown",
              (127, 255): "Down", (0, 255): "DownLeft", (0, 127): "Left", (0, 0): "LeftUp"}
POSITIONS = {d: xy for xy, d in DIRECTIONS.items()}
BUTTON_ORDER = list(macros.BUTTONS.values())          # Start, L3, R3, Select, X, Y, Right, ... LT, RT


class LimitReached(Exception):
    """The profile has no free macro record left (four macros)."""


# ------------------------------------------------------------ library
def library_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "ultimate2", "macros")


def clean_name(text):
    """``text`` as the name field keeps it: letters, digits and Chinese characters only, at most 16 (the official
    field drops anything else silently)."""
    keep = [ch for ch in text if (ch.isascii() and ch.isalnum()) or "一" <= ch <= "鿿"]
    return "".join(keep)[:MAX_NAME]


def _path(name):
    return os.path.join(library_dir(), name + ".json")


def names():
    """The library's macros, sorted (case-insensitive, like the official list)."""
    try:
        files = os.listdir(library_dir())
    except OSError:
        return []
    return sorted((f[:-5] for f in files if f.endswith(".json") and load(f[:-5]) is not None), key=str.lower)


def load(name):
    """The macro ``name`` (``{"name", "cycles", "interval_ms", "uniform", "uniform_ms", "steps"}``), or ``None`` when
    it is missing or unreadable."""
    try:
        with open(_path(name)) as f:
            m = json.load(f)
        macros.encode_steps(m["steps"])
        return dict(m, name=name)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save(m):
    os.makedirs(library_dir(), exist_ok=True)
    tmp = _path(m["name"]) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _path(m["name"]))


def delete(name):
    try:
        os.remove(_path(name))
    except FileNotFoundError:
        pass


def rename(old, new):
    m = load(old)
    save(dict(m, name=new))
    delete(old)


def copy_name(name, taken):
    """The name the official Copy offers: ``name`` followed by the first number not taken (``teste`` -> ``teste1``)."""
    n = 1
    while True:
        candidate = name[:MAX_NAME - len(str(n))] + str(n)
        if candidate not in taken:
            return candidate
        n += 1


def blank(name):
    """A new macro: Single, no steps, uniform interval of 30 ms (what the official editor starts with)."""
    return {"name": name, "cycles": 1, "interval_ms": 0, "uniform": True, "uniform_ms": 30, "steps": []}


# ------------------------------------------------------------ events <-> steps
def _state(step):
    """``(buttons, left stick direction, right stick direction)`` of a step; a stick off the eight directions counts
    as the nearest one."""
    def direction(xy):
        x, y = (0 if v < 64 else 255 if v > 191 else 127 for v in xy)
        return DIRECTIONS.get((x, y))
    return frozenset(step.get("buttons", [])), direction(step.get("ls", NEUTRAL)), direction(step.get("rs", NEUTRAL))


def exact(steps):
    """Whether the editor shows ``steps`` as they are: sticks on the eight directions or centred, no raw trigger
    field (what another tool could have written)."""
    return all(tuple(s.get(k, NEUTRAL)) in DIRECTIONS or tuple(s.get(k, NEUTRAL)) == NEUTRAL
               for s in steps for k in ("ls", "rs")) and not any(s.get("trigger_value") for s in steps)


def _changes(old, new):
    """Events from state ``old`` to ``new``: releases first, then presses, in the order of the step's bits."""
    (ob, ol, orr), (nb, nl, nr) = old, new
    up = [(b, False) for b in BUTTON_ORDER if b in ob - nb]
    down = [(b, True) for b in BUTTON_ORDER if b in nb - ob]
    for side, o, n in (("LS", ol, nl), ("RS", orr, nr)):
        if o != n:
            if o:
                up.append((f"{side}_{o}", False))
            if n:
                down.append((f"{side}_{n}", True))
    return up + down


def to_items(steps):
    """The editor's row: ``("event", key, down)`` and ``("gap", ms)`` items. Steps that change nothing add to the gap
    before them; the last state's time is a last gap when it lasts (a macro the official app records ends at 0 ms,
    one read from the controller may not)."""
    groups, state = [], (frozenset(), None, None)
    for step in steps:
        new = _state(step)
        events = _changes(state, new)
        if events or not groups:
            groups.append([events, step["ms"]])
        else:
            groups[-1][1] += step["ms"]
        state = new
    items = []
    for i, (events, ms) in enumerate(groups):
        items += [("event", key, down) for key, down in events]
        if i < len(groups) - 1 or ms:
            items.append(("gap", ms))
    return items


def to_steps(items):
    """The steps ``items`` play (see :func:`to_items`): each gap closes a step; events after the last gap close a
    last step of 0 ms."""
    buttons, sticks, steps, pending = set(), {"LS": None, "RS": None}, [], False

    def close(ms):
        steps.append({"ms": ms, "buttons": [b for b in BUTTON_ORDER if b in buttons],
                      "ls": list(POSITIONS.get(sticks["LS"], NEUTRAL)), "rs": list(POSITIONS.get(sticks["RS"], NEUTRAL))})
    for item in items:
        if item[0] == "gap":
            close(item[1])
            pending = False
            continue
        _kind, key, down = item
        side, _, direction = key.partition("_")
        if direction:
            sticks[side] = direction if down else (None if sticks[side] == direction else sticks[side])
        elif down:
            buttons.add(key)
        else:
            buttons.discard(key)
        pending = True
    if pending:
        close(0)
    return steps


def mode(m):
    """``"single"``, ``"repeated"`` (loop) or ``"multiple"``, from a macro's cycles (the official dropdown)."""
    if m["cycles"] in ("loop", macros.LOOP):
        return "repeated"
    return "multiple" if m["cycles"] != 1 or m["interval_ms"] else "single"


# ------------------------------------------------------------ which button plays which macro
def assignments(doc, slot):
    """``{button: (record index, macro name)}`` of the macros profile ``slot`` holds."""
    return {macros.KEYCODES[int(r["key_map"], 16)]: (i, r["name"]) for s, i, r in macros.present(doc) if s == slot}


def numbers(doc, slot):
    """``{macro name: n}``: the M1, M2... the official labels show, one per different macro, in record order."""
    out = {}
    for _key, (_i, name) in sorted(assignments(doc, slot).items(), key=lambda kv: kv[1][0]):
        out.setdefault(name, len(out) + 1)
    return out


def activation(doc, slot, key, m):
    """The :func:`ultimate2.macros.plan` entry that makes ``key`` of profile ``slot`` play macro ``m``: the record
    the key already uses, else the first free one. Raises :class:`LimitReached` when the four are taken."""
    used = assignments(doc, slot)
    taken = {i for i, _n in used.values()}
    index = used[key][0] if key in used else next((i for i in range(4) if i not in taken), None)
    if index is None:
        raise LimitReached()
    return {"slot": slot, "macro": index, "name": m["name"], "trigger": key, "cycles": m["cycles"],
            "interval_ms": m["interval_ms"], "steps": m["steps"]}


def deactivation(doc, slot, key):
    """The entry that removes the macro of ``key`` (it must have one)."""
    return {"slot": slot, "macro": assignments(doc, slot)[key][0], "steps": []}


def imported(record, steps, taken):
    """A library macro made from a controller record that the library lacks (the official app imports them too)."""
    name = clean_name(record["name"]) or copy_name("Macro", taken)
    cycles = "loop" if record["cycles_num"] == macros.LOOP else max(1, record["cycles_num"])
    return {"name": name, "cycles": cycles, "interval_ms": record["interval_ms"], "uniform": False, "uniform_ms": 30,
            "steps": steps}
