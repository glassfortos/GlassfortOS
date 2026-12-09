# Decisions

Status values:

- **Decided** – fixed; change only after asking the maintainer.
- **Proposed** – recommendation, not yet confirmed; ask before relying on it for something hard to undo.
- **Open** – still to be decided.

Claude Code adds new decisions as **Proposed**. Only the maintainer sets **Decided**.

| ID | Topic | Decision | Status | Date |
|---|---|---|---|---|
| D-01 | Base | Arch Linux, x86_64 | Decided | 2026-11-19 |
| D-02 | Desktop | KDE Plasma 6 (instead of Hyprland), heavily curated | Decided | 2026-11-19 |
| D-03 | Concept | Windows UX + macOS-inspired glass design | Decided | 2026-11-19 |
| D-04 | Terminal | kitty | Decided | 2026-11-19 |
| D-05 | Packages | pacman + Flatpak; AUR not enabled by default; AUR-only needs are packaged into `[glassfort]` | Decided | 2026-11-19 |
| D-06 | Snapshots | Btrfs + snapper + snap-pac + limine-snapper-sync | Decided | 2026-11-19 |
| D-07 | Bootloader | Limine; GRUB + grub-btrfs only as plan B | Decided | 2026-11-19 |
| D-08 | Secure Boot | sbctl + limine-enroll-config; hook always handles `limine_x64.efi` and `BOOTX64.EFI`; kernels not signed | Decided | 2026-11-19 |
| D-09 | Encryption | LUKS2 by default, optional TPM2 unlock | Decided | 2026-11-19 |
| D-10 | Firewall | firewalld with Windows-like network profiles | Decided | 2026-11-19 |
| D-11 | Default apps | Firefox, LibreOffice (Tabbed UI), Thunderbird | Decided | 2026-11-19 |
| D-12 | Installer | QML/Kirigami frontend + archinstall backend. No interim installer: Calamares is AUR-only, so the own installer moves forward into Phase 2 (maintainer, 2026-11-25) | Decided | 2026-11-25 |
| D-13 | Assistant | Chat operates the system via typed tools; "AI plans, system executes"; off by default | Decided | 2026-11-19 |
| D-14 | Assistant languages | Helper in Rust, assistant service in Python | Decided | 2026-11-19 |
| D-15 | Settings registry | TOML with schema in `/usr/share/glassfort/settings.d/`, package-owned only; backends kconfig/dbus/exec, never a shell | Decided | 2026-11-19 |
| D-16 | Windows Apps | Optional; Windows 11 Pro via dockur in Podman, FreeRDP RemoteApp; LTSC only with organisation licence; no ISO/keys shipped | Decided | 2026-11-19 |
| D-17 | Name | Glassfort – "Beautiful as glass. Strong as a fortress." | Decided | 2026-11-19 |
| D-18 | Product language | English (name, website, docs, UI, marketing) | Decided | 2026-11-19 |
| D-19 | Release model | Rolling directly on Arch repos; safety via snapshots, LTS fallback kernel, Arch news check; no held-back channel in v1 | Decided | 2026-11-22 |
| D-20 | Kernels | `linux` default + `linux-lts` fallback, both always installed with headers | Decided | 2026-11-22 |
| D-21 | Licences | Code GPL-3.0-or-later; docs/artwork CC BY-SA 4.0; name and logo excluded, governed by `TRADEMARKS.md` | Decided | 2026-11-22 |
| D-22 | Colour palette | Glacier Teal `#3DD6C6`, Fort Indigo `#4C4FE0`, Midnight `#0E1222`, Frost `#F5F7FA`, Steel `#8B93A7` | Decided | 2026-11-22 |
| D-23 | Fonts | Inter (UI, `inter-font`), JetBrains Mono (monospace, `ttf-jetbrains-mono`); both from the official Arch repositories | Decided | 2026-11-22 |
| D-24 | Logo | The maintainer's draft (glass fortress tower, three crenellations, teal → indigo) is the logo. It is redrawn as our own vector artwork and optimised for small sizes: fewer overlapping panes in the full-colour symbol, a flat variant for 16–32 px | Decided | 2026-11-24 |
| D-25 | Versioning | Dated ISO releases `YYYY.MM`; a second release in the same month carries the day, `YYYY.MM.DD` (v0.2: `glassfort-2026.12.09`, maintainer 2026-12-09) | Decided | 2026-12-09 |
| D-26 | Signing key | CI signs: the secret key lives only in the GitHub environment `signing` (secret `GLASSFORT_SIGNING_KEY`, deployment limited to `main`), so pushes to `main` produce signed packages and a signed repository database; pull requests never see it. The maintainer keeps an offline backup and a revocation certificate. Created once with `repo/create-signing-key`; the public key ships in `glassfort-keyring`. Accepted risk: whoever takes over the maintainer's GitHub account or the CI pipeline can sign packages, so the account needs 2FA and workflow changes need review. Was (2026-11-22): offline on a hardware token, maintainer signs; changed by the maintainer 2026-12-09 because the token workflow is too much manual work for a one-person project. VM tests keep a throwaway key inside the VM for the packages they build there | Decided | 2026-12-09 |
| D-27 | Telemetry | None: Glassfort sends no usage or hardware data. Bug reports only when the user files them | Decided | 2026-12-01 |
| D-28 | Community channel | Forum, Matrix or Discord | Open | – |
| D-29 | v0.1 scope | v0.1 is a **developer preview**: Phase 1 plus the Phase 2 ISO, installer and Restore Points, after `tests/vm/phase2` passes on the release ISO. Git tag `v0.1`, GitHub pre-release; the ISO keeps its dated name `glassfort-2026.12` (D-25) | Decided | 2026-12-01 |
| D-54 | v0.2 scope | v0.2 is the second **developer preview**: Phase 2 complete in virtual machines (update app, Secure Boot with own keys, TPM unlock, signed repository, themed boot menu), after `tests/vm/phase2 --tpm` passes on the release ISO. Tests on real firmware are not a condition (deferred by the maintainer); the release notes say so. Git tag `v0.2`, GitHub pre-release, ISO `glassfort-2026.12.09` (D-25) | Decided | 2026-12-09 |
| D-30 | Domains | `glassfort.org` primary, `glassfortos.com` redirect – not yet registered | Open | – |
| D-31 | Legal (Germany) | Impressum, privacy policy, side-activity check | Open | – |
| D-32 | `glassfort-settings` dependencies | Hard `depends` on everything its configuration needs: snapper, snap-pac, btrfs-progs, limine, limine-mkinitcpio-hook, limine-snapper-sync, linux-lts + headers, firewalld, apparmor, zram-generator, keyd; sbctl for Secure Boot (maintainer 2026-12-02) | Decided | 2026-11-22 |
| D-33 | `[glassfort]` hosting (Phase 1) | Local only: built and tested via `file://` in VMs; public server decided later (see D-30) | Decided | 2026-11-22 |
| D-34 | `glassfort-theme` dependencies | Hard `depends` on inter-font, ttf-jetbrains-mono, kvantum, adw-gtk-theme; Plasma itself comes from `glassfort-desktop` | Decided | 2026-11-23 |
| D-35 | Wallpapers (interim) | Own abstract SVG placeholders in the palette (light + dark, no logo) until the final artwork exists (D-24) | Decided | 2026-11-23 |
| D-36 | Shell widgets | Start menu, taskbar/dock and control center are our own QML plasmoids from the start (no interim layout from stock Plasma widgets). Data comes from Plasma's QML models (kicker, task manager, system tray backends) | Decided | 2026-11-24 |
| D-37 | Plasma in `glassfort-desktop` | Curated list of Plasma packages instead of `plasma-meta` | Decided | 2026-11-24 |
| D-38 | Login manager | SDDM (with `sddm-kcm`); Glassfort login theme follows with `glassfort-branding` | Decided | 2026-11-24 |
| D-39 | Default apps in `glassfort-desktop` | Hard dependencies (installed with the meta package), not optdepends | Decided | 2026-11-24 |
| D-40 | LibreOffice | `libreoffice-fresh` | Decided | 2026-11-24 |
| D-41 | Boot splash | Plymouth with a Glassfort theme; `glassfort-desktop` depends on plymouth, `glassfort-setup` adds the initramfs hook and `quiet splash` | Decided | 2026-11-25 |
| D-53 | Dual boot: MVP scope and design | **Windows only; the installer makes the space itself** (maintainer, 2026-12-02): it offers "Install next to Windows" when it finds a Windows Boot Manager, with a slider for how much space Windows keeps. It shrinks the Windows partition with `ntfsresize` (ntfsprogs on the ISO; first `ntfsresize --check` and `--info` for the smallest possible size, then the filesystem, then the partition), or uses a second disk or existing free space. It refuses to shrink, with a short guide, when Windows was not shut down completely (hibernation or Fast Startup: the NTFS volume is marked in use) or the partition is BitLocker-encrypted (Linux cannot resize it; Windows Disk Management can, so the guide points there). Before shrinking the installer asks the user to confirm that their files are backed up. **Boot:** a separate FAT boot partition of Glassfort's own for Limine, kernels and snapshot kernels (Windows' EFI partition is often 100 MB, too small); Limine gets a menu entry that chainloads the Windows Boot Manager. **Secure Boot:** Microsoft keys stay enrolled (D-08), so Windows keeps booting. **BitLocker:** enrolling Glassfort's keys changes PCR 7, so Windows asks for its BitLocker recovery key once; the installer detects BitLocker and only continues after the user confirms they have the recovery key (or suspended BitLocker). **Clock:** the hardware clock stays in local time when Windows is found. **Test:** a QEMU VM with Windows 11 from Microsoft's evaluation ISO, used only in the test (CLAUDE.md rule 9). Later, if needed: other systems than Windows | Decided | 2026-12-02 |
| D-52 | Dual boot timing | Dual boot alongside an existing system moves out of Phase 4 into its own **Phase 2.1**: after the v0.2 release, before Phase 3 (assistant). Users coming from Windows often switch only if Windows stays (maintainer, 2026-12-02) | Decided | 2026-12-02 |
| D-51 | Developer preview hosting | Developer previews attach the ISO to the GitHub release in two parts below the 2 GiB per-file limit, with `SHA256SUMS` and joining instructions; a workflow publishes the exact CI artifact that passed the VM tests. User releases still go to SourceForge and/or an own mirror | Decided | 2026-12-01 |
| D-50 | Update app stack | `glassfort-update` is a Kirigami app in Python + PySide6, like the installer (D-42); everything that needs root goes through `glassfort-helper` (D-49) | Decided | 2026-12-01 |
| D-49 | System upgrade privilege | `pacman -Syu` runs only through a typed `glassfort-helper` D-Bus method `SystemUpgrade` (no arguments, no package list from the caller; polkit `auth_admin_keep`; journal audit log). This extends D-44 in Phase 2; no pkexec wrapper | Decided | 2026-12-01 |
| D-48 | Shortcut overlay trigger | `Super+K` opens the shortcut list (plasmoid `org.glassfort.shortcuts`, keyboard icon in the top bar, global shortcut set by the default layout). A letter works on every keyboard layout; `Super+/` (first choice) did nothing on the German layout. "Hold `Super`" is a later goal: on Wayland only KWin sees a held modifier, so it needs a KWin plugin | Decided | 2026-12-01 |
| D-47 | User guide | The GitHub Wiki is the user guide: only what is built, tested and unlikely to change, written for users. `docs/` stays the specification. A change that alters what a wiki page says updates the page in the same piece of work | Decided | 2026-12-01 |
| D-46 | Support channel | GitHub Discussions (Q&A, Ideas, Announcements) plus issue forms (bug report, feature request; no blank issues) until the community needs more; chat (Matrix or Discord) decided later | Decided | 2026-12-01 |
| D-45 | Snapshot module name | Shown as **Restore Points** (German: "Wiederherstellungspunkte"); "Time Machine" is an Apple trademark and is not used in the UI, website or docs for users. The package stays `glassfort-timemachine` | Decided | 2026-11-26 |
| D-44 | Helper timing | A minimal `glassfort-helper` (Rust, D-Bus system service `org.glassfort.Helper1`, polkit) is built in Phase 2 for the Time Machine, with snapshot actions only (restore first). Phase 3 extends the same service for the assistant; no interim pkexec tool. Listing and pinning snapshots use snapper's D-Bus service directly (`ALLOW_GROUPS="wheel"` in the root config) | Decided | 2026-11-26 |
| D-43 | Website | One static page in `website/` (HTML/CSS/JS, no build step), published to GitHub Pages by a workflow; later served under `glassfort.org` (D-30). No trackers, cookies or third-party requests; fonts self-hosted (Inter, OFL). Download box driven by `website/release.json`. Not yet decided: imprint and privacy page (docs/08) | Proposed | 2026-11-26 |
| D-42 | Installer backend | `glassfort-install` (Python, root) drives archinstall through a generated configuration file instead of its Python API (the API changes between releases; the configuration format is its stable interface), then finishes the system itself (repository, Wi-Fi, look, recovery key). UI and backend talk JSON over stdin/stdout | Decided | 2026-12-01 |
