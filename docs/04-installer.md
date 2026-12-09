# 04 – Installer and first boot

## Live ISO

- Boots straight into the Glassfort desktop (Wayland), installer opens automatically – similar to the macOS setup assistant. Built in CI from `iso/`.
- First published as the v0.1 developer preview (D-29, D-51): the CI ISO that passed `tests/vm/phase2`, released as `glassfort-2026.12-x86_64.iso` in two parts on GitHub Releases. v0.2 (D-54, `glassfort-2026.12.09-x86_64.iso`) adds Secure Boot setup, the TPM unlock option and signature checks for the `[glassfort]` packages.
- Orca screen reader available from the first screen (`Super+Alt+S`); keyboard navigation everywhere.

## Installer (`glassfort-installer`)

- **Frontend:** own QML/Kirigami UI in Glassfort's look.
- **Backend:** `glassfort-install` drives archinstall with a generated configuration (D-42). We do not write our own partitioning logic.
- **No interim installer** (D-12): Calamares is only in the AUR; the own installer is built in Phase 2 together with the ISO.

### Screens (at most 5)

1. **Language and keyboard**
2. **Wi-Fi** (skipped when wired)
3. **Disk:** default *"Erase disk, encrypted"* in one click → layout from `02-system.md`. Advanced: choose disk. When the disk has Windows, *"Install next to Windows"* is the default, with a slider for how much space Windows keeps, a confirmation that files are backed up before shrinking, and with BitLocker a confirmation that the recovery key is at hand; when Windows cannot make room (Fast Startup, pending disk check, BitLocker, too full) a short guide says what to do in Windows (D-53, `02-system.md` "Next to Windows"). With a TPM 2.0 and firmware in setup mode: checkbox *"Unlock automatically with the computer's security chip (TPM)"*, off by default (D-09, `02-system.md` "Encryption").
4. **User:** name, password; option *"Use this password to unlock the disk"* vs separate disk passphrase. Show the recovery key once.
5. **Look:** light/dark/automatic, accent preview

Then: progress screen with short slides about the six promises; restart.

### What the installer always sets up

- Btrfs subvolumes, snapper, snap-pac, limine-snapper-sync
- `linux` + `linux-lts` (+ headers), Limine entries for both
- Correct GPU driver (see `02-system.md`)
- `[glassfort]` repository and keyring
- firewalld, AppArmor, zram, hardened sysctl
- Secure Boot enrollment if the firmware is in setup mode: own keys with sbctl (Microsoft keys kept), config checksum enrolled, both Limine binaries signed (`02-system.md`, "Secure Boot with Limine")
- systemd in the initramfs (`sd-encrypt`, `rd.luks.name=`), converted from archinstall's busybox hooks
- TPM unlock if chosen and Secure Boot was set up: a one-time key file in the encrypted system; `glassfort-tpm-firstboot.service` enrolls the TPM at the first start and removes it. The last screen says so (or that TPM unlock needs Secure Boot)

## First boot (`glassfort-firstboot`, extends Plasma Setup)

1. Account (if not created in the installer)
2. Look (light/dark/automatic)
3. **Assistant:** Off (default) / Local model / Own provider – with one sentence on privacy
4. **Snapshots** explained in one sentence: *"Every change can be undone – even if your system won't start."*
5. **App packs:** Browser choice, Office, Gaming
6. **Windows Apps** (only offered if the hardware check is green or yellow, see `06-windows-apps.md`)

Login screen (SDDM, D-38), lock screen and Plymouth use the Glassfort design.
