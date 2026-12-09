# glassfort-update

Glassfort's update app, specified in
[`docs/02-system.md`](../../docs/02-system.md#update-flow-update-app)
(decisions D-49 and D-50 in [`docs/DECISIONS.md`](../../docs/DECISIONS.md)).

## Status

| Step (docs/02) | Here |
|---|---|
| 1. Arch news needing manual intervention | `parse_news`, `news_needing_attention`: Arch's RSS feed over HTTPS; items whose title says "manual intervention", published after the last full upgrade in `pacman.log`. The app shows them and enables *Update now* only after the user confirms them |
| 2. Free space | `check_space`: at least 3 GiB on `/` and 300 MiB on the ESP (`/boot`); a problem blocks the update |
| 4. Upgrade | `glassfort-helper`'s `SystemUpgrade` (D-49): polkit asks for the password; pacman's output arrives as `UpgradeOutput` signals and is shown under *Details* |
| 5. Plain-language summary | `changes_of_last_upgrade`, `summarize`: counts, notable packages (kernel, Plasma, graphics drivers, firmware, system core), whether a restart is recommended (*Restart now*) |
| 6. Known good | `record` (the app, after a successful upgrade) remembers the upgrade's post snapshot and the boot; `confirm` (autostart at login, `org.glassfort.update-known-good.desktop`) pins it in snapper (`important=yes`, `glassfort=known-good`) once the computer has started normally, i.e. a new boot and not from a snapshot. Booting a snapshot drops the record. Only the newest 3 of these pins are kept; pins set in Restore Points are never touched |
| 7. Something went wrong | the error in plain language, *Open Restore Points* |

Still to come: a description for the pre snapshot (step 3; snap-pac names
it after the pacman command for now), a preview of pending updates
(needs a package list without `pacman -Sy`; `checkupdates` from
pacman-contrib would be a new dependency). `tests/vm/phase2` covers the
helper's `SystemUpgrade` with a real pending package and the known-good pin
(2026-12-09); the interface itself is checked by hand.

## The app

`glassfort-update` (`update_ui.py` + `Main.qml`, PySide6 + Kirigami, D-50)
runs as the user. States: *checking* → *ready* → *upgrading* → *done* or
*failed*. Strings are translatable (gettext domain `glassfort-update`, also
for QML's `qsTr`); `./update-po` refreshes `glassfort-update.pot` and the
`.po` files (CI runs `./update-po --check`).

For development, these variables point the app at uninstalled files:
`GLASSFORT_UPDATE_QML` (folder with `Main.qml`), `GLASSFORT_UPDATE_CHECK`
(the check command), `GLASSFORT_UPDATE_LOCALEDIR` (compiled catalogues).
`DBUS_SYSTEM_BUS_ADDRESS` can point it at a private bus with a mock helper.

## Command line

`glassfort-update-check before` prints the news that needs attention and
any free-space problems; `glassfort-update-check after` prints the summary
of the last upgrade; `record --since <ISO time>` and `confirm` handle the
known-good pin (step 6). All print JSON. Snapper calls run as the user
through snapperd (`ALLOW_GROUPS=wheel` in the root config).

## Checks

```sh
ruff check . && ruff format --check .
pytest -q
./update-po --check
```
