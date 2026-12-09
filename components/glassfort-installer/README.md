# glassfort-installer

Installs Glassfort from the live medium. Specification:
[`docs/04-installer.md`](../../docs/04-installer.md); disk layout:
[`docs/02-system.md`](../../docs/02-system.md). Decision: D-12 in
[`docs/DECISIONS.md`](../../docs/DECISIONS.md) (own installer on top of
archinstall, no interim Calamares).

## Parts

| Part | File | Status |
|---|---|---|
| Backend (root) | `glassfort_install.py`, `/usr/bin/glassfort-install` | done |
| UI (PySide6 + Kirigami QML) | `installer_ui.py`, `installer_data.py`, `*.qml`, `/usr/bin/glassfort-installer` | done; tested in a VM with the ISO |

## UI

Five screens (docs/04), then progress and the end:

1. **Language and keyboard** (`LanguagePage.qml`): curated languages; the
   keyboard layout and time zone follow and can be changed. The chosen
   layout is used in the live session right away, so passwords are typed
   with the layout of the installed system.
2. **Wi-Fi** (`NetworkPage.qml`, NetworkManager via `nmcli`): skipped when
   the computer is wired and online. The installer needs the internet for
   Arch's base packages.
3. **Disk** (`DiskPage.qml`): whole disk, encrypted by default; continuing
   needs an explicit "erase everything" confirmation. When the disk has
   Windows (`windows` in `glassfort-install disks`): "Install next to
   Windows" (default) with a slider for the size Windows keeps
   (`windows_size` in the plan), a backup confirmation before shrinking,
   a BitLocker recovery-key confirmation, and a guide when Windows cannot
   make room (D-53, docs/02 "Next to Windows").
4. **Account** (`UserPage.qml`): name, suggested user name, password;
   "Use this password to unlock the disk" or a separate disk password.
5. **Look** (`LookPage.qml`): light, dark or automatic.

`ProgressPage.qml` shows the progress and the six promises;
`DonePage.qml` shows the recovery key once and restarts.

The UI runs as the live user and starts only the backend as root
(`sudo -n glassfort-install`, allowed without a password in the live
session). The plan goes to the backend on stdin. Strings are translatable
(gettext domain `glassfort-installer`; QML uses `qsTr()`, served from the
same gettext catalogue by a `QTranslator`, so choosing a language on the
first screen retranslates the running UI). Translations live in
`glassfort-installer-<lang>.po`; `./update-po` refreshes them from the
sources.

## Backend

`glassfort-install` never asks questions; the UI collects everything first.

| Command | What it does |
|---|---|
| `glassfort-install disks` | Target disks as JSON (whole, writable disks; the live medium is left out; `big_enough` = at least 40 GiB) |
| `glassfort-install install` | Installs from a *plan* (JSON on stdin), reports progress as JSON lines |
| `glassfort-install config --disk-size N` | Prints the archinstall configuration for a plan (for checks; changes nothing) |

A plan:

```json
{
  "locale": "de_DE", "keyboard": "de-latin1", "timezone": "Europe/Berlin",
  "disk": "/dev/nvme0n1", "username": "jan", "full_name": "Jan",
  "password": "…", "encrypt": true, "disk_passphrase": null,
  "hostname": "glassfort", "look": "auto"
}
```

`disk_passphrase: null` unlocks the disk with the user password (docs/04,
screen 4). Every field is validated (user name, host name, locale and
keyboard patterns, an existing time zone, a whole-disk path); unknown fields
are rejected.

What `install` does:

0. **Next to Windows** (plan with `windows_size`): detect Windows again,
   check the size against the allowed range, shrink the NTFS file system
   and its partition if needed (`ntfsresize`, `sfdisk -N`), and use the
   largest free region for the two new partitions (archinstall
   `manual_partitioning` without wiping). The new partitions are found
   by their start afterwards. After finishing: `/etc/adjtime` in local
   time, a "Windows" boot menu entry (`limine-entry-tool --add-efi`) and a
   firmware entry "Glassfort" first in the boot order (`efibootmgr`).

1. **archinstall** with a generated configuration (passwords only in a
   separate credentials file, mode 0600, deleted afterwards): GPT with a
   4 GiB FAT32 ESP at `/boot` and LUKS2 → Btrfs (`compress=zstd:1,noatime`)
   with the subvolumes `@`, `@home`, `@var_log`, `@var_cache_pacman_pkg`,
   `@snapshots`, `@vm`; Limine on the removable path; `linux` and
   `linux-lts` with headers; NetworkManager; PipeWire; `glassfort-desktop`
   from the `[glassfort]` repository on the medium
   (`/srv/glassfort/repo/x86_64`); when the medium's repository is signed
   (CI builds, D-26), pacman requires the repository key's signatures
   (`Required`, `TrustedOnly`), otherwise (local development ISO) it
   trusts the medium. No swap partition and no snapper setup here: zram, snapper and
   the Limine snapshot entries come from `glassfort-settings`
   (`glassfort-setup` runs when `glassfort-desktop` is installed).
2. **Finishing** (on the installed system, which archinstall leaves
   mounted; opened and mounted again if not): `limine.conf` moves from
   `EFI/BOOT/` to the root of the ESP (the layout tested with snapshot
   entries), `/.snapshots` gets its fstab entry, and `glassfort-setup`
   runs once more in the complete system (during pacstrap it runs before
   most packages and before fstab exists); then
   `[glassfort]` above `[core]` with `glassfort-mirrorlist`, a copy of the
   repository at the mirror list's path (until it is hosted, D-33), the
   Wi-Fi connections of the live session, `chattr +C` on the VM subvolume,
   and light or dark look if the user did not pick "automatic".
3. **Secure Boot**: if the firmware is in setup mode (EFI variable
   `SetupMode`), `glassfort-secureboot-enable` (glassfort-settings) runs in
   the new system: `sbctl create-keys`, `sbctl enroll-keys --microsoft`,
   `ENABLE_ENROLL_LIMINE_CONFIG=yes` in `/etc/default/limine`, then
   `glassfort-secureboot-sync` enrolls and signs `limine_x64.efi` and
   `BOOTX64.EFI`. The firmware turns Secure Boot on at the next start.
   Otherwise nothing changes. `done` reports `secure_boot` as `enrolled`,
   `setup-mode-off` or `no-uefi`; the last screen says that Secure Boot is
   set up, or (setup mode off) how to turn it on later with
   `sudo glassfort-secureboot-enable`.
4. **Recovery key**: `systemd-cryptenroll --recovery-key`; the UI shows it
   once (`{"event": "done", "recovery_key": …, "secure_boot": …}`).

Progress events: `{"event": "progress", "stage": …, "percent": …}`,
`{"event": "error", "reason": "plan"|"install", "message": …}`,
`{"event": "done", …}`. archinstall's output goes to
`/var/log/glassfort-install.log`.

## Checks

```sh
ruff check . && ruff format --check . && pytest
```

`qmllint` runs over the QML files with `scripts/check-qml`. The tests
cover plan validation, the disk list, the generated configuration, the
language/keyboard tables and the `nmcli` parsing; they run without root and touch no disks. The whole
installation is tested in a VM (`tests/vm/`).
