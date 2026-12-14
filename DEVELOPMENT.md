## Building
### Capture errors from Buildozer build log:
```bash
buildozer android debug 2>&1 | tee <build-log-filename>.txt
```
- The `2>&1 | tee build_output.txt` captures both stdout and stderr to `<build-log-filename>.txt` while still printing to the terminal. 

### Search captured build log for errors:
```bash
grep -n "ERROR\|Exception\|error:" <build-log-filename>.txt | tail -30
```
- `grep -n` prints matching lines with their line numbers. `tail -30` limits output to the last 30 matches, since build errors typically appear near the end of the log.

## Testing on the Android Emulator
### One-time setup (Pixel 9 emulator, no Android Studio needed):
```bash
scripts/emulator/setup_emulator.sh
scripts/emulator/install_desktop_launchers.sh
```
- Installs the emulator, adb and an Android 15 system image into `~/Android/Sdk` and creates a `Pixel_9` virtual device. Android Studio uses the same location, so it will see this device if installed later.
- Adds a **Budget App (Emulator)** icon to the desktop and app menu.

### Install and run the latest APK:
```bash
scripts/emulator/run_on_emulator.sh            # newest APK in bin/
scripts/emulator/run_on_emulator.sh --build    # rebuild with buildozer first
scripts/emulator/run_on_emulator.sh --fresh    # uninstall first (wipes saved data)
```
- Boots the emulator if needed, installs the APK, launches the app and streams the Python logs and tracebacks. Ctrl+C stops the logs; the emulator keeps running.

## Dummy Data for Testing
### Fill the app with dummy data:
```bash
kivyenv/bin/python scripts/dummy_data.py              # desktop app (~/.config/budget)
kivyenv/bin/python scripts/dummy_data.py --emulator   # debug APK on the running emulator
```
- Makes 18 months of transactions across six budgets: Everyday (monthly, weekly maxes that changed partway, a long week max), Weekend Trip (monthly with one monthly max, summer trips and over budget this month), Side Hustle (weekly, weeks starting Sunday), Gifts (no max, 4-week months starting Sunday, busier around the holidays), Pets (started this month) and Holiday Fund (a max but nothing spent).
- Everyday's spending is seasonal and has risen over the last few months, so Predicted Spending shows a trend; Pets is predicted from this month alone and Holiday Fund has nothing to predict from.
- Covers custom categories and colors, retailers/platforms, brands/creators and payment methods (with and without colors, some too long to fit), long notes, refunds, money coming in, transactions left out of the budget, answered carry-overs, and an unanswered one for last month so the carry-over question shows on opening.
- Includes Visa transactions imported from earlier statements (and `imports.json` remembering them), plus `dummy_statement.csv`, a new Visa statement to try Import CSV with. Its rows include ones already imported, one already added by hand, a card payment, a refund, a line that can't be read and new purchases. It's written into the data folder on desktop, and to Download on the emulator.
- The Settings screen's `settings.json` is left as it was.
- Whatever was there is backed up first, next to the data folder (`~/.config/budget-backup-<time>`) or, for the emulator, in `~/.config/budget-emulator-backups/`. To put the desktop data back, copy the backup's files over `~/.config/budget`.
- `--old-format` writes one budget the way the app saved it before multiple budgets, so the app asks for its name on opening. `--seed <number>` gives different (but repeatable) data. `--months <number>` changes how far back it goes. `--dir <folder>` writes somewhere else.
- `--emulator` needs a debug build installed (it uses `adb run-as`), and stops the app first.

## Creating a Release
### Upload new release to github
```bash
gh release create v<version-number> bin/<apk-filename>.apk \
--title "<title>" \
--notes "<notes>"
```

- Example:
```bash
gh release create v0.12 bin/budgetapp-0.12-arm64-v8a_armeabi-v7a-debug.apk \
--title "v0.12 - Custom Categories" \
--notes "Added the option to create custom categories. Refactored Entry Row layout for better maintainability."
```

### Upload new release with notes from a markdown file
```bash
gh release create v<version-number> bin/<apk-filename>.apk \
--title "<title>" \
--notes-file <notes-filename>.md
```
- `--notes-file` (or `-F`) uses the whole file as the release description, and GitHub renders its markdown (headings, bullet lists, bold text). The file doesn't need to be committed, so a gitignored file like `PATCH_NOTES.md` works.
- The file is published as-is, so first remove anything meant only for you, such as an "Unreleased" heading or notes about commits.
- Add `--draft` to save the release without publishing it. Check how it looks on the repo's Releases page, then click **Publish release** there (or run `gh release edit v<version-number> --draft=false`).

- Example:
```bash
gh release create v0.4 bin/budgetapp-0.4-arm64-v8a_armeabi-v7a-debug.apk \
--title "v0.4 - Weekly Budgeting" \
--notes-file PATCH_NOTES.md \
--draft
```