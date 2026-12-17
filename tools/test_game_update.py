"""Self-contained test: what the installer does after a game update (no real game files needed).

Usage: python -I tools/test_game_update.py
Builds a fake package (one patch-kind file, one replace-kind bundle) and a fake game in a temp dir, installs, then
simulates a Steam update that replaces both files with a newer build, and checks that:
  - status/info report "game was updated" instead of offering to (re)install,
  - install refuses and changes nothing (it must never rebuild an OLD-build file from the backup over a newer one),
  - remove keeps the files the game updated and removes the backup.
"""
import bz2
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "installer" / "installer.py"
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def offt(x):
    return (x if x >= 0 else (-x) | (1 << 63)).to_bytes(8, "little")


def trivial_bsdiff(new):
    """A valid BSDIFF40 patch that ignores the old file and writes `new` from the extra block."""
    ctrl = bz2.compress(offt(0) + offt(len(new)) + offt(0))
    diff = bz2.compress(b"")
    extra = bz2.compress(new)
    return b"BSDIFF40" + offt(len(ctrl)) + offt(len(diff)) + offt(len(new)) + ctrl + diff + extra


tmp = Path(tempfile.mkdtemp(prefix="ua_update_test_"))
try:
    pkg_root = tmp / "DiscoElysium_UA_installer"
    pkg = pkg_root / "package"
    (pkg / "patches").mkdir(parents=True)
    (pkg / "data").mkdir()
    shutil.copy2(INSTALLER, pkg_root / "installer.py")

    B = "StreamingAssets/AssetBundles/Windows/"
    orig_res, mod_res = b"ORIGINAL resources v1" * 50, b"UKRAINIAN resources v1" * 50
    mod_lockit = b"UKRAINIAN lockit" * 50
    (pkg / "patches" / "resources.assets.bsdiff").write_bytes(trivial_bsdiff(mod_res))
    (pkg / "data" / "german").write_bytes(mod_lockit)
    manifest = {"mod_version": "1.0", "variants": [{"id": "test", "data_dirs": ["disco_Data"], "files": [
        {"path": "resources.assets", "kind": "patch", "orig": sha(orig_res), "new": sha(mod_res), "patch": "patches/resources.assets.bsdiff"},
        {"path": B + "lockits/german", "kind": "replace", "new": sha(mod_lockit), "data": "data/german"}]}]}
    (pkg / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    game = tmp / "Disco Elysium"
    data = game / "disco_Data"
    (data / B / "lockits").mkdir(parents=True)
    (data / "resources.assets").write_bytes(orig_res)
    orig_lockit = b"GERMAN lockit v1" * 50
    (data / B / "lockits" / "german").write_bytes(orig_lockit)

    def run(*args):
        p = subprocess.run([sys.executable, "-I", str(pkg_root / "installer.py"), "--lang", "en", "--game", str(game),
                            "--skip-running-check", "--cli", *args], capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def files():
        return {"res": (data / "resources.assets").read_bytes(), "lockit": (data / B / "lockits" / "german").read_bytes()}

    rc, out = run("install", "-y")
    check("install on the known version works", rc == 0 and files() == {"res": mod_res, "lockit": mod_lockit}, out)
    st = json.loads((game / "_ua_backup" / "install.json").read_text(encoding="utf-8"))
    check("install.json remembers the installed hashes", all("new" in x for x in st["files"]), str(st))

    # Steam update: both files replaced by a newer game build
    new_res, new_lockit = b"ORIGINAL resources v2 (game update)" * 50, b"GERMAN lockit v2" * 50
    (data / "resources.assets").write_bytes(new_res)
    (data / B / "lockits" / "german").write_bytes(new_lockit)
    updated = files()

    rc, out = run("info")
    check("info says the game was updated", "game was updated" in out and "resources.assets" in out, out)
    check("info does not offer to fix it by installing", "Installing will fix that" not in out, out)

    rc, out = run("install", "-y")
    check("install after a game update is refused", rc != 0 and "game was updated" in out, out)
    check("refused install changed nothing", files() == updated, out)

    rc, out = run("remove", "-y")
    check("remove succeeds", rc == 0, out)
    check("remove keeps the files the game updated", files() == updated, out)
    check("remove deletes the backup", not (game / "_ua_backup").exists(), out)

    # normal remove still restores originals (no update happened)
    (data / "resources.assets").write_bytes(orig_res)
    (data / B / "lockits" / "german").write_bytes(orig_lockit)
    run("install", "-y")
    rc, out = run("remove", "-y")
    check("plain remove still restores originals", rc == 0 and files() == {"res": orig_res, "lockit": orig_lockit}, out)

    # old v1.0 install.json without hashes: remove falls back to the manifest hashes
    run("install", "-y")
    sf = game / "_ua_backup" / "install.json"
    st = json.loads(sf.read_text(encoding="utf-8"))
    for x in st["files"]:
        x.pop("new", None)
    sf.write_text(json.dumps(st), encoding="utf-8")
    (data / "resources.assets").write_bytes(new_res)
    rc, out = run("remove", "-y")
    check("v1.0 state: updated file kept, untouched bundle restored",
          rc == 0 and files() == {"res": new_res, "lockit": orig_lockit}, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nRESULT:", "ALL PASSED" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
