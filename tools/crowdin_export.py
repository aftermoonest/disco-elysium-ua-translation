r"""Export the translation as CSV files for Crowdin (read-only on the game; writes crowdin/, kept out of git).

Source language = English (from the game), translation = current Ukrainian text (translation/*.tsv).
Every row: key, source (EN), translation (UK), context (speaker, conversation, previous line, ...).
  crowdin/en/...  source files       (translation column empty)  -> `crowdin upload sources`
  crowdin/uk/...  existing translation (same rows, UK filled)    -> `crowdin upload translations`
Dialogues are split per conversation group (title prefix before " / ", e.g. "WHIRLING F3"),
general text per category. Conversation titles/descriptions (internal, not shown to players) are skipped
unless --with-meta. Terms without an English source are skipped and listed in crowdin/skipped.tsv.

Usage: python -I tools/crowdin_export.py [--with-meta]
"""
import csv
import glob
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import UnityPy

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script dir
from tsvio import read_tsv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
GAME = Path(r"D:\Games\SteamLibrary\steamapps\common\Disco Elysium\disco_Data")
DLG_BUNDLE = GAME / "StreamingAssets/aa/StandaloneWindows64"
EN_GENERAL = ROOT / "work/glossary/en_GeneralLockit.json"  # tools/dump_english_lockits.py
OUT = ROOT / "crowdin"
TEXT_FIELDS = ["Dialogue Text"] + [f"Alternate{i}" for i in range(1, 5)] + [f"tooltip{i}" for i in range(1, 11)]
HEADER = ["key", "source", "translation", "context"]


def fields(obj):
    return {x["title"]: x["value"] for x in obj["fields"]}


def safe_name(s):
    s = re.sub(r"[^A-Za-z0-9 _.-]+", "_", s).strip(" ._")
    return s or "misc"


def clip(s, n=300):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + "…"


def load_dialogue_db():
    f = glob.glob(str(DLG_BUNDLE / "dialoguebundle*"))[0]
    o = [x for x in UnityPy.load(f).objects if x.type.name == "MonoBehaviour"][0]
    return o.read_typetree()


def dialogue_rows(db):
    """-> list of (group, key, en, context, conv_title) in conversation/graph order, plus conversation meta en."""
    actors = {a["id"]: fields(a).get("Name", "") for a in db["actors"]}
    rows, meta = [], {}
    for c in db["conversations"]:
        cf = fields(c)
        title, cid = cf.get("Title", ""), cf.get("Articy Id", "")
        for k in ("Title", "Description"):
            if cf.get(k):
                meta[f"{k}/{cid}"] = (cf[k], title)
        group = safe_name(title.split(" / ")[0])
        entries = {e["id"]: e for e in c["dialogueEntries"]}
        efl = {i: fields(e) for i, e in entries.items()}
        parents = defaultdict(list)
        for e in c["dialogueEntries"]:
            for l in e["outgoingLinks"]:
                if l["destinationConversationID"] == c["id"]:
                    parents[l["destinationDialogueID"]].append(e["id"])

        def prev_line(i, depth=0):
            for p in parents.get(i, []):
                t = efl[p].get("Dialogue Text", "")
                if t:
                    return f"{actors.get(int(efl[p].get('Actor', -1) or -1), '?')}: {t}"
                if depth < 5:
                    r = prev_line(p, depth + 1)
                    if r:
                        return r
            return ""

        desc = clip(cf.get("Description", ""), 400)
        for i, e in sorted(entries.items()):
            fl = efl[i]
            aid = fl.get("Articy Id")
            if not aid:
                continue
            speaker = actors.get(int(fl.get("Actor", -1) or -1), "")
            listener = actors.get(int(fl.get("Conversant", -1) or -1), "")
            prev = prev_line(i)
            for k in TEXT_FIELDS:
                if not fl.get(k):
                    continue
                ctx = [f"Розмова / Conversation: {title}"]
                if desc:
                    ctx.append(f"Опис розмови: {desc}")
                ctx.append(f"Говорить / Speaker: {speaker or '—'}" + (f" → {listener}" if listener else ""))
                if k.startswith("Alternate"):
                    ctx.append(f"Альтернативний варіант репліки ({k}), основний: {clip(fl.get('Dialogue Text', ''))}")
                elif k.startswith("tooltip"):
                    ctx.append(f"Підказка ({k}) до репліки: {clip(fl.get('Dialogue Text', ''))}")
                if prev:
                    ctx.append(f"Попередня репліка / Previous: {clip(prev)}")
                if fl.get("DifficultyPass") not in (None, "", "0"):
                    ctx.append(f"Перевірка навички, складність {fl['DifficultyPass']}")
                rows.append((group, f"{k}/{aid}", fl[k], "\n".join(ctx)))
    return rows, meta


