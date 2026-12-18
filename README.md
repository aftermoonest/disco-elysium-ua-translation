# Disco Elysium — Ukrainian translation (installer & tools)

Інструменти й інсталятор українського перекладу **Disco Elysium — The Final Cut**.
Tools and installer for the Ukrainian translation of **Disco Elysium — The Final Cut**.

Переклад підміняє німецьку мову гри (з версії 1.1 цей пункт у налаштуваннях гри називається **Українська**, у 1.0 — **Deutsch**).
The translation replaces the game's German language slot (from version 1.1 that entry is called **Українська** in the game settings; in 1.0 it is **Deutsch**).

## Для гравців / For players
Готові збірки інсталятора (Windows `.exe` і архів для Mac / Linux / Steam Deck) завантажуйте зі сторінки перекладу на Nexus Mods.
Download the ready-made installer builds (Windows `.exe`, and an archive for Mac / Linux / Steam Deck) from the translation's Nexus Mods page.

- [Інструкція українською](installer/README.uk.md)
- [Instructions in English](installer/README.en.md)

## Що в цьому репозиторії / What is in this repository
| Тека / Folder | Вміст / Contents |
|---|---|
| `installer/` | `installer.py` (вікно + текстовий режим, лише Python 3) та README / the installer (window + text mode, plain Python 3) and READMEs |
| `tools/` | Скрипти дослідження файлів гри, патчів, збірки пакета й тестів інсталятора / scripts for inspecting game files, patching, building the package and testing the installer |
| `docs/` | Нотатки: що де знайдено, рішення щодо інсталятора, глосарій / notes: findings, installer decisions, glossary |

**Файли гри й повний текст перекладу тут не публікуються.** Інсталятор розповсюджується разом з пакетом (`package/`): бінарні патчі (bsdiff)
до кількох файлів гри та файли самого перекладу; його збирає `tools/build_package.py` із локального знімка гри.
Game files and the full translated text are **not** published in this repository. The installer ships with a `package/` folder
(binary bsdiff patches for a few game files plus the translation bundles) built by `tools/build_package.py` from a local snapshot.

## Зміни від першого релізу / Changes since the very first release
**Виправлено / Fixed**
- Назви навичок на аркуші персонажа (раніше німецькі LOGIK, ENZYKLOPÄDIE…) тепер українські; підібрано розміри шрифтів.
- Заставка завантаження більше не показує «WIRD GELADEN» — тепер «ЗАВАНТАЖЕННЯ».
- Мітка «Інтелект» на аркуші персонажа більше не показує квадрати замість літер.
- Літера «І» у скороченні «ІНВ» (інвентар) у HUD відображається коректно.
- Режим Collage: переклад вікна/кнопок (231 рядок), раніше там лишалася німецька.

**Переклад / Translation**
- Уніфіковано термінологію: імена, назви місць, предметів і думок приведено до єдиного вигляду (Тітус Харді, Мартінез, лахмітті, антистрайкарі, Головомір, Вірраль, Гейдельстам, Мессьє тощо) — понад 700 рядків.
- Ручні правки тексту, внесені після першого релізу (~1 000 змінених і ~400 нових рядків).
- Вихідні тексти перекладу тепер зберігаються як TSV (`translation/`).

**Встановлення / Installation**
- Замість ручної заміни файлів — інсталятор (Windows `.exe`, Python-архів для Mac / Linux / Steam Deck): перевіряє версію гри, робить резервні копії в `_ua_backup`, оновлюється повторним запуском, повністю видаляє переклад.
- Підтримка **macOS (Steam)**: окремий варіант пакета; файли перевірено в грі на Apple Silicon (macOS 26). Якщо Tk-вікно недоступне — автоматичний текстовий режим.

---

**Fixed**
- Skill names on the character sheet (previously German LOGIK, ENZYKLOPÄDIE…) are now Ukrainian, with tuned font sizes.
- The loading splash no longer says "WIRD GELADEN" — it now reads "ЗАВАНТАЖЕННЯ".
- The "Інтелект" label on the character sheet no longer shows squares.
- "І" in the "ІНВ" (inventory) HUD abbreviation renders correctly.
- Collage mode: translated the German UI texts (231 terms).

**Translation**
- Unified terminology for names, places, items and thoughts (Тітус Харді, Мартінез, лахмітті, антистрайкарі, Головомір, Вірраль, Гейдельстам, Мессьє, etc.) — 700+ lines.
- Hand edits made after the first release (~1,000 changed and ~400 new lines).
- The translation source is now kept as TSV (`translation/`).

**Installation**
- Instead of copying files by hand there is an installer (Windows `.exe`, Python archive for Mac / Linux / Steam Deck): checks the game version, backs up to `_ua_backup`, updates by re-running, removes the translation completely.
- **macOS (Steam)** support: a separate package variant; files verified in game on Apple Silicon (macOS 26). Falls back to text mode when the Tk window is unavailable.

## Перевірено / Tested
Windows + Steam. macOS + Steam (Apple Silicon, macOS 26): перевірено / tested. Steam Deck / Linux (Proton), GOG, Xbox app, Intel Mac: не перевірено / not tested yet.

Не афілійовано з ZA/UM. Disco Elysium — торгова марка Zaum Studio OU.
Not affiliated with ZA/UM. Disco Elysium is a trademark of Zaum Studio OU.
