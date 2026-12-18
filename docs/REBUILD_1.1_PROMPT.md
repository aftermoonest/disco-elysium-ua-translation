# Prompt for a local Claude Code session: rebuild the translation for the new game build (v1.1)

Paste everything below the line into Claude Code, started in the root of this repository on the Windows PC
where Disco Elysium is installed. Read `CLAUDE.md`, `docs/findings.md` and `docs/installer-spec.md` first.

---

## Goal
Make installer **v1.1** of the Ukrainian translation of Disco Elysium — The Final Cut that works on the game
version Steam pushed on **2026-12-17** (Windows build **26155564**, depot 632471, no patch notes). The current
release **v1.0** (2026-10-15) was built against build **23980936** (2026-07-01) and no longer works: the update
re-downloaded the files the mod patches, and the v1.0 patches are keyed to the old files' SHA-256.
The installer itself was already fixed for this case (PR #1, merged): it now refuses to mix builds.

You are working for Oleksii. Talk to him in Ukrainian. Code, file names and comments in English.

## Where things are
- Repo: this folder (`aftermoonest/disco-elysium-ua-translation`, branch `master`). Run `git pull` first.
- Game: `D:\Games\SteamLibrary\steamapps\common\Disco Elysium\disco_Data` (Steam, Windows).
- Local-only (git-ignored) data you need, all in this repo folder:
  - `work/snapshot/2026-10-15/` — the v1.0 modded files + `manifest.json` (SHA-256). **Source of the 3 translation bundles.**
  - `work/backup/` — original files of the OLD build (layout: `resources.assets`, `level/level0`, `level2`,
    `metadata/global-metadata.dat`, `collage/shared`). `build_package.py` and `test_installer.py` read this path.
  - `work/collage_ua.json` — Collage-mode translations; `work/original/AssetBundles/...` — other-language bundles.
  - `Disco Elysium  Ukrainian translation/` (double space) — old release folder (bundles there are OUTDATED; read only).
- Tools: Python 3.12 + UnityPy 1.25.4 + bsdiff4 (+ PyInstaller for the exe). Check with
  `python -c "import UnityPy, bsdiff4; print(UnityPy.__version__)"`. If something is missing, ask Oleksii before installing.

## What the mod changes (8 files, relative to disco_Data)
| File | Kind | How it is made |
|---|---|---|
| `resources.assets` | patch | `tools/patch_skill_labels.py` (character-sheet skill names), then `tools/patch_language_name.py` (language menu shows "Українська" instead of "Deutsch") |
| `level0` | patch | `tools/patch_splash_fontsize.py ... 80` (startup "LOADING" size) |
| `level2` | patch | `tools/patch_int_label.py` (INT label font PPtr) |
| `il2cpp_data/Metadata/global-metadata.dat` | patch | `tools/patch_metadata_literal.py ... "WIRD GELADEN" "ЗАВАНТАЖЕННЯ"` |
| `StreamingAssets/AssetBundles/Windows/collage/shared` | patch | `tools/patch_collage_lockit.py` + `work/collage_ua.json` |
| `.../lockits/german` | replace | copied from snapshot (all the text) |
| `.../images/german` | replace | copied from snapshot |
| `.../fonts/english` | replace | copied from snapshot |

## Hard rules
- Never write to the game folder yourself. Steam "Verify integrity", deleting the game's `_ua_backup` folder and
  installing on the real game are Oleksii's steps (or yours only after his explicit yes in this session).
- Never delete or overwrite anything in `work/snapshot/2026-10-15/` or the old `work/backup/`: rename/copy, don't move.
- Do NOT publish: no GitHub Release, no Nexus upload, no reply to players, no push to `master`, no merge.
  Commit tool/doc changes on a branch and open a draft PR; the finished zips stay in `dist/` for Oleksii to test.
- Every patch tool asserts its offsets/path IDs. If one fails on the new build, stop, investigate (the object may have
  moved, see `docs/findings.md`), record what you find in `docs/findings.md`, and tell Oleksii before working around it.

## Steps
1. **Clean game.** Ask Oleksii to close the game, run Steam → Disco Elysium → Properties → Installed Files →
   *Verify integrity of game files*, and delete `<game>\_ua_backup` (it holds files of the OLD build).
   After that the game folder is the clean new build, including the ORIGINAL German `lockits/german`.
2. **Record what the update changed.** Compute SHA-256 of all 8 files above in the clean game and compare with
   `work/backup/*` (5 patch files) and with the old originals of the bundles if available (`work/original/AssetBundles/...`).
   Also note the game's Unity version (`globalgamemanagers` / Player.log). Write the result to `docs/findings.md`.
3. **New originals.** Copy `work/backup` → `work/backup_build23980936` (keep it). Then fill `work/backup/` with the 5
   files from the clean game in the same layout (`level0` goes to `work/backup/level/level0`,
   `global-metadata.dat` to `work/backup/metadata/`). Also copy the clean `lockits/german`, `images/german`,
   `fonts/english` to `work/original_build26155564/` for the checks below.
4. **Patched files** into `work/snapshot/2026-12-17/` (same relative paths as in the table):
   ```
   python -I tools/patch_skill_labels.py   work/backup/resources.assets            work/tmp/resources_skills.assets
   python -I tools/patch_language_name.py  work/tmp/resources_skills.assets        work/snapshot/2026-12-17/resources.assets
   python -I tools/patch_splash_fontsize.py work/backup/level/level0              work/snapshot/2026-12-17/level0 80
   python -I tools/patch_int_label.py      work/backup/level2                      work/snapshot/2026-12-17/level2
   python -I tools/patch_metadata_literal.py work/backup/metadata/global-metadata.dat work/snapshot/2026-12-17/il2cpp_data/Metadata/global-metadata.dat "WIRD GELADEN" "ЗАВАНТАЖЕННЯ"
   python -I tools/patch_collage_lockit.py work/backup/collage/shared work/collage_ua.json work/snapshot/2026-12-17/StreamingAssets/AssetBundles/Windows/collage/shared
   ```
   `patch_skill_labels.py` reads Ukrainian names from the old release folder's `lockits/german`; prefer the snapshot's
   `lockits/german` (it holds Oleksii's latest edits) — adjust the path in the tool if needed.
   Then copy the 3 replace bundles from `work/snapshot/2026-10-15/` and check them against its `manifest.json`.
5. **Compatibility checks (do not skip):**
   - Text keys: load `GeneralLockitGerman` and `DialoguesLockitGerman` from the clean new `lockits/german` and from the
     snapshot `lockits/german`; compare term sets. Terms that are new in the game = untranslated lines (the game may show
     blanks). Report counts and a sample to Oleksii; list them in a file in `work/` so they can be translated.
     Also check that no term changed its structure (e.g. number of languages per term).
   - Bundles: if the clean `images/german` or `fonts/english` differs from the old original, the update touched them:
     inspect what changed (asset names/path IDs, Unity version) and ask Oleksii before shipping the old modded bundle.
   - Collage: `python -I tools/verify_collage_patch.py <clean collage/shared> <patched collage/shared>`.
6. **Build.**
   ```
   pyinstaller --onefile --windowed --name DiscoElysium_UA_installer --distpath build/exe installer/installer.py
   python -I tools/build_package.py work/snapshot/2026-12-17 --version 1.1 --exe build/exe/DiscoElysium_UA_installer.exe
   ```
   Result: `dist/DiscoElysium_UA_installer_v1.1_windows.zip` and `..._python.zip`.
7. **Test on copies.**
   ```
   python -I tools/test_installer.py
   python -I tools/test_game_update.py
   python -I tools/test_language_name.py work/backup/resources.assets
   ```
   All must print ALL PASSED. `test_installer.py` builds a throw-away game in `work/testgame/` from `work/backup`
   + the old release bundles; if it fails only because of that release-folder assumption, fix the test, not the installer.
8. **Hand over.** Tell Oleksii (in Ukrainian, briefly): what the update changed, what you patched, any untranslated new
   lines, test results, and where the zips are. Real-game test is his: unzip the windows zip, run the exe, Install,
   choose "Українська" in the game's language menu (it is the German slot), check main menu, a dialogue, character sheet skill names, the ІНТЕЛЕКТ label, the
   startup loading text and Collage mode. Releasing v1.1 (GitHub Release + Nexus) only after he says so.
