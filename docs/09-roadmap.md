# 09 – Roadmap

Order of priority: first what everything is judged by (look and usability), then the unique selling point (unbreakable), then assistant and Windows Apps.

Board view: [Glassfort Roadmap](https://github.com/orgs/glassfortos/projects/1) (GitHub Project). This file stays the source of truth; when a phase or deliverable changes here, update the board as well.

**v0.2 – Developer Preview (D-54), released 2026-12-09 ([release](https://github.com/glassfortos/GlassfortOS/releases/tag/v0.2), notes in [`releases/v0.2.md`](releases/v0.2.md)):** Phase 2 complete in VMs: update app, Secure Boot with own keys, TPM unlock, signed repository, themed boot menu, tested with `tests/vm/phase2 --tpm`. Still for developers and testers: real firmware untested, no hosted repository, no dual boot.

**v0.1 – Developer Preview (D-29), released 2026-12-01 ([release](https://github.com/glassfortos/GlassfortOS/releases/tag/v0.1), notes in [`releases/v0.1.md`](releases/v0.1.md)):** Phase 1 complete plus the Phase 2 ISO, installer and Restore Points, tested with `tests/vm/phase2`. For developers and testers only: no hosted repository or signing key yet, no update app interface, no Secure Boot.

## Phase 0 – Repository foundation

- Licences (`LICENSE`, `LICENSES/`), `TRADEMARKS.md`, `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`
- Repository layout from `01-architecture.md`, CI skeleton (lint + package build)
- **Done when:** CI builds an empty `glassfort-settings` package in a clean chroot.

## Phase 1 – Foundation on plain Arch

- `[glassfort]` repo + keyring
- `glassfort-settings`: Btrfs/snapper/snap-pac/limine-snapper-sync configuration, `linux-lts` fallback, firewalld, AppArmor, sysctl, zram, keyd (Copilot key)
- `glassfort-theme` + `glassfort-branding`: Global Theme, colours, Kvantum, GTK, kitty, fonts, wallpapers, Plymouth
- `glassfort-shell`: Start menu, taskbar/dock, control center
- Meta package `glassfort-desktop`
- **Done when:** on a fresh Arch install, `pacman -S glassfort-desktop` (after adding the repo) turns it into Glassfort, and a broken update can be rolled back from the boot menu.

## Phase 2 – Own ISO, Restore Points, update app

Status: ISO, installer and Restore Points done (v0.1); update app (checks, helper `SystemUpgrade`, Kirigami interface, known-good pin) done and VM-tested (2026-12-02); Secure Boot with Limine done and VM-tested with OVMF (2026-12-02, `tests/vm/phase2 --secure-boot`); TPM unlock (D-09) done and VM-tested with swtpm (2026-12-02, `--tpm`); packages and repository database signed in CI (D-26), Limine boot menu in the Glassfort look; `tests/vm/phase2 --tpm` on the signed ISO passed 67/67 (2026-12-09, including a real `SystemUpgrade` of a pending package); tests on real firmware vendors deferred by the maintainer (2026-12-02).


- archiso profile, ISO built in CI
- `glassfort-installer` (QML/Kirigami + archinstall), moved forward from Phase 4 (D-12: no interim Calamares)
- `glassfort-timemachine`, with a first `glassfort-helper` that only restores snapshots (D-44)
- `glassfort-update` (Python + Kirigami, D-50); the helper gains `SystemUpgrade` (D-49)
- Secure Boot with Limine validated on 3–4 firmware vendors
- **Done when:** a user can install from the ISO and recover from a broken update without a terminal.

## Phase 2.1 – Dual boot (D-52)

After the v0.2 release, before the assistant. Design in D-53.

Status (2026-12-09): installer backend and disk page done (detection, shrinking, partitions next to Windows, boot menu and firmware entries, local-time clock, guides and confirmations); dual-boot VM test open.

- Installer: "Install next to Windows" when a Windows Boot Manager is found; the installer shrinks the Windows partition itself (`ntfsresize`, slider for the split), or uses a second disk or free space; guide instead when Windows hibernates (Fast Startup) or uses BitLocker
- Own FAT boot partition for Limine and the (snapshot) kernels; Limine entry that starts Windows
- BitLocker detection and warning (recovery key needed once after Glassfort's Secure Boot keys are enrolled)
- Hardware clock in local time when Windows is present
- `tests/vm/phase2 --dual-boot`: QEMU VM with Windows 11 (evaluation ISO from Microsoft, never shipped), shrink its partition, install next to it, both systems boot (Windows also passes its own disk check), rollback still works
- **Done when:** a user installs Glassfort next to an existing Windows without a terminal, and both systems start from the boot menu, with and without Secure Boot.

## Phase 3 – Assistant (MVP)

- `glassfort-helper` (Rust) extended for the assistant: polkit actions + audit log for settings and packages
- MCP server
- `glassfort-assistant` service + chat Plasmoid
- Tools: search/install packages, system update with snapshot, 10 settings
- **Done when:** "Install Steam" works end-to-end with confirmation, snapshot and undo; prompt-injection suite passes.

## Phase 4 – First boot

- `glassfort-firstboot`
- Installer polish: more languages (dual boot moved to Phase 2.1, D-52)
- **Done when:** a new user is guided from the first login to a set-up system (look, assistant, app packs) without a terminal.

## Phase 5 – Windows Apps

- `glassfort-windows`: hardware check, setup, app integration, tray, auto-pause
- Licensing documentation
- **Done when:** a user installs Word from Windows and opens it from the Start menu.

## Later

- Snap layouts popup (Windows 11 style)
- Own icon set
- Delayed/tested update channel (if ever needed)
