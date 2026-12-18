r"""Merge translations downloaded from Crowdin (`crowdin download`, CSV files in crowdin/uk/) into translation/*.tsv.

Only non-empty translations that differ from the TSV are applied; untranslated rows keep the current text.
Unknown keys are reported and ignored. Every change is logged to work/crowdin_import/<date>.tsv (term, old, new).

Usage: python -I tools/crowdin_import.py [crowdin/uk] [--dry-run]
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
from tsvio import esc, read_tsv, write_tsv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else ROOT / "crowdin/uk"
    tsv = {"dialogues": ROOT / "translation/dialogues.tsv", "general": ROOT / "translation/general.tsv"}
    data = {k: read_tsv(p) for k, p in tsv.items()}
    changes, unknown, files = [], [], 0
    for path in sorted(src.rglob("*.csv")):
        files += 1
        part = path.relative_to(src).parts[0]
        terms = data.get(part)
        if terms is None:
            print("skip (unknown folder):", path)
            continue
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                key, new = row["key"], row["translation"]
                if not new.strip():
                    continue
                if key not in terms:
                    unknown.append((part, key))
                    continue
                new = new.replace("\r\n", "\n")
                if terms[key] != new:
                    changes.append((part, key, terms[key], new))
                    terms[key] = new
    print(f"{files} files read, {len(changes)} changed strings, {len(unknown)} unknown keys")
    for part, key, old, new in changes[:15]:
        print(f"  {key}\n    - {old[:120]}\n    + {new[:120]}")
    if unknown:
        print("unknown keys (ignored):", unknown[:10])
    if dry or not changes:
        print("dry run, nothing written" if dry else "nothing to write")
        return
    log = ROOT / "work/crowdin_import" / f"{datetime.now():%Y-%m-%d_%H%M%S}.tsv"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8", newline="\n") as f:
        for part, key, old, new in changes:
            f.write(f"{key}\t{esc(old)}\t{esc(new)}\n")
    for part in {c[0] for c in changes}:
        write_tsv(tsv[part], data[part])
        print("written", tsv[part])
    print("log ->", log)


if __name__ == "__main__":
    main()
