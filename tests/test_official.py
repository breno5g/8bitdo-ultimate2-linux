"""official: finding the official app, reading its .NET bundle and the WPF resources, the picture cache."""
import os
import struct
import zlib

import pytest

from ultimate2.gui import official


def int7(n):
    out = bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def str7(text, encoding="utf-8"):
    raw = text.encode(encoding)
    return int7(len(raw)) + raw


def resources_blob(entries):
    """A System.Resources v2 blob: ``entries`` maps names to bytes (stored as streams), str (stored as strings) or
    ``(type code, payload)``."""
    head = official.RESOURCES_MAGIC + struct.pack("<i", 1)
    readers = str7("System.Resources.ResourceReader") + str7("System.Resources.RuntimeResourceSet")
    head += struct.pack("<i", len(readers)) + readers
    body = struct.pack("<iii", 2, len(entries), 1) + str7("System.String")
    while (len(head) + len(body)) % 8:
        body += b"P"
    names, data, positions = b"", b"", []
    for name, value in entries.items():
        positions.append(len(names))
        names += str7(name, "utf-16-le") + struct.pack("<i", len(data))
        if isinstance(value, tuple):
            data += int7(value[0]) + value[1]
        else:
            data += bytes([1]) + str7(value) if isinstance(value, str) else bytes([0x21]) + struct.pack("<i", len(value)) + value
    body += b"\0" * 4 * len(entries) + struct.pack(f"<{len(entries)}i", *positions)
    start = len(head) + len(body) + 4
    return head + body + struct.pack("<i", start + len(names)) + names + data


def bundle(files, major=2, compress=False):
    """A .NET single-file bundle (apphost stub + files + manifest) holding ``files`` (name -> bytes)."""
    stub = b"MZ apphost " + b"\0" * 8 + official.BUNDLE_SIG + b" more host code "
    blobs, entries = b"", []
    for name, data in files.items():
        stored = zlib.compress(data)[2:-4] if compress else data       # raw deflate, like the bundler
        entries.append((len(stub) + len(blobs), len(data), len(stored) if compress else 0, name))
        blobs += stored
    header = struct.pack("<IIi", major, 0, len(files)) + str7("bundle-id")
    if major >= 2:
        header += b"\0" * (8 * 4 + 8)
    for offset, size, compressed, name in entries:
        header += struct.pack("<qq", offset, size)
        if major >= 6:
            header += struct.pack("<q", compressed)
        header += bytes([1]) + str7(name)
    data = bytearray(stub + blobs + header)
    data[stub.index(official.BUNDLE_SIG) - 8:stub.index(official.BUNDLE_SIG)] = struct.pack("<q", len(stub) + len(blobs))
    return bytes(data)


def assembly(entries):
    """An assembly with a false magic number before its real resources blob."""
    blob = resources_blob(entries)
    return b"code" + struct.pack("<I", 999) + official.RESOURCES_MAGIC + b"junk" + struct.pack("<I", len(blob)) + blob


PNG = b"\x89PNG fake picture"


@pytest.fixture
def exe(tmp_path):
    path = tmp_path / "prefix" / official.EXE
    path.parent.mkdir()
    path.write_bytes(bundle({"other.dll": b"x", official.ASSEMBLY: assembly(
        {official.PICTURES["home"]: PNG, official.PICTURES["front"]: PNG + b"2", "resource/text.txt": "a string"})}))
    return str(path)


def test_resources_reads_streams_and_skips_strings():
    long = "resource/" + "x" * 200 + ".png"                             # multi-byte length prefixes
    blob = resources_blob({"a.png": b"AAA", "b.txt": "text", "c.baml": b"", long: b"L", "user": (200, b"\0" * 8)})
    assert official.resources(blob) == {"a.png": b"AAA", "c.baml": b"", long: b"L"}


def test_assembly_resources_skips_false_magic_numbers():
    data = assembly({"x.png": b"X"}) + official.RESOURCES_MAGIC + struct.pack("<I", 10 ** 9)
    assert official.assembly_resources(data) == {"x.png": b"X"}
    assert official.assembly_resources(struct.pack("<I", 64) + official.RESOURCES_MAGIC + b"\xff" * 60) == {}


@pytest.mark.parametrize("major, compress", [(1, False), (2, False), (6, False), (6, True)])
def test_bundle_file_versions(major, compress):
    data = bundle({"a.dll": b"first", "b.dll": b"second " * 20}, major, compress)
    assert official.bundle_file(data, "b.dll") == b"second " * 20
    with pytest.raises(ValueError, match="not in the bundle"):
        official.bundle_file(data, "missing.dll")


def test_bundle_file_needs_a_bundle():
    with pytest.raises(ValueError, match="not a .NET"):
        official.bundle_file(b"plain windows program", "a.dll")


def test_find_app(monkeypatch, tmp_path, exe):
    monkeypatch.setenv("U2_OFFICIAL_APP", exe)
    assert official.find_app() == exe
    monkeypatch.setenv("U2_OFFICIAL_APP", str(tmp_path / "missing.exe"))
    assert official.find_app() is None
    monkeypatch.delenv("U2_OFFICIAL_APP")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert official.find_app() is None
    folder = tmp_path / ".wine-games" / "drive_c" / "Program Files (x86)" / "8BitDo Ultimate Software V2"
    folder.mkdir(parents=True)
    (folder / official.EXE).write_bytes(b"")
    assert official.find_app() == str(folder / official.EXE)


def test_pictures_extracts_once_into_the_cache(monkeypatch, tmp_path, exe):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    found = official.pictures(exe)
    assert set(found) == {"home", "front"} and open(found["front"], "rb").read() == PNG + b"2"
    assert found["home"].startswith(str(tmp_path / "cache" / "ultimate2" / "official"))
    calls = []
    monkeypatch.setattr(official, "extract", lambda *a: calls.append(a))
    assert official.pictures(exe) == found and not calls                 # cached: the bundle is not read again
    monkeypatch.setenv("U2_OFFICIAL_APP", exe)
    assert official.pictures() == found                                  # found on its own


def test_pictures_without_the_app_or_with_a_broken_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("U2_OFFICIAL_APP", str(tmp_path / "missing.exe"))
    assert official.pictures() == {}
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    broken = tmp_path / official.EXE
    broken.write_bytes(b"not a bundle at all")
    assert official.pictures(str(broken)) == {}
    assert "official app pictures unavailable" in capsys.readouterr().err
    assert not os.path.exists(official.cache_dir(str(broken)))           # nothing half-written is reused later
