# 1.3.1: назва мови «Українська» і літера Ї на macOS

Пакет 1.3.1 (текст v1.3 Мар'яна + наші правки) для Windows Steam (збірка 26155564) і Epic уже має правильну назву мови в меню: її дають патчі `resources.assets` і `sharedassets0.assets` цієї збірки.

Варіант для macOS у пакеті ще старий: його патчі зроблені до `tools/patch_language_name.py` і `tools/patch_settings_font.py`, тому в меню видно «Deutsch». Зробити нові патчі можна лише з оригінальних файлів гри на Mac.

## Що зробити на Mac
1. Закрийте гру. У Steam: Disco Elysium → Properties → Installed Files → *Verify integrity of game files* (щоб файли гри були чисті).
2. У клоні цього репо:
   ```
   git fetch && git checkout fix/macos-language-name
   python3 -m venv .venv && .venv/bin/pip install UnityPy bsdiff4 numpy
   ```
3. Збірка й встановлення (оригінали зберігаються в `work/mac_build/originals`, повернути: `--restore`):
   ```
   .venv/bin/python -I tools/build_mac_files.py --pkg <шлях>/package --install
   ```
   `<шлях>/package` — тека `package` з пакета 1.3.1.
4. Запустіть гру: у налаштуваннях має бути «Українська» з літерою Ї, текст українською.
5. Оновіть варіант macOS у пакеті:
   ```
   .venv/bin/python -I tools/update_mac_variant.py <шлях>/package --version 1.3.1
   ```
   Інструмент перезаписує лише варіант `macos-steam-final-cut` і видаляє непотрібні `mac__*.bsdiff`.

## Стара збірка Windows Steam (23980936)
Варіант `windows-steam-final-cut` для неї теж показує «Deutsch». Steam уже оновив цю збірку в усіх, хто не вимикав оновлення, тож простіше прибрати варіант із маніфесту, ніж перезбирати його з `work/backup_build23980936`.
