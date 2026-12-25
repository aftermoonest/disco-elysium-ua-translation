r"""Replace the macOS variant of an existing installer package with one rebuilt from work/mac_build.

Usage: python -I tools/update_mac_variant.py <package dir> [--version X.Y.Z] [--mac-build DIR]

Why: the macOS variant is built on a Mac (tools/build_mac_files.py --install), while the package itself may come
from elsewhere (e.g. a contributor's v1.3 package). This swaps only the "macos-steam-final-cut" variant: new
bsdiff patches from <mac build>/originals -> <mac build>/files (verified with the installer's own bspatch), the
three translation bundles shared with the Windows variant's data files. Other variants stay as they are.
Old mac__*.bsdiff files that the manifest no longer uses are deleted. <package dir> must be a folder named
"package" (with manifest.json); nothing outside it is written.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
import build_package as bp  # noqa: E402

MAC_ID = "macos-steam-final-cut"


def main():
    pkg = Path(sys.argv[1]).resolve()
    if pkg.name != "package" or not (pkg / "manifest.json").is_file():
        sys.exit(f"{pkg}: expected a folder named 'package' with manifest.json")
    if "--mac-build" in sys.argv:
        bp.MAC_DIR = Path(sys.argv[sys.argv.index("--mac-build") + 1]).resolve()
    version = sys.argv[sys.argv.index("--version") + 1] if "--version" in sys.argv else None
    if not (bp.MAC_DIR / "report.json").is_file():
        sys.exit(f"{bp.MAC_DIR / 'report.json'} not found: run tools/build_mac_files.py --install on the Mac first")

    manifest = json.loads((pkg / "manifest.json").read_text(encoding="utf-8"))
    win = next((v for v in manifest["variants"] if any(f["path"] == bp.B + "lockits/german" for f in v["files"])), None)
    if win is None:
        sys.exit("no Windows variant with the translation bundles in the manifest")
    for b in bp.MAC_BUNDLES:
        f = next(f for f in win["files"] if f["path"] == bp.B + b)
        assert bp.sha((pkg / f["data"]).read_bytes()) == f["new"], f"{f['data']} does not match the manifest"

    old_mac = [v for v in manifest["variants"] if v["id"] == MAC_ID]
    new_mac = bp.mac_variant(pkg.parent, win["files"], bp.load_installer())
    variants = [new_mac if v["id"] == MAC_ID else v for v in manifest["variants"]]
    if not old_mac:
        variants.append(new_mac)
    manifest["variants"] = variants
    if version:
        manifest["mod_version"] = version

    used = {f["patch"] for v in variants for f in v["files"] if f["kind"] == "patch"}
    for p in sorted((pkg / "patches").glob("mac__*.bsdiff")):
        if f"patches/{p.name}" not in used:
            p.unlink()
            print("  removed unused", p.name)
    (pkg / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"macOS variant: {len(new_mac['files'])} files; manifest written (mod_version {manifest['mod_version']})")


if __name__ == "__main__":
    main()
