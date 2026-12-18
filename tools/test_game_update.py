"""Self-contained test: what the installer does after a game update (no real game files needed).

Usage: python -I tools/test_game_update.py
Builds a fake package (one patch-kind file, one replace-kind bundle) and a fake game in a temp dir, installs, then
simulates a Steam update that replaces both files with a newer build, and checks that:
  - status/info report "game was updated" instead of offering to (re)install,
  - install refuses and changes nothing (it must never rebuild an OLD-build file from the backup over a newer one),
  - remove keeps the files the game updated and removes the backup,
  - with a package that has one variant per game build: each build gets its own variant, and installing over an
    old-build install after an update replaces the stale backups, so Remove never restores old-build files.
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

    # ---- a newer package with one variant per game build (new build first, old build carried along)
    mod_res2 = b"UKRAINIAN resources v2" * 50
    (pkg / "patches" / "b2__resources.assets.bsdiff").write_bytes(trivial_bsdiff(mod_res2))
    old_variant = manifest["variants"][0]
    new_variant = {"id": "test-b2", "data_dirs": ["disco_Data"], "files": [
        {"path": "resources.assets", "kind": "patch", "orig": sha(new_res), "new": sha(mod_res2), "patch": "patches/b2__resources.assets.bsdiff"},
        old_variant["files"][1]]}
    v1_manifest = json.dumps(manifest)
    two = json.dumps({"mod_version": "1.2", "variants": [new_variant, old_variant]})

    def use(m):
        (pkg / "manifest.json").write_text(m, encoding="utf-8")

    def set_game(res, lockit):
        shutil.rmtree(game_dir_backup, ignore_errors=True)
        (data / "resources.assets").write_bytes(res)
        (data / B / "lockits" / "german").write_bytes(lockit)

    game_dir_backup = game / "_ua_backup"
    use(two)
    set_game(orig_res, orig_lockit)
    rc, out = run("install", "-y")
    check("2 variants: old build still installs (old variant)", rc == 0 and files() == {"res": mod_res, "lockit": mod_lockit}, out)
    run("remove", "-y")
    set_game(new_res, orig_lockit)
    rc, out = run("info")
    check("2 variants: new build is not reported as 'updated'", "game was updated" not in out and "original" in out, out)
    rc, out = run("install", "-y")
    check("2 variants: new build installs (new variant)", rc == 0 and files() == {"res": mod_res2, "lockit": mod_lockit}, out)
    rc, out = run("remove", "-y")
    check("2 variants: remove restores the new build's originals", rc == 0 and files() == {"res": new_res, "lockit": orig_lockit}, out)

    # old package installed on the old build, then Steam updates resources.assets (bundle untouched), then the new package
    use(v1_manifest)
    set_game(orig_res, orig_lockit)
    run("install", "-y")
    (data / "resources.assets").write_bytes(new_res)
    use(two)
    rc, out = run("install", "-y")
    check("update over an old install: new variant installed", rc == 0 and files() == {"res": mod_res2, "lockit": mod_lockit}, out)
    check("stale old-build backup replaced by the new original",
          (game_dir_backup / "resources.assets").read_bytes() == new_res
          and (game_dir_backup / B / "lockits" / "german").read_bytes() == orig_lockit, out)
    rc, out = run("remove", "-y")
    check("remove after that restores NEW-build files, never old ones",
          rc == 0 and files() == {"res": new_res, "lockit": orig_lockit}, out)

    # same, but the update also replaced the bundle with the game's new original
    new_lockit = b"GERMAN lockit v2" * 50
    use(v1_manifest)
    set_game(orig_res, orig_lockit)
    run("install", "-y")
    (data / "resources.assets").write_bytes(new_res)
    (data / B / "lockits" / "german").write_bytes(new_lockit)
    use(two)
    rc, out = run("install", "-y")
    rc2, out2 = run("remove", "-y")
    check("updated bundle: backup refreshed, remove gives the new build back",
          rc == 0 and rc2 == 0 and files() == {"res": new_res, "lockit": new_lockit}, out + out2)

    # re-install of the same package keeps the original backups (no refresh from our own files)
    set_game(new_res, orig_lockit)
    run("install", "-y")
    rc, out = run("install", "-y")
    check("re-install keeps original backups",
          rc == 0 and (game_dir_backup / "resources.assets").read_bytes() == new_res
          and (game_dir_backup / B / "lockits" / "german").read_bytes() == orig_lockit, out)

    # a build no variant knows is still refused without touching anything
    run("remove", "-y")
    unknown = b"ORIGINAL resources v3" * 50
    set_game(unknown, orig_lockit)
    rc, out = run("install", "-y")
    check("unknown build refused with 2 variants", rc != 0 and "Unknown game version" in out
          and files() == {"res": unknown, "lockit": orig_lockit}, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nRESULT:", "ALL PASSED" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
