"""Self-contained test for tools/update_mac_variant.py on a synthetic package and mac_build (temp folder only).

Usage: python -I tools/test_update_mac_variant.py
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
B, B_MAC = "StreamingAssets/AssetBundles/Windows/", "StreamingAssets/AssetBundles/OSX/"
MAC_PATCHES = ["resources.assets", "level0", "level2", "il2cpp_data/Metadata/global-metadata.dat", B_MAC + "collage/shared",
               "sharedassets0.assets"]
results = []


def check(name, cond):
    results.append(cond)
    print(("PASS " if cond else "FAIL ") + name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        pkg, mac = t / "out" / "package", t / "mac_build"
        win_files = []
        for b in ["lockits/german", "images/german", "fonts/english"]:
            data = os.urandom(300)
            p = pkg / "data" / (B + b)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            win_files.append({"path": B + b, "kind": "replace", "new": sha(data), "size": len(data), "data": "data/" + B + b})
            q = mac / "files" / (B_MAC + b)
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(data)
        report = {}
        for rel in MAC_PATCHES:
            old = os.urandom(500)
            new = old[:200] + "Українська".encode() + old[220:]
            for sub, b in (("originals", old), ("files", new)):
                p = mac / sub / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b)
            report[rel] = {"orig": sha(old), "new": sha(new), "size": len(new)}
        for b in ["lockits/german", "images/german", "fonts/english"]:
            d = (mac / "files" / (B_MAC + b)).read_bytes()
            report[B_MAC + b] = {"orig": "x", "new": sha(d), "size": len(d)}
        (mac / "report.json").write_text(json.dumps(report), encoding="utf-8")
        (pkg / "patches").mkdir(parents=True)
        (pkg / "patches" / "mac__stale.bsdiff").write_bytes(b"old")
        (pkg / "patches" / "keep.bsdiff").write_bytes(b"keep")
        manifest = {"mod_version": "1.3", "game": "Disco Elysium", "variants": [
            {"id": "windows-x", "data_dirs": ["disco_Data"], "files": win_files + [
                {"path": "level0", "kind": "patch", "new": "a", "size": 1, "orig": "b", "orig_size": 1, "patch": "patches/keep.bsdiff"}]},
            {"id": "macos-steam-final-cut", "data_dirs": ["disco.app/Contents/Resources/Data"], "files": [
                {"path": "level0", "kind": "patch", "new": "a", "size": 1, "orig": "b", "orig_size": 1, "patch": "patches/mac__stale.bsdiff"}]}]}
        (pkg / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "update_mac_variant.py"), str(pkg),
                            "--version", "1.3.1", "--mac-build", str(mac)], capture_output=True, text=True, encoding="utf-8")
        print(r.stdout, r.stderr)
        check("tool exits 0", r.returncode == 0)
        m = json.loads((pkg / "manifest.json").read_text(encoding="utf-8"))
        check("version bumped", m["mod_version"] == "1.3.1")
        macv = [v for v in m["variants"] if v["id"] == "macos-steam-final-cut"]
        check("one mac variant", len(macv) == 1)
        paths = {f["path"] for f in macv[0]["files"]}
        check("mac variant has sharedassets0.assets", "sharedassets0.assets" in paths)
        check("mac variant has 9 files", len(macv[0]["files"]) == 9)
        check("stale mac patch removed", not (pkg / "patches" / "mac__stale.bsdiff").exists())
        check("other patch kept", (pkg / "patches" / "keep.bsdiff").exists())
        check("windows variant unchanged", m["variants"][0] == manifest["variants"][0])
        check("new mac patches exist", all((pkg / f["patch"]).is_file() for f in macv[0]["files"] if f["kind"] == "patch"))
    print("ALL PASSED" if all(results) else "SOME FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