def general_file(term):
    p = term.split("/")[0]
    if p == "Items":
        return "items"
    if p == "Actors":
        return "actors"
    if p == "Thoughts":
        return "thoughts"
    if p in ("Skills", "Abilities", "Archetypes", "Difficulties"):
        return "character"
    if p in ("Area Names", "Newspapers", "Tips"):
        return "world"
    if p in ("Conversation", "Conversations"):
        return "conversation_meta"
    return "ui"


def write_csv(path, rows, with_translation):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for key, en, ua, ctx in rows:
            w.writerow([key, en, ua if with_translation else "", ctx])


def words(s):
    return len(re.findall(r"\w+", s))


def main():
    with_meta = "--with-meta" in sys.argv
    ua_d = read_tsv(ROOT / "translation/dialogues.tsv")
    ua_g = read_tsv(ROOT / "translation/general.tsv")
    en_g = json.load(open(EN_GENERAL, encoding="utf-8"))
    db = load_dialogue_db()
    drows, meta = dialogue_rows(db)

    files = defaultdict(list)  # relative path -> [(key, en, ua, ctx)]
    skipped, seen = [], set()
    for group, key, en, ctx in drows:
        if key in ua_d and key not in seen:
            seen.add(key)
            files[f"dialogues/{group}.csv"].append((key, en, ua_d[key], ctx))
    skipped += [("dialogues", k, "no English source") for k in ua_d if k not in seen]

    for term, ua in ua_g.items():
        f = general_file(term)
        if f == "conversation_meta":
            if not with_meta:
                continue
            m = meta.get(term.split("/", 1)[1])
            en, ctx = (m[0], f"Службова назва/опис розмови (гравець зазвичай не бачить): {m[1]}") if m else ("", "")
        else:
            en, ctx = en_g.get(term, ""), ""
        if not en.strip():
            skipped.append(("general", term, "no English source"))
            continue
        files[f"general/{f}.csv"].append((term, en, ua, f"Ключ: {term}" + (f"\n{ctx}" if ctx else "")))

    if OUT.exists():
        shutil.rmtree(OUT / "en", ignore_errors=True)
        shutil.rmtree(OUT / "uk", ignore_errors=True)
    total_rows = total_words = 0
    for rel, rows in sorted(files.items()):
        write_csv(OUT / "en" / rel, rows, False)
        write_csv(OUT / "uk" / rel, rows, True)
        total_rows += len(rows)
        total_words += sum(words(r[1]) for r in rows)
    with open(OUT / "skipped.tsv", "w", encoding="utf-8", newline="\n") as f:
        for s in skipped:
            f.write("\t".join(s) + "\n")
    by_top = defaultdict(lambda: [0, 0])
    for rel, rows in files.items():
        by_top[rel.split("/")[0]][0] += len(rows)
        by_top[rel.split("/")[0]][1] += sum(words(r[1]) for r in rows)
    print(f"{len(files)} files, {total_rows:,} strings, ~{total_words:,} English words -> {OUT}")
    for k, (n, w) in sorted(by_top.items()):
        print(f"  {k}: {n:,} strings, ~{w:,} words")
    print(f"skipped (no EN source): {len(skipped)} -> crowdin/skipped.tsv")


if __name__ == "__main__":
    main()
