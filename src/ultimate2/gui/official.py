"""Pictures of the official 8BitDo Ultimate Software V2, read from the user's own installed copy at run time.

Nothing of the official app ships with this project: when its Windows executable is found in a Wine prefix (or at
``$U2_OFFICIAL_APP``), the few renders the interface shows are taken from it once and cached under
``$XDG_CACHE_HOME/ultimate2/official/``. Without it, :func:`pictures` returns ``{}`` and the interface keeps its own
vector drawing.

The executable is a .NET single-file bundle; the renders are WPF resources (a ``.resources`` blob) of its main
assembly. Only the formats needed to reach them are parsed here.
"""
import glob
import mmap
import os
import struct
import sys
import zlib

EXE = "8BitDo Ultimate Software V2.exe"
ASSEMBLY = "8BitDo Ultimate Software V2.dll"
# marker that follows the bundle header offset in a .NET apphost
BUNDLE_SIG = bytes.fromhex("8b1202b96a612038727b930214d7a03213f5b9e6efae3318ee3b2dce24b36aae")
RESOURCES_MAGIC = struct.pack("<I", 0xBEEFCACE)

# picture name -> resource name inside the assembly (lower case, as WPF stores it)
PICTURES = {
    "home": "resource/selectplatform/ultimate_2_4_2.png",
    "front": "resource/mapping/ultimate2_mapping.png",
    "sticks": "resource/sticks/ultimate2_sticks.png",
    "triggers": "resource/trigger/ultimate2_trigger.png",
    "rumble": "resource/vibration/ultimate2_vibration.png",
    "leds": "resource/led/ultimate2_led.png",
    "back": "resource/mapping/back_ultimate2.png",
}
# Wine prefixes searched under $HOME (glob patterns ending at the "Program Files" folders)
PREFIXES = (".wine*/drive_c/Program Files*", ".local/share/wineprefixes/*/drive_c/Program Files*",
            ".local/share/bottles/bottles/*/drive_c/Program Files*",
            ".var/app/com.usebottles.bottles/data/bottles/bottles/*/drive_c/Program Files*",
            "Games/*/drive_c/Program Files*", ".steam/steam/steamapps/compatdata/*/pfx/drive_c/Program Files*")


def find_app():
    """Path of the official app's executable, or None."""
    env = os.environ.get("U2_OFFICIAL_APP")
    if env:
        return env if os.path.isfile(env) else None
    home = os.path.expanduser("~")
    for pattern in PREFIXES:
        for path in sorted(glob.glob(os.path.join(home, pattern, "8BitDo Ultimate Software V2", EXE))):
            return path
    return None


def _str7(buf, p, encoding="utf-8"):
    """.NET length-prefixed string (7-bit encoded length); returns ``(text, next offset)``."""
    n = shift = 0
    while True:
        b = buf[p]
        p += 1
        n |= (b & 0x7F) << shift
        shift += 7
        if b < 0x80:
            return bytes(buf[p:p + n]).decode(encoding), p + n


def _int7(buf, p):
    n = shift = 0
    while True:
        b = buf[p]
        p += 1
        n |= (b & 0x7F) << shift
        shift += 7
        if b < 0x80:
            return n, p


def bundle_file(data, name):
    """Bytes of the file ``name`` inside a .NET single-file bundle (header versions 1, 2 and 6)."""
    sig = data.find(BUNDLE_SIG)
    if sig < 8:
        raise ValueError("not a .NET single-file bundle")
    (p,) = struct.unpack_from("<q", data, sig - 8)
    major, _minor, count = struct.unpack_from("<IIi", data, p)
    _bundle_id, p = _str7(data, p + 12)
    if major >= 2:
        p += 8 * 4 + 8                     # deps.json and runtimeconfig.json locations, flags
    for _ in range(count):
        offset, size = struct.unpack_from("<qq", data, p)
        p += 16
        compressed = 0
        if major >= 6:
            (compressed,) = struct.unpack_from("<q", data, p)
            p += 8
        path, p = _str7(data, p + 1)       # skip the file type byte
        if path == name:
            blob = bytes(data[offset:offset + (compressed or size)])
            return zlib.decompress(blob, -15) if compressed else blob
    raise ValueError(f"{name} not in the bundle")


def resources(blob):
    """``{name: bytes}`` of the stream/byte-array entries of a ``.resources`` blob (System.Resources format v2)."""
    p = 4
    _version, skip = struct.unpack_from("<ii", blob, p)
    p += 8 + skip
    _version, count, types = struct.unpack_from("<iii", blob, p)
    p += 12
    for _ in range(types):
        _name, p = _str7(blob, p)
    p += (-p) % 8 + 4 * count              # padding, then the name hashes
    positions = struct.unpack_from(f"<{count}i", blob, p)
    p += 4 * count
    (data_section,) = struct.unpack_from("<i", blob, p)
    names_start = p + 4
    out = {}
    for pos in positions:
        name, q = _str7(blob, names_start + pos, "utf-16-le")
        (offset,) = struct.unpack_from("<i", blob, q)
        code, d = _int7(blob, data_section + offset)
        if code in (0x20, 0x21):           # byte array / stream: int32 length, then the bytes
            (size,) = struct.unpack_from("<i", blob, d)
            out[name] = blob[d + 4:d + 4 + size]
    return out


def assembly_resources(assembly):
    """Every entry of every ``.resources`` blob embedded in a .NET assembly."""
    out, start = {}, 0
    while (i := assembly.find(RESOURCES_MAGIC, start)) >= 4:
        start = i + 4
        (size,) = struct.unpack_from("<I", assembly, i - 4)
        if 0 < size <= len(assembly) - i:
            try:
                out.update(resources(assembly[i:i + size]))
            except (struct.error, IndexError, UnicodeDecodeError):
                continue                   # the magic number also occurs by chance in code and data
    return out


def extract(exe, dest):
    """Write every picture of :data:`PICTURES` found in ``exe`` to ``dest/<picture>.png``."""
    with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        found = assembly_resources(bundle_file(data, ASSEMBLY))
    part = f"{dest}.{os.getpid()}.part"        # renamed when complete: an interrupted run is never reused
    os.makedirs(part, exist_ok=True)
    for key, name in PICTURES.items():
        if name in found:
            with open(os.path.join(part, f"{key}.png"), "wb") as out:
                out.write(found[name])
    os.replace(part, dest)


def cache_dir(exe):
    """Cache folder of one build of the official app (another install or update gets a new one)."""
    st = os.stat(exe)
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "ultimate2", "official", f"{st.st_size}-{int(st.st_mtime)}")


def pictures(exe=None):
    """``{picture: path}`` of the official renders available on this machine (``{}`` without the official app)."""
    exe = exe or find_app()
    if not exe:
        return {}
    try:
        dest = cache_dir(exe)
        if not os.path.isdir(dest):
            extract(exe, dest)
        return {key: os.path.join(dest, f"{key}.png") for key in PICTURES
                if os.path.isfile(os.path.join(dest, f"{key}.png"))}
    except (OSError, ValueError, struct.error, zlib.error) as e:
        print(f"u2gui: official app pictures unavailable ({exe}): {e}", file=sys.stderr)
        return {}
