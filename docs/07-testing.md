# 07 – Testing

Test where distros typically break (NVIDIA, scaling, Secure Boot), automatically in VMs and manually on real hardware.

## Automated (CI)

| Level | What |
|---|---|
| Unit tests | Rust helper (`cargo test`), Python assistant (`pytest`), registry schema validation |
| Lint | shellcheck, namcap, PKGBUILD source checksums (`scripts/check-pkgsums`), clippy, ruff, qmllint (`scripts/check-qml` in an Arch container with the Plasma QML modules; known causes from Plasma types qmllint cannot know are allowlisted as patterns in `scripts/qmllint-allowed.txt`) |
| Package builds | Every changed package in a clean chroot |
| Install tests | ISO installed in QEMU/KVM with OVMF (UEFI): `tests/vm/phase2` (install from the ISO with the installer's plan, then the rollback test on the installed system) and `tests/vm/live-iso` (live session screenshots); later swtpm (TPM 2.0) and openQA. A release ISO must pass `tests/vm/phase2` first |
| Rollback tests | In a VM: break the system on purpose (e.g. remove a critical package), boot a snapshot, restore, verify. Phase 1 version: `tests/vm/phase1` (plain Arch → `pacman -S glassfort-desktop` → broken update → snapshot from the Limine menu → restore); Phase 2 version: `tests/vm/phase2` (install from the Glassfort ISO with an encrypted disk, then the same rollback test). Run locally for now |
| Dual-boot tests | `tests/vm/phase2 --dual-boot --windows-iso FILE` (with and without `--secure-boot`): Windows 11 from Microsoft's evaluation ISO installed unattended once and cached, Glassfort installed next to it with Windows shrunk, rollback test, then Windows started from the Limine menu and its own disk check (`tests/vm/README.md`). Not run yet |
| Secure Boot tests | `tests/vm/phase2 --secure-boot`: OVMF Secure Boot build in setup mode, the installer enrolls its own keys; install, update, broken update, snapshot boot and restore all with Secure Boot on; both Limine binaries enrolled and signed, kernels not signed. Green on 2026-12-02 (49 checks, ISO from CI run 46877546363); real firmware still open (see below). `--tpm` adds swtpm: TPM unlock from the installer, then every boot unlocked by the TPM; green on 2026-12-02 (63 checks, ISO from CI run 46893482452) |
| Assistant security | Prompt-injection test suite; fuzzing of the helper D-Bus interface |

## Local checks

| Check | How |
|---|---|
| Plasmoid screenshots | `scripts/plasmoid-screenshot OUT.png PLASMOID_DIR`: runs the widget in an invisible KWin (`kwin_wayland --virtual`) on a private D-Bus session with empty config and data dirs and takes a screenshot. Needs a Plasma host (kwin, plasma-sdk, spectacle). |
| Session screenshot | `scripts/session-screenshot OUT.png`: builds the desktop components with makepkg into a temporary root and screenshots a complete Plasma session (invisible KWin + plasmashell, empty config) that uses them. Shows global theme, panel layout and widgets as on a new user's first login. |

## Real hardware matrix

| Device | Tests |
|---|---|
| Laptop with Intel/AMD graphics, HiDPI 125–150 % | Default case, battery, suspend, fingerprint |
| Laptop with additional NVIDIA RTX | Hybrid graphics (PRIME offload), `nvidia-open` |
| Desktop with AMD graphics | Mesa reference, gaming |
| Desktop with NVIDIA RTX | NVIDIA on Wayland |
| Old NVIDIA GTX 10xx | Legacy driver path (`nvidia-580xx-dkms`), GPU detection |
| Two monitors: 4K at 150 % + 1080p at 100 %, different refresh rates | Fractional scaling, Windows Apps windows |
| 3–4 firmware vendors (Lenovo, Dell, Acer/Insyde, ASUS/MSI) | Secure Boot with Limine |
| Low-end PC: 8 GB RAM, 4 cores | Minimum requirements, Windows Apps check "possible" |

## Release checklist (per ISO)

- [ ] All CI checks green
- [ ] Install test (UEFI, Secure Boot on/off, TPM unlock on/off) – in QEMU green for all three (2026-12-02); real hardware open
- [ ] Rollback test from boot menu and Restore Points
- [ ] LTS fallback boots
- [ ] Thunderbird / Microsoft 365 status checked (see `03-desktop-design.md`)
- [ ] Checksums and signatures published
- [ ] Publishing a developer preview: push the tag at the tested CI run's commit (`git tag vX.Y <sha> && git push origin vX.Y`), then run the Release workflow with that run, the tag and the ISO name; it checks that the tag matches and attaches the split ISO to a draft pre-release

### Release record

| Release | ISO (CI run) | Checked | Not checked |
|---|---|---|---|
| v0.2 (2026-12-09) | `glassfort-2026.12.09-x86_64.iso` (48269268014) | CI green incl. repository signing; `tests/vm/phase2 --tpm` 67/67 (install from the signed repository with Secure Boot setup and TPM unlock, every later boot unlocked by the TPM, `SystemUpgrade` of a pending package, known-good pin, rollback from the boot menu and through `glassfort-helper`, themed Limine menu with Secure Boot on); release assets match the tested ISO | Real firmware (Secure Boot, TPM), LTS fallback boot, the update app's interface by hand, Thunderbird / Microsoft 365 |
| v0.1 (2026-12-01) | `glassfort-2026.12-x86_64.iso` (46685411543) | CI green; `tests/vm/phase2` 28/28 (UEFI install with encryption, rollback from the boot menu and through `glassfort-helper`); `Super+K` and `Ctrl+Shift+Esc` by hand on the installed disk; release assets match the tested ISO | Secure Boot (not supported yet), TPM unlock, LTS fallback boot, Thunderbird / Microsoft 365, signatures (no signing key yet, D-26); real hardware |
