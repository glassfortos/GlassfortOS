<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="components/glassfort-branding/glassfort-lockup-horizontal-dark.svg">
    <img src="components/glassfort-branding/glassfort-lockup-horizontal.svg" alt="Glassfort" width="360">
  </picture>
</p>

<p align="center"><em>Beautiful as glass. Strong as a fortress.</em></p>

<p align="center">
  <a href="https://github.com/glassfortos/GlassfortOS/releases/tag/v0.2"><img src="https://img.shields.io/badge/release-v0.2%20developer%20preview-3DD6C6" alt="Release: v0.2 developer preview"></a>
  <a href="https://github.com/glassfortos/GlassfortOS/actions/workflows/ci.yml"><img src="https://github.com/glassfortos/GlassfortOS/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://glassfortos.github.io/GlassfortOS/"><img src="https://img.shields.io/badge/website-glassfortos.github.io-3DD6C6" alt="Website"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-GPL--3.0--or--later-4C4FE0" alt="Licence: GPL-3.0-or-later"></a>
  <a href="https://github.com/glassfortos/GlassfortOS/discussions"><img src="https://img.shields.io/badge/discussions-ask%20%26%20share-8B93A7" alt="Discussions"></a>
</p>

Glassfort is an Arch-based Linux distribution with Windows-style usability, a
macOS-inspired glass design, security by default and bootable snapshots that
make it practically unbreakable. Windows apps can run seamlessly through an
optional VM.

![Glassfort desktop](docs/images/desktop.png)

<p align="center">
  <img src="docs/images/update-app.webp" alt="The Updates app" width="49%">
  <img src="docs/images/boot-menu.webp" alt="The Glassfort boot menu with snapshots" width="49%">
</p>

## Status

Phases 1 and 2 are complete in virtual machines ([roadmap](docs/09-roadmap.md)).
The second developer preview, **[v0.2](https://github.com/glassfortos/GlassfortOS/releases/tag/v0.2)**, is out: an
installable ISO for developers and testers ([what's new](docs/releases/v0.2.md)).
Glassfort is **not ready for daily use**.

What works today, tested end to end in a VM (`tests/vm/phase2 --tpm`): boot
the ISO into the Glassfort live desktop; install with Glassfort's own
installer (encrypted Btrfs, Limine, optionally Secure Boot with Glassfort's
own keys and TPM unlock) from a signed package repository; update the system
with the update app; break an update and roll back from the boot menu or
from Restore Points.

Not there yet: tests on real hardware (Secure Boot and TPM on real
firmware), a hosted package repository (installed systems keep the Glassfort
packages from the ISO; Arch updates work as usual), dual boot next to
Windows (Phase 2.1) and the assistant (Phase 3).

## Download

**[Glassfort v0.2 – Developer Preview](https://github.com/glassfortos/GlassfortOS/releases/tag/v0.2)** (9 December 2026), for
developers and testers: try it in a VM or on a spare PC, not on a computer
whose data you need. The ISO comes in two parts because of GitHub's 2 GiB
file limit; the [installation guide](https://github.com/glassfortos/GlassfortOS/wiki/Installing-Glassfort)
shows how to join and check them. What changed: [`CHANGELOG.md`](CHANGELOG.md).

## What is in it

| | |
|---|---|
| **Unbreakable** | Btrfs with snapper; every update takes a snapshot, and snapshots boot straight from the Limine menu (limine-snapper-sync). Restore puts the system back. |
| **Secure by default** | AppArmor, firewalld with a Glassfort zone, hardened sysctl defaults, zram. Secure Boot with Glassfort's own keys (Limine checks kernels by hash), optional TPM unlock of the encrypted disk, signed Glassfort packages. |
| **Update app** | Checks Arch news and free space, updates the whole system after one password prompt (no terminal), explains what changed and pins the working state as a known-good restore point. |
| **Glass design** | Own colour schemes, Kvantum and GTK themes generated from one palette, light/dark switching by time of day, Inter and JetBrains Mono, wallpaper, boot menu, boot splash, login and lock screen. |
| **Windows-style shell** | Own Plasma widgets: start menu (search, pinned apps, recent files), dock (pinned and running apps, live previews, jump lists), control center (Wi-Fi, Bluetooth, volume, brightness, night light, dark mode, Do Not Disturb, screen recording). |
| **Curated Plasma** | KDE Plasma 6 with a curated set of apps: Firefox, Thunderbird, LibreOffice, Dolphin, kitty and more. |
| **Restore Points** | A timeline of snapshots in System Settings; keep a state or go back to it, through a small privileged helper with a password prompt. |
| **Own installer** | Five screens (language, Wi-Fi, disk, user, look), encrypted by default, with a recovery key; English and German. |
| **Shortcut list** | `Super+K` shows the important shortcuts; `Ctrl+Shift+Esc` opens the system monitor. |

Planned: dual boot next to Windows (Phase 2.1), an AI assistant that can
only use typed, validated tools (Phase 3), first boot (Phase 4), Windows
apps in a VM (Phase 5).

## Repository

| Path | Content |
|---|---|
| [`components/`](components/) | One folder per package (PKGBUILD, sources, README) |
| [`docs/`](docs/) | Specification: [overview](docs/00-overview.md), [architecture](docs/01-architecture.md), [system](docs/02-system.md), [desktop & design](docs/03-desktop-design.md), [testing](docs/07-testing.md), [roadmap](docs/09-roadmap.md), [decisions](docs/DECISIONS.md) |
| [`repo/`](repo/) | Signing and publishing the `[glassfort]` package repository |
| [`scripts/`](scripts/) | CI and developer tools (headless screenshots of widgets and whole sessions, qmllint, link check) |
| [`iso/`](iso/) | archiso profile of the live ISO |
| [`tests/vm/`](tests/vm/) | Automated VM tests (QEMU/KVM, OVMF): plain Arch (Phase 1), install from the ISO and roll back (Phase 2), live ISO |

For contributors: [`CONTRIBUTING.md`](CONTRIBUTING.md),
[`SECURITY.md`](SECURITY.md), [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

Glassfort is based on Arch Linux but is not affiliated with or endorsed by the
Arch Linux project. Please do not ask for Glassfort support in Arch Linux
channels.

## Help and feedback

How to install and use Glassfort is explained in the
[user guide (wiki)](https://github.com/glassfortos/GlassfortOS/wiki).
Questions and ideas go to [Discussions](https://github.com/glassfortos/GlassfortOS/discussions),
bugs to [Issues](https://github.com/glassfortos/GlassfortOS/issues/new/choose),
security problems privately (see [`SECURITY.md`](SECURITY.md)). More in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence

Code: GPL-3.0-or-later ([`LICENSE`](LICENSE)). Documentation and artwork:
CC BY-SA 4.0 ([`LICENSES/CC-BY-SA-4.0.txt`](LICENSES/CC-BY-SA-4.0.txt)). The
Glassfort name and logo are not covered by these licences (see
[`TRADEMARKS.md`](TRADEMARKS.md)).
