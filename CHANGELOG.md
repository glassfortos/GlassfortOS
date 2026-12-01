# Changelog

Notable changes per release. Full release notes are in
[`docs/releases/`](docs/releases/); releases and ISOs are on
[GitHub Releases](https://github.com/glassfortos/GlassfortOS/releases).

## v0.1 – Developer Preview (2026-12-01)

First installable ISO (`glassfort-2026.12-x86_64.iso`), for developers and
testers. [Release](https://github.com/glassfortos/GlassfortOS/releases/tag/v0.1) · [notes](docs/releases/v0.1.md)

- Live ISO that boots into the Glassfort desktop; the installer opens by itself.
- Own installer (language, Wi-Fi, disk, user, look; English and German):
  encrypted Btrfs, Limine boot menu, recovery key.
- Snapshots before every update, bootable from the Limine menu; Restore Points
  in System Settings keeps or restores them through `glassfort-helper`.
- Glass design: colour schemes, Kvantum and GTK themes, automatic light/dark,
  wallpapers, boot splash, login and lock screen.
- Windows-style shell: start menu, dock, control center, shortcut list
  (`Super+K`), `Ctrl+Shift+Esc` for the system monitor.
- Secure defaults: AppArmor, firewalld, hardened sysctl, zram.

Known limitations: no hosted package repository or signing key yet, no update
app interface, no Secure Boot, no dual boot; tested in VMs only.
