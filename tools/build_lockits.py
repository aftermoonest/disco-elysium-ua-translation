r"""Write translation/*.tsv into a COPY of the lockits/german bundle (General + Dialogues lockits).

Every TSV term must already exist in the bundle (the game only reads known terms); missing ones abort.
Images/Fonts lockits and all other objects are left untouched.

Usage: python -I tools/build_lockits.py <source lockits/german> <out lockits/german>
  e.g. python -I tools/build_lockits.py "work/snapshot/2026-10-15/StreamingAssets/AssetBundles/Windows/lockits/german" work/patched/lockits/german
"""
import sys
from pathlib import Path

import UnityPy

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
from tsvio import read_tsv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
SOURCES = {"GeneralLockitGerman": "translation/general.tsv", "DialoguesLockitGerman": "translation/dialogues.tsv"}


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    assert src.resolve() != dst.resolve(), "refusing to overwrite the source bundle"
    env = UnityPy.load(str(src))
    done = set()
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        name = o.read().m_Name
        if name not in SOURCES:
            continue
        text = read_tsv(ROOT / SOURCES[name])
        tt = o.read_typetree()
        terms = tt["mSource"]["mTerms"]
        known = {t["Term"] for t in terms}
        missing = [k for k in text if k not in known]
        assert not missing, f"{name}: {len(missing)} TSV terms not in bundle, e.g. {missing[:5]}"
        changed = 0
        for t in terms:
            new = text.get(t["Term"])
            if new is None:
                continue
            if not t["Languages"]:
                t["Languages"] = [new]
                changed += 1
            elif t["Languages"][0] != new:
                t["Languages"][0] = new
                changed += 1
        o.save_typetree(tt)
        done.add(name)
        print(f"{name}: {changed} of {len(terms)} terms changed")
    assert done == set(SOURCES), f"lockits not found: {set(SOURCES) - done}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(env.file.save(packer="lz4"))
    print("written", dst, f"{dst.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
