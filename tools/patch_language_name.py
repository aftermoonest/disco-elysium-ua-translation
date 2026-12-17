"""Build a patched COPY of resources.assets where the German entry of the in-game language menu reads "Українська".

Usage: python -I tools/patch_language_name.py <in resources.assets> <out resources.assets>

The menu takes its labels from the I2 Localization source "LanguagesNamesLockit" (a MonoBehaviour in
resources.assets): term LANGUAGE_NAME holds one display name per language, in the order of the source's
language list. We change only the string in the German ("de") slot. The language itself stays German
(code "de"), so the game still loads the German lockits/images, which the mod replaces with Ukrainian.

The new string is longer than "Deutsch", so the object grows; UnityPy rewrites the object table on save.
If the slot already reads "Українська", the copy is written unchanged. Never writes to the game folder.
"""
import struct
import sys
from pathlib import Path

OBJ_NAME = b"LanguagesNamesLockit"
TERM = "LANGUAGE_NAME"
CODE = "de"
OLD = "Deutsch"
NEW = "Українська"


class Reader:
    def __init__(self, raw, pos):
        self.raw, self.pos = raw, pos

    def i32(self):
        v = struct.unpack_from("<i", self.raw, self.pos)[0]
        self.pos += 4
        return v

    def string(self):
        """Unity aligned string: int32 byte length, UTF-8 bytes, zero padding to 4."""
        start = self.pos
        n = self.i32()
        if n < 0 or self.pos + n > len(self.raw):
            raise ValueError(f"bad string length {n} at {start}")
        s = self.raw[self.pos:self.pos + n].decode("utf-8")
        self.pos += n + (-n % 4)
        return start, self.pos, s


def pack_string(s):
    b = s.encode("utf-8")
    return struct.pack("<i", len(b)) + b + b"\x00" * (-len(b) % 4)


def language_codes(raw):
    """Codes of the source's language list (mLanguages: Name, Code, int Flags per entry)."""
    anchor = pack_string("English") + pack_string("en")
    i = raw.find(anchor)
    if i < 0 or raw.find(anchor, i + 1) >= 0:
        raise ValueError("language list not found exactly once")
    r = Reader(raw, i - 4)
    count = r.i32()
    if not 1 <= count <= 64:
        raise ValueError(f"implausible language count {count}")
    codes = []
    for _ in range(count):
        _, _, name = r.string()
        _, _, code = r.string()
        r.i32()  # flags
        codes.append(code)
    return codes


def term_names(raw):
    """Return (list of (start, end, text)) of LANGUAGE_NAME's Languages array."""
    key = pack_string(TERM)
    i = raw.find(key)
    if i < 0 or raw.find(key, i + 1) >= 0:
        raise ValueError(f"term {TERM} not found exactly once")
    r = Reader(raw, i + len(key))
    r.i32()       # TermType (this build serialises no Description field)
    count = r.i32()
    if not 1 <= count <= 64:
        raise ValueError(f"implausible translation count {count}")
    return [r.string() for _ in range(count)]


def relabel(raw, old=OLD, new=NEW):
    """Return raw with the German display name changed from old to new; raw unchanged if already new."""
    if OBJ_NAME not in raw[:64]:
        raise ValueError("not the LanguagesNamesLockit object")
    codes = language_codes(raw)
    names = term_names(raw)
    if len(codes) != len(names):
        raise ValueError(f"{len(codes)} languages but {len(names)} names")
    if codes.count(CODE) != 1:
        raise ValueError(f"language code {CODE!r} not found exactly once: {codes}")
    start, end, text = names[codes.index(CODE)]
    if text == new:
        return raw
    if text != old:
        raise ValueError(f"German slot reads {text!r}, expected {old!r}")
    return raw[:start] + pack_string(new) + raw[end:]


def main():
    import UnityPy

    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if src.resolve() == dst.resolve():
        sys.exit("refusing to overwrite the input; write to a copy")
    env = UnityPy.load(str(src))
    hits = [o for o in env.objects
            if o.type.name == "MonoBehaviour" and OBJ_NAME in o.get_raw_data()[:64]]
    if len(hits) != 1:
        sys.exit(f"expected one LanguagesNamesLockit object, found {len(hits)}")
    obj = hits[0]
    raw = obj.get_raw_data()
    new_raw = relabel(raw)
    if new_raw == raw:
        print("already relabelled, copying unchanged")
    else:
        obj.set_raw_data(new_raw)
        print(f"path_id {obj.path_id}: {OLD!r} -> {NEW!r} ({len(raw)} -> {len(new_raw)} bytes)")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(env.file.save())

    # Read back what we wrote.
    env2 = UnityPy.load(str(dst))
    back = [o for o in env2.objects if o.path_id == obj.path_id][0].get_raw_data()
    names = term_names(back)
    assert names[language_codes(back).index(CODE)][2] == NEW, "read-back failed"
    assert len(list(env2.objects)) == len(list(env.objects)), "object count changed"
    print("written", dst, dst.stat().st_size, "bytes (source", src.stat().st_size, ")")


if __name__ == "__main__":
    main()
