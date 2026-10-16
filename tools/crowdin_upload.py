r"""Upload a size-limited selection of crowdin/uk/*.csv to a Crowdin project through the REST API (no CLI/Java needed).

The free plan allows 5,000 source strings per account, so files are picked in priority order until the budget is full:
all of general/ first, then dialogue groups listed in PRIORITY, then any remaining ones that still fit.
Each uploaded file is the uk/ variant (EN source + existing UK translation): first created as a source file, then the
same CSV is imported as Ukrainian translations (approved). Files already in the project are skipped, so a re-run
never overwrites edits made by translators.

Credentials: env CROWDIN_PROJECT_ID, CROWDIN_PERSONAL_TOKEN (never printed).

Usage: python -I tools/crowdin_upload.py [--budget 4950] [--only <path-substring>] [--apply]
Without --apply it only prints the selection (no network calls).
"""
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "crowdin/uk"
API = "https://api.crowdin.com/api/v2"
LANG = "uk"
PRIORITY = ["THOUGHT", "PAWNSHOP", "LAIR", "MEASUREHEAD", "TRIBUNAL", "INITIATION", "LIFELINE", "EVRART", "DAYCHANGE"]


def count_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def select(budget):
    files = {p.relative_to(SRC).as_posix(): count_rows(p) for p in SRC.rglob("*.csv")}
    chosen, used = [], 0

    def take(rel):
        nonlocal used
        if rel in files and rel not in chosen and used + files[rel] <= budget:
            chosen.append(rel)
            used += files[rel]

    for rel in sorted(r for r in files if r.startswith("general/")):
        take(rel)
    for name in PRIORITY:
        take(f"dialogues/{name}.csv")
    for rel in sorted((r for r in files if r not in chosen), key=files.get, reverse=True):
        take(rel)
    return chosen, files, used


def call(method, path, token, body=None, raw=None, headers=None):
    h = {"Authorization": f"Bearer {token}"}
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(API + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} on {method} {path}: {e.read().decode(errors='replace')[:500]}")


def main():
    args = sys.argv[1:]
    budget = int(args[args.index("--budget") + 1]) if "--budget" in args else 4950
    only = args[args.index("--only") + 1] if "--only" in args else None
    chosen, files, used = select(budget)
    if only:
        chosen = [c for c in chosen if only in c]
    print(f"{len(chosen)} files, {sum(files[c] for c in chosen):,} strings (budget {budget:,})")
    for c in chosen:
        print(f"  {files[c]:>5}  {c}")
    if "--apply" not in args:
        print("dry run: nothing uploaded (add --apply)")
        return

    pid, token = os.environ.get("CROWDIN_PROJECT_ID"), os.environ.get("CROWDIN_PERSONAL_TOKEN")
    if not pid or not token:
        sys.exit("CROWDIN_PROJECT_ID / CROWDIN_PERSONAL_TOKEN are not set")
    dirs = {}
    for d in call("GET", f"/projects/{pid}/directories?limit=500", token)["data"]:
        dirs[d["data"]["name"]] = d["data"]["id"]
    for name in ("dialogues", "general"):
        if name not in dirs and any(c.startswith(name + "/") for c in chosen):
            dirs[name] = call("POST", f"/projects/{pid}/directories", token, {"name": name})["data"]["id"]
    existing = {}
    for f in call("GET", f"/projects/{pid}/files?limit=500", token)["data"]:
        existing[(f["data"]["directoryId"], f["data"]["name"])] = f["data"]["id"]
    scheme = {"identifier": 0, "sourcePhrase": 1, LANG: 2, "context": 3}
    for rel in chosen:
        folder, name = rel.split("/", 1)
        if (dirs[folder], name) in existing:
            print("exists, skipped:", rel)
            continue
        storage = call("POST", "/storages", token, raw=(SRC / rel).read_bytes(), headers={
            "Content-Type": "application/octet-stream",
            "Crowdin-API-FileName": urllib.parse.quote(name)})
        created = call("POST", f"/projects/{pid}/files", token, {
            "storageId": storage["data"]["id"], "name": name, "directoryId": dirs[folder], "type": "csv",
            "importOptions": {"firstLineContainsHeader": True, "scheme": scheme}})
        # the `uk` column is NOT imported on file creation: translations need their own upload
        storage = call("POST", "/storages", token, raw=(SRC / rel).read_bytes(), headers={
            "Content-Type": "application/octet-stream",
            "Crowdin-API-FileName": urllib.parse.quote(name)})
        info = call("POST", f"/projects/{pid}/translations/{LANG}", token, {
            "storageId": storage["data"]["id"], "fileId": created["data"]["id"],
            "importEqSuggestions": True, "autoApproveImported": True})["data"]["info"]
        print(f"uploaded: {rel} (translations imported {info['imported']['strings']}, approved {info['approved']['strings']})")


if __name__ == "__main__":
    main()
