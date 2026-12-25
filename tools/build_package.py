r"""Build the installer package (patches + data files) from the snapshot of the modded game.

Usage: python -I tools/build_package.py [snapshot dir] [--version X.Y.Z] [--dist DIR] [--exe path\to\installer.exe]
                                       [--variant-id ID] [--carry OLD_PACKAGE_DIR]

--variant-id: id of the Windows variant built here (default windows-steam-final-cut). Give a new id when the game
  build changed, so the previous build can be carried along under its old id.
--carry: a previous release's package/ folder (with manifest.json). Its variants are kept as they are (patch files
  copied, shared data files re-checked by SHA-256), after the variant built here, so older game builds stay supported.
  The installer picks the first variant whose files match the game.

Output (git-ignored), DIR defaults to dist:
  DIR/DiscoElysium_UA_installer/installer.py, README.uk.md, README.en.md
  DIR/DiscoElysium_UA_installer/package/manifest.json
  DIR/DiscoElysium_UA_installer/package/patches/*.bsdiff   (game files: original -> modded)
  DIR/DiscoElysium_UA_installer/package/data/...           (our own bundles, copied as they are)
  DIR/DiscoElysium_UA_installer_v<version>_python.zip      (Mac / Linux / Steam Deck / any OS with Python 3)
  DIR/DiscoElysium_UA_installer_v<version>_windows.zip     (only with --exe: the .exe + package + READMEs)

"Original" versions of the patched game files come from work/backup/ (taken from an untouched game).
Every patch is re-applied here with the installer's own pure-Python bspatch and verified by SHA-256.
"""
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from pathlib import Path

import bsdiff4

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
BACKUP = ROOT / "work" / "backup"
B = "StreamingAssets/AssetBundles/Windows/"

# (path relative to disco_Data, kind, original source)
FILES = [
    ("resources.assets", "patch", BACKUP / "resources.assets"),
    ("level0", "patch", BACKUP / "level" / "level0"),
    ("level2", "patch", BACKUP / "level2"),
    ("il2cpp_data/Metadata/global-metadata.dat", "patch", BACKUP / "metadata" / "global-metadata.dat"),
    (B + "collage/shared", "patch", BACKUP / "collage" / "shared"),
    ("sharedassets0.assets", "patch", BACKUP / "sharedassets0.assets"),  # Ї in the language list (patch_settings_font.py)
    (B + "lockits/german", "replace", None),
    (B + "images/german", "replace", None),
    (B + "fonts/english", "replace", None),
]
OPTIONAL = {"sharedassets0.assets"}  # added later: older snapshots do not have it


B_MAC = "StreamingAssets/AssetBundles/OSX/"
MAC_DIR = ROOT / "work" / "mac_build"  # made on a Mac by tools/build_mac_files.py (+ --install, which keeps work/mac_build/originals)
MAC_PATCHES = ["resources.assets", "level0", "level2", "il2cpp_data/Metadata/global-metadata.dat", B_MAC + "collage/shared",
               "sharedassets0.assets"]  # sharedassets0: Ї in the language list (older mac builds may lack it)
MAC_BUNDLES = ["lockits/german", "images/german", "fonts/english"]  # byte-identical to the Windows bundles


def sha(b):
    return hashlib.sha256(b).hexdigest()


def mac_variant(out, win_files, inst):
    """Variant for the macOS Steam build: bsdiff patches from the Mac originals; the three bundles reuse the Windows data files."""
    report = json.loads((MAC_DIR / "report.json").read_text(encoding="utf-8"))
    by_path = {f["path"]: f for f in win_files}
    files = []
    for rel in MAC_PATCHES:
        if rel not in report:  # mac_build made before sharedassets0.assets was added
            print(f"  !! mac {rel}: not in report.json, skipped (re-run tools/build_mac_files.py on the Mac)")
            continue
        old, new = (MAC_DIR / "originals" / rel).read_bytes(), (MAC_DIR / "files" / rel).read_bytes()
        assert sha(old) == report[rel]["orig"] and sha(new) == report[rel]["new"], f"mac_build/{rel} does not match report.json"
        patch = bsdiff4.diff(old, new)
        pname = "patches/mac__" + rel.replace("/", "__") + ".bsdiff"
        (out / "package" / pname).write_bytes(patch)
        assert inst.bspatch(old, patch) == new, f"pure-Python bspatch mismatch for mac {rel}"
        files.append({"path": rel, "kind": "patch", "new": sha(new), "size": len(new), "orig": sha(old), "orig_size": len(old), "patch": pname})
        print(f"  mac patch {rel:56} {len(old):>11,} -> {len(new):>11,}  patch {len(patch):>8,} B  (verified)")
    for b in MAC_BUNDLES:
        w = by_path[B + b]
        assert sha((MAC_DIR / "files" / (B_MAC + b)).read_bytes()) == w["new"], f"mac bundle {b} differs from the Windows one"
        files.append({"path": B_MAC + b, "kind": "replace", "new": w["new"], "size": w["size"], "data": w["data"]})
        print(f"  mac replace {B_MAC + b:54} shares {w['data']}")
    return {"id": "macos-steam-final-cut", "data_dirs": ["disco.app/Contents/Resources/Data"], "files": files}


