"""Tests for tools/patch_language_name.py.

Usage:
  python -I tools/test_language_name.py                     # self-contained checks on a synthetic object
  python -I tools/test_language_name.py <resources.assets>  # plus a full run on a COPY of a real file

The real-file run writes only to a temp folder.
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import patch_language_name as p  # noqa: E402

LANGS = [("English", "en", "English"), ("Chinese", "zh", "简体中文"), ("Spanish", "es", "Español"),
         ("French", "fr", "Français"), ("German", "de", "Deutsch"), ("Russian", "ru", "Русский"),
         ("Arabic", "ar", "العربية")]
results = []


def check(name, cond):
    results.append(cond)
    print(("PASS " if cond else "FAIL ") + name)


def synthetic(names=None):
    names = names or [n for _, _, n in LANGS]
    head = b"\x00" * 28 + p.pack_string("LanguagesNamesLockit") + b"\x00" * 8 + struct.pack("<ii", 1, 2)
    term = p.pack_string("LANGUAGE_NAME") + struct.pack("<ii", 0, len(names)) + b"".join(map(p.pack_string, names))
    term += b"\x00" * 16
    other = p.pack_string("OTHER_TERM") + struct.pack("<ii", 0, 1) + p.pack_string("Deutsch") + b"\x00" * 16
    langs = struct.pack("<i", len(LANGS)) + b"".join(
        p.pack_string(n) + p.pack_string(c) + struct.pack("<i", 0) for n, c, _ in LANGS)
    return head + term + other + langs + b"\x00" * 12


def names_of(raw):
    return [t for _, _, t in p.term_names(raw)]


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


raw = synthetic()
out = p.relabel(raw)
exp = [n for _, _, n in LANGS]
exp[4] = "Українська"
check("German slot renamed", names_of(out) == exp)
check("other languages unchanged", [n for i, n in enumerate(names_of(out)) if i != 4] ==
      [n for i, n in enumerate(names_of(raw)) if i != 4])
check("object grows by the longer string", len(out) - len(raw) == len(p.pack_string("Українська")) - len(p.pack_string("Deutsch")))
check("language list intact", p.language_codes(out) == [c for _, c, _ in LANGS])
check("other term with 'Deutsch' untouched", out.count(p.pack_string("Deutsch")) == 1)
check("second run is a no-op", p.relabel(out) == out)
check("round trip back to Deutsch", p.relabel(out, old="Українська", new="Deutsch") == raw)
odd = list(exp)
odd[4] = "Something"
check("unexpected label refused", raises(lambda: p.relabel(synthetic(odd))))
check("name/language count mismatch refused", raises(lambda: p.relabel(synthetic(exp[:-1]))))
check("wrong object refused", raises(lambda: p.relabel(b"\x00" * 200)))

if len(sys.argv) > 1:
    import UnityPy

    src = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "resources.assets"
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "patch_language_name.py"), str(src), str(dst)],
                           capture_output=True, text=True)
        print(r.stdout.strip())
        check("tool runs on real file", r.returncode == 0)
        if r.returncode == 0:
            a = {o.path_id: o.get_raw_data() for o in UnityPy.load(str(src)).objects}
            b = {o.path_id: o.get_raw_data() for o in UnityPy.load(str(dst)).objects}
            changed = [k for k in a if a[k] != b.get(k)]
            check("same object set", set(a) == set(b))
            check("only the language-names object changed (or none if already done)", len(changed) <= 1)
            if changed:
                check("German slot reads Українська", "Українська" in names_of(b[changed[0]]))

print("ALL PASSED" if all(results) else f"{results.count(False)} FAILED")
sys.exit(0 if all(results) else 1)
