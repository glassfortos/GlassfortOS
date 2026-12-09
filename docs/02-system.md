# 02 – System: filesystem, snapshots, boot, security, drivers, updates

## Partitioning (installer default)

| Partition | Size | Type | Notes |
|---|---|---|---|
| ESP | 4 GiB | FAT32, mounted at `/boot` | Large because Limine snapshot entries need kernels/initramfs on the ESP |
| System | rest | LUKS2 → Btrfs | Full-disk encryption by default |

Swap: zram (no swap partition). Hibernation is not supported in v1.

### Next to Windows (dual boot, D-53)

When the chosen disk has a Windows Boot Manager on an EFI system partition, the installer offers *Install next to Windows*:

- **Space:** the largest free region on the disk if it has at least 40 GiB; otherwise the Windows NTFS partition is shrunk (`ntfsresize --info` for the smallest size, a dry run, then the filesystem, then the partition with `sfdisk`) to the size the user chose, at least what Windows uses plus 10 GiB. Shrinking is refused, with a short guide, when Windows hibernates or uses Fast Startup, has a pending disk check, or is BitLocker-encrypted; existing free space can still be used then.
- **Partitions:** Glassfort's own 4 GiB ESP and the system partition, as in the table above, in that region; all other partitions stay untouched (archinstall without wiping). Windows' EFI partition (often 100 MB) is not used, only read.
- **Boot:** Limine on Glassfort's ESP, a firmware entry "Glassfort" first in the boot order (the firmware would otherwise start Windows directly), and a "Windows" menu entry that starts the Windows Boot Manager from Windows' EFI partition (`uuid()` path, written by `limine-entry-tool --add-efi`, kept when `limine.conf` is rewritten). With Secure Boot the firmware checks the Windows Boot Manager against Microsoft's keys, which stay enrolled (D-08).
- **BitLocker:** enrolling Glassfort's Secure Boot keys changes PCR 7, so Windows asks for its BitLocker recovery key once; the installer only continues after the user confirms they have it.
- **Clock:** the hardware clock stays in local time (`/etc/adjtime` with `LOCAL`), as Windows expects.

## Btrfs subvolumes

| Subvolume | Mount point | Snapshotted | Notes |
|---|---|---|---|
| `@` | `/` | yes | System |
| `@home` | `/home` | separate config, manual/timeline only | User data |
| `@var_log` | `/var/log` | no | Logs survive rollbacks |
| `@var_cache_pacman_pkg` | `/var/cache/pacman/pkg` | no | Package cache |
| `@snapshots` | `/.snapshots` | – | Snapper storage |
| `@vm` | `/var/lib/glassfort/vm` | no | Windows VM images; `chattr +C` (no copy-on-write) |

Mount options: `compress=zstd:1,noatime`.

## Snapshots

- **snapper** with a `root` config for `@`.
- **snap-pac** creates a pre/post snapshot pair for every pacman transaction.
- Timeline snapshots for `@` are off; cleanup by number (keep the last ~20 pre/post pairs, plus important ones).
- **limine-snapper-sync** adds snapshots to the boot menu automatically.
  - Limit boot entries (`MAX_SNAPSHOT_ENTRIES`, start with 8) and keep ESP usage well below its limit (`LIMIT_USAGE_PERCENT`).
  - Pinning: "known good" states are marked with `snapper modify --userdata important=yes <id>` (Restore Points: "Keep"). Snapper keeps them separately from normal cleanup (`NUMBER_LIMIT_IMPORTANT`). limine-snapper-sync (1.33) has no option to keep pinned snapshots in the boot menu beyond `MAX_SNAPSHOT_ENTRIES`, and it can only restore snapshots that have boot entries; restoring older pinned snapshots needs work in the helper (open).
- Boot menu labels are human-readable, e.g. `Before update · 2026-11-19 14:30`.
- After booting into a snapshot, a banner says: *"You are running an earlier state. Restore it permanently?"* → restore via Restore Points.
- snap-pac snapshots are taken while pacman holds its lock, so each contains `/var/lib/pacman/db.lck`; after a restore, `glassfort-pacman-unlock.service` (glassfort-settings) removes the stale lock at boot.
- Limitation to communicate honestly: snapshots repair a broken system; they do not undo data that has left the machine.

### Restore Points (System Settings module, `glassfort-timemachine`)

- Timeline of snapshots (date, description, which update, pinned or not)
- Actions: *Restore this state* (with confirmation), *Pin*, *Show changes* (package diff between snapshots)
- Talks to snapper's D-Bus service for the timeline and pinning (members of `wheel` may do that, `ALLOW_GROUPS` in the root config); restore actions go through the helper and polkit (D-44: the helper is built in Phase 2 with snapshot actions only).
- Restore runs `limine-snapper-sync --restore` for the chosen snapshot without prompts (Glassfort patch, see `components/third-party/limine-snapper-sync`), then asks for a restart.

## Boot: Limine

- Limine with `limine-mkinitcpio-hook` and `limine-snapper-sync` (both AUR-only → carried in `components/third-party/`; verify upstream and licence when packaging).
- Entries: default kernel, LTS fallback, snapshots (see `01-architecture.md`).
- Plan B if Limine fails the Secure Boot tests: GRUB + grub-btrfs.

### Secure Boot with Limine