def carry_variants(old_pkg, out, taken):
    """Keep the variants of a previous package (other game builds / platforms) unchanged, with their patch files.
    Data files are shared with the new package when their bytes are the same, otherwise copied."""
    old = json.loads((old_pkg / "manifest.json").read_text(encoding="utf-8"))
    kept = []
    for v in old["variants"]:
        assert v["id"] not in taken, f"variant id {v['id']} is already used; build the new one with another --variant-id"
        taken.add(v["id"])
        for f in v["files"]:
            if f["kind"] == "patch":
                dst = out / "package" / f["patch"]
                assert not dst.exists(), f"patch file name clash: {f['patch']}"
                shutil.copy2(old_pkg / f["patch"], dst)
            else:
                src, dst = old_pkg / f["data"], out / "package" / f["data"]
                assert sha(src.read_bytes()) == f["new"], f"{src} does not match its manifest entry"
                if dst.exists():
                    assert sha(dst.read_bytes()) == f["new"], f"data file {f['data']} differs between the packages"
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
        print(f"  carried variant {v['id']} ({len(v['files'])} files) from {old_pkg}")
        kept.append(v)
    return kept


def load_installer():
    spec = importlib.util.spec_from_file_location("installer", ROOT / "installer" / "installer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def opt(name, default=None):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


def main():
    version = opt("--version", "1.0")
    dist = ROOT / opt("--dist", "dist")
    exe = opt("--exe")
    variant_id = opt("--variant-id", "windows-steam-final-cut")
    carry = opt("--carry")
    skip = {version, opt("--dist"), exe, variant_id, carry, "--version", "--dist", "--exe", "--variant-id", "--carry"}
    args = [a for a in sys.argv[1:] if a not in skip]
    snaps = sorted((ROOT / "work" / "snapshot").iterdir())
    snap = Path(args[0]) if args else snaps[-1]
    print("snapshot:", snap, "| version:", version)
    inst = load_installer()

    out = dist / "DiscoElysium_UA_installer"
    if out.exists():
        shutil.rmtree(out)
    (out / "package" / "patches").mkdir(parents=True)
    (out / "package" / "data").mkdir(parents=True)
    for name in ("installer.py", "README.uk.md", "README.en.md"):
        shutil.copy2(ROOT / "installer" / name, out / name)

    files = []
    for rel, kind, orig_path in FILES:
        if rel in OPTIONAL and not (snap / rel).exists():
            print(f"  skip    {rel:60} (not in this snapshot)")
            continue
        new = (snap / rel).read_bytes()
        entry = {"path": rel, "kind": kind, "new": sha(new), "size": len(new)}
        if kind == "patch":
            old = orig_path.read_bytes()
            patch = bsdiff4.diff(old, new)
            prefix = "" if variant_id == "windows-steam-final-cut" else variant_id + "__"
            pname = "patches/" + prefix + rel.replace("/", "__") + ".bsdiff"
            (out / "package" / pname).write_bytes(patch)
            assert inst.bspatch(old, patch) == new, f"pure-Python bspatch mismatch for {rel}"
            entry.update(orig=sha(old), orig_size=len(old), patch=pname)
            print(f"  patch   {rel:60} {len(old):>11,} -> {len(new):>11,}  patch {len(patch):>8,} B  (verified)")
        else:
            dname = "data/" + rel
            (out / "package" / dname).parent.mkdir(parents=True, exist_ok=True)
            (out / "package" / dname).write_bytes(new)
            entry["data"] = dname
            print(f"  replace {rel:60} {len(new):>11,} B")
        files.append(entry)

    variants = [{"id": variant_id, "data_dirs": ["disco_Data"], "files": files}]
    if carry:
        pass  # the macOS variant (and older Windows builds) come from the carried package
    elif (MAC_DIR / "report.json").exists():
        variants.append(mac_variant(out, files, inst))
    else:
        print("!! work/mac_build/report.json not found: building WITHOUT the macOS variant")
    if carry:
        variants += carry_variants(Path(carry), out, {v["id"] for v in variants})
    manifest = {"mod_version": version, "game": "Disco Elysium", "variants": variants}
    (out / "package" / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")

    def make_zip(path, extra, skip_names=()):
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(out.rglob("*")):
                if p.is_file() and p.name not in skip_names:
                    z.write(p, Path("DiscoElysium_UA_installer") / p.relative_to(out))
            for src, arc in extra:
                z.write(src, Path("DiscoElysium_UA_installer") / arc)
        print(f"{path.name}: {path.stat().st_size / 1e6:.1f} MB")

    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"package dir {total / 1e6:.1f} MB")
    make_zip(dist / f"DiscoElysium_UA_installer_v{version}_python.zip", [])
    if exe:
        make_zip(dist / f"DiscoElysium_UA_installer_v{version}_windows.zip", [(Path(exe), "DiscoElysium_UA_installer.exe")], skip_names=("installer.py",))


if __name__ == "__main__":
    main()
