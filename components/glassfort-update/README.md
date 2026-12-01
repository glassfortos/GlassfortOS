# glassfort-update

Glassfort's update app, specified in
[`docs/02-system.md`](../../docs/02-system.md#update-flow-update-app)
(decisions D-49 and D-50 in [`docs/DECISIONS.md`](../../docs/DECISIONS.md)).

## Status

First part: the checks that run as the user, in `glassfort_update.py`.

| Step (docs/02) | Here |
|---|---|
| 1. Arch news needing manual intervention | `parse_news`, `news_needing_attention`: Arch's RSS feed over HTTPS; items whose title says "manual intervention", published after the last full upgrade in `pacman.log` |
| 2. Free space | `check_space`: at least 3 GiB on `/` and 300 MiB on the ESP (`/boot`) |
| 5. Plain-language summary | `changes_of_last_upgrade`, `summarize`: counts, notable packages (kernel, Plasma, graphics drivers, firmware, system core), whether a restart is recommended |

The helper's `SystemUpgrade` D-Bus method (D-49, step 4) exists in
`glassfort-helper` 0.2.0. Still to come: the Kirigami UI (D-50) with the
snapshot description (step 3), and pinning the post snapshot as "known
good" after the next successful boot (step 6). A preview of pending
updates before the upgrade needs a package list without `pacman -Sy`;
`checkupdates` (pacman-contrib) would be a new dependency, so that waits
for the helper.

## Command line

`glassfort-update-check before` prints the news that needs attention and
any free-space problems; `glassfort-update-check after` prints the summary
of the last upgrade. Both print JSON for the UI.

## Checks

```sh
ruff check . && ruff format --check .
pytest -q
```