1. `sbctl create-keys`, then `sbctl enroll-keys --microsoft` (Microsoft keys kept for firmware option ROMs and dual-boot).
2. In `/etc/default/limine`: `ENABLE_ENROLL_LIMINE_CONFIG=yes`.
3. `limine-enroll-config` embeds the config checksum into the Limine EFI binary and signs it via sbctl; then `limine-update`.
4. **Do not sign kernels.** Limine verifies kernels and initramfs via BLAKE2B hashes in `limine.conf`. sbctl's mkinitcpio hook, which signs every kernel, is masked by `glassfort-settings` (`/etc/initcpio/post/sbctl` → `/dev/null`).
5. Assets referenced from `limine.conf` need a hash too, or Limine skips them: the boot menu wallpaper is `wallpaper: boot():/glassfort/boot-wallpaper.png#<b2sum>`, kept current by `glassfort-boot-theme` (glassfort-branding).
6. **Both binaries, after every config change.** limine-entry-tool enrolls and signs only `EFI/limine/limine_x64.efi`; Glassfort installs boot the removable path `EFI/BOOT/BOOTX64.EFI`. Inside `limine-snapper-sync`'s sandboxed service the binary is enrolled but not signed. Tested in QEMU (2026-12-02): after one pacman transaction the system no longer booted ("CHECKSUM MISMATCH FOR CONFIG FILE"). `glassfort-secureboot-sync` (glassfort-settings) therefore runs after every change of `/boot/limine.conf` (systemd path unit) and after Limine upgrades (pacman hook): it enrolls, signs `limine_x64.efi`, copies it over `BOOTX64.EFI`, and checks after a pause that nothing overwrote it.
7. Recovery: the checksum panic comes from Limine itself, so it also happens with Secure Boot off. Start the Glassfort USB stick, unlock and mount the system (ESP at `/boot`), then in a chroot run `limine-enroll-config` and `/usr/lib/glassfort/glassfort-secureboot-sync`.

The installer offers Secure Boot setup only when the firmware is in setup mode; otherwise it shows a short guide.

## Encryption

- LUKS2 for the system partition by default (Argon2id).
- systemd in the initramfs (`systemd`, `sd-vconsole`, `sd-encrypt`, `sd-btrfs-overlayfs`; kernel parameter `rd.luks.name=<LUKS UUID>=root`): only systemd-cryptsetup can unlock with the TPM, and every install takes the same boot path. archinstall writes the older busybox hooks (`udev`, `encrypt`, `cryptdevice=`); the Glassfort installer converts them.
- Optional TPM2 unlock via `systemd-cryptenroll --tpm2-device=auto` (PCR 7), always keeping the passphrase as fallback. The recovery key is shown once during installation.
  - **Only with Secure Boot** (maintainer decision 2026-12-02). PCR 7 measures the Secure Boot state and keys, so without Secure Boot the TPM would release the key to any system started on the computer. `glassfort-tpm-enable` (glassfort-settings) refuses then.
  - **Enrolled at the first start, not during the installation.** While installing, the firmware is still in setup mode, so PCR 7 does not yet have its final value. The installer adds a one-time key file inside the encrypted system (`/var/lib/glassfort/tpm-enroll.key`, root only) as an extra key slot. At the first start `glassfort-tpm-firstboot.service` enrolls the TPM with it, then removes that key slot and the file whether or not enrolling worked. Snapshots taken before that may still contain the file, but its key slot is gone.
  - Later, or after changing the Secure Boot keys: `sudo glassfort-tpm-enable` (asks for the passphrase).
  - `tpm2-tss` (needed by systemd-cryptsetup for TPM2) is already installed with `gnupg`, which pacman depends on.

## Hardening

| Measure | Implementation |
|---|---|
| Firewall | **firewalld**; incoming connections blocked by default. Zones per network via NetworkManager: on first connection, ask *"Private network (home/work)"* or *"Public network"* like Windows. Its D-Bus API is used by the assistant helper. |
| Mandatory access control | AppArmor enabled (kernel parameter `lsm=landlock,lockdown,yama,integrity,apparmor,bpf`) |
| Kernel | Hardened sysctl defaults (e.g. `kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `kernel.unprivileged_bpf_disabled=1`, `net.ipv4.conf.all.rp_filter=1`); document every value in `glassfort-settings` |
| Apps | Flatpak + Flatseal for sandboxed apps |
| Packages | Only signed packages (`SigLevel = Required DatabaseOptional`); AUR not enabled |
| Secrets | KDE Wallet unlocked at login via PAM |

## Graphics drivers

- Intel/AMD: Mesa (default).
- NVIDIA Turing and newer: `nvidia-open` (Arch default since driver 590).
- NVIDIA Pascal (GTX 10xx) and older: the 590 driver dropped support; use `nvidia-580xx-dkms`, carried in `[glassfort]` because it is AUR-only.
- The installer detects the GPU generation (PCI IDs) and installs the right driver. Hybrid laptops get PRIME render offload configured.

## Update flow (update app)

1. Fetch Arch news; if a news item since the last update mentions manual intervention, show it in plain language and require confirmation.
2. Check free space on the ESP and the system partition.
3. Create a pinned-candidate snapshot (snap-pac creates the pre snapshot automatically; the update app adds a description).
4. Run `pacman -Syu` (never `-Sy` alone) through the helper's `SystemUpgrade` method: polkit asks for the password, the helper logs to the journal (D-49). The app never runs pacman itself. The helper starts pacman in a transient systemd unit (its own unit is sandboxed without network), refuses while pacman's lock exists and streams the output as D-Bus signals.
5. Summarise in plain English: number of packages, notable ones (kernel, Plasma, Mesa), whether a restart is recommended.
6. On next boot: if the session started successfully, mark the post snapshot as "known good" (pin it and unpin older ones beyond the limit). The app records the post snapshot after the upgrade; an autostart entry pins it at the next login when the boot is new and not from a snapshot (booting a snapshot discards the record). These pins carry `glassfort=known-good` in snapper's userdata, the newest 3 are kept, and pins the user set are never removed.
7. If something is wrong: *"Go back to the state from 14:30?"* → restore in Restore Points.

Flatpak updates run separately (Discover handles Flatpaks only; Discover must not manage system packages).
