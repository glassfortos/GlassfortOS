# VM tests

## Phase 1: plain Arch → Glassfort → broken update → rollback

The done criterion of roadmap Phase 1
([`docs/09-roadmap.md`](../../docs/09-roadmap.md)), automated in QEMU/KVM
with OVMF (UEFI):

```sh
tests/vm/phase1                 # packages from the latest green CI run
tests/vm/phase1 --packages out/ # or locally built packages
```

1. **Stage 1 (install):** boots the official Arch ISO (checksum verified)
   with `script=`, which runs [`guest/install.sh`](guest/install.sh) in the
   VM. It installs plain Arch the way archinstall does with Btrfs and
   Limine (4 GiB ESP at `/boot`, the subvolumes from
   [`docs/02-system.md`](../../docs/02-system.md)), builds a local
   `[glassfort]` repository from the packages, signed with a throwaway key
   that only exists in the VM (`repo/vm-test-key`, D-26), and runs
   `pacman -S glassfort-desktop`. For the test only, SDDM logs the test user
   in automatically.
2. **Stage 2 (system):** [`guest/glassfort-vmtest`](guest/glassfort-vmtest)
   runs on every boot and reports `GFTEST` lines on the serial console:
   - first boot: checks services, Plasma, snapper, AppArmor, the repository,
     the boot splash setup (plymouth hook, `splash`, theme) and the Limine
     snapshot entries; the host takes screenshots of the boot (splash) and
     the desktop; then a
     normal update and a broken one (`pacman -Rdd systemd`: the next normal
     boot has no init), reboot;
   - the normal boot fails (no init) – the kernel command line is realistic
     (no serial console, `quiet splash`), so the driver notices it by the
     agent staying silent (or "no usable init" if visible), then [`vmdriver.py`](vmdriver.py)
     resets the VM and, like a user, boots the snapshot taken *before* the
     broken update from the Limine menu (the newest snapshot is the "post"
     snapshot of the broken update and is broken too). Keys are sent once
     the menu is on screen; in Limine, Up/Down wrap around and Right/Enter
     only open directories;
   - booted from the snapshot: the desktop user lists and pins snapshots
     through snapper's D-Bus service (as Restore Points does), cannot
     restore without the admin password (polkit refuses), and gets the
     "earlier state" notification; then root restores the snapshot through
     `glassfort-helper` (`RestoreSnapshot`) and reboots;
   - normal boot again: systemd is back, the desktop runs.

   Since the update app (D-49/D-50) the first boot also upgrades the whole
   system through `glassfort-helper`'s `SystemUpgrade` (as root; the desktop
   user is refused without a password), checks the audit log and that the
   app's window starts, and records the upgrade's post snapshot; the
   snapshot boot checks that the record is dropped, and the last boot that
   a record from an earlier boot is pinned as known good.

The host only downloads the ISO, serves files on `127.0.0.1:8642` and reads
the serial console; nothing is installed or changed on the host. Not
covered here: LUKS (the passphrase prompt cannot be automated in this
setup), Secure Boot and TPM (Phase 2).

First green run: 2026-11-25, 15 checks ok; with the boot splash 18 (about 25 minutes, most of it
downloads).

Results go to `~/.cache/glassfort-vm/results/<time>/`: `phase1.log`,
`checks.txt`, serial logs per boot and screenshots. The VM uses 3 GiB RAM
(`--memory`) and a 40 GiB sparse disk; the ISO and the VM's downloads
take about 4 GB.

Needs: qemu, edk2-ovmf, libarchive (bsdtar), libisoburn (xorriso), curl,
python, imagemagick, github-cli.

## Phase 2: install from the Glassfort ISO → broken update → rollback

```sh
tests/vm/phase2                 # ISO from the newest green CI run on main
tests/vm/phase2 --iso FILE      # or a local ISO
tests/vm/phase2 --reuse DIR     # stage 2 only, on the disk of an earlier run
```

CI keeps the ISO artifact for 14 days. If the newest one has expired, build
a fresh one with `gh workflow run ci.yml --ref main` (about 2.4 GB to download).

1. **Stage 1 (install):** boots the ISO and waits for the installer UI,
   then runs `glassfort-install` through the QEMU guest agent with the plan
   the UI sends (German, encrypted disk). It checks that a recovery key was
   shown, that the ESP has only Glassfort's `limine.conf` (archinstall's
   copy in `EFI/BOOT/` would hide the snapshot entries) and that the boot
   menu entry is called "Glassfort". Then it prepares the installed system
   for unattended boots: the Phase 1 test agent and, for the test only, a
   LUKS key file in the initramfs (`rd.luks.key=`), so no passphrase has to be
   typed, plus SDDM autologin.
2. **Stage 2 (system):** the Phase 1 rollback test on the installed system
   ([`vmdriver.py`](vmdriver.py)).

The installer UI itself is not clicked through here; see below.

First green run: 2026-11-26, 21 checks ok, about 20 minutes (ISO from CI
run 45834497492). Results go to
`~/.cache/glassfort-vm/results/phase2-<time>/`; `--keep` keeps the 60 GiB
sparse disk. Needs the same tools as Phase 1 plus a 4 GiB VM; `--memory 2560`
is enough when the host is short on memory.

With `--secure-boot` the VM uses OVMF's Secure Boot build (SMM, secure
flash) with empty variables, i.e. setup mode: the installer enrolls
Glassfort's own keys (sbctl, Microsoft keys kept), and every later boot
runs with Secure Boot on. Extra checks: the installer enrolled the keys,
`ENABLE_ENROLL_LIMINE_CONFIG=yes`, `BOOTX64.EFI` equals the enrolled and
signed `limine_x64.efi`; in the first boot, the snapshot boot and after
the restore: Secure Boot is on and both binaries are signed; kernels are
not signed. Before each reboot the agent waits until
`glassfort-secureboot-sync` has caught up with the last `limine.conf`
change.

With `--tpm` (implies `--secure-boot`; needs `swtpm`) the VM also gets a
TPM 2.0. One TPM state serves the whole run (`tpm/` in the results
directory). The plan asks for TPM unlock, and stage 1 checks that the
installer offers it and left its one-time key. In the first boot the agent
checks `glassfort-tpm-firstboot.service`: the TPM slot was enrolled, the
one-time key is gone, and the passphrase and recovery slots are kept.
Then it takes the test key file out of the initramfs and reboots. Every
later boot (normal, snapshot, after the restore) can only be unlocked by
the TPM. If a boot waits for the passphrase instead, the driver reports
`tpm-unlock` as failed after 5 minutes.

With `--dual-boot --windows-iso FILE` (Phase 2.1, D-53; needs `xorriso`)
Glassfort goes next to Windows 11. The first run installs Windows
unattended from Microsoft's unmodified evaluation ISO
(`windows/autounattend.xml`: EFI, MSR, C: and a recovery partition on an
80 GiB SATA disk; hibernation and Fast Startup off; a startup task from
`windows/gftest.cmd`) and caches it as `windows-base.qcow2`; every run
writes to an overlay on top. In the live system the test first adds a
"Windows Boot Manager" firmware entry at the front, like a real PC, then
installs with the smallest Windows size the installer offers (the most
shrinking). Stage 1 also checks the Windows boot menu entry (last
top-level entry), the local-time hardware clock, Glassfort first in the
firmware boot order and the shrunk Windows partition. Stage 2 is the
rollback test (`vmdriver.py --windows-entry`: one more Up in the menu).
Stage 3 starts Windows from the Limine menu (`--boot-windows`); its
startup task writes `GFWIN booted` and the result of `chkdsk C:` to the
serial port and shuts down. Combine with `--secure-boot` to check that
the Windows Boot Manager still starts after Glassfort's keys are
enrolled (Microsoft's keys are kept). The evaluation ISO is used only
here and never shipped (CLAUDE.md rule 9).

Last green runs: 2026-12-02, ISO from CI run 46893482452 (commit
d44805e, systemd initramfs with sd-encrypt), 2560 MiB VM: with `--tpm`
63 checks ok, without options 38 checks ok. Before that, on the ISO
from CI run 46877546363 (commit 1cb5dba): with `--secure-boot` 49 checks
ok, without it 36. The checks include the update app (SystemUpgrade
through glassfort-helper, the app's window, known-good record and pin).
Since 2026-12-02 the agent first downgrades `cowsay` to its previous version
from the Arch Linux Archive, so SystemUpgrade has a real package to
download and upgrade (`system-upgrade-upgraded-pending`). It also checks in
every boot that the journal has no error mentioning limine-snapper:
`limine-snapper-notify` would show each one as a desktop notification next
to Glassfort's banner. In the runs listed above, `pacman -Syu` had nothing
to upgrade (the ISO was hours old), so the
download and transaction path of SystemUpgrade was not exercised.

The broken update removes systemd, and with it
`/usr/lib/systemd/systemd-executor`: PID 1 can then no longer start
services, including `glassfort-secureboot-sync.service`. The agent
therefore checks the path unit after the updates (systemd intact) and
runs the sync script itself after the break.

## Live ISO: boot and screenshots

```sh
tests/vm/live-iso               # ISO from the newest green CI run on main
tests/vm/live-iso --iso FILE    # or a local ISO
```

Boots the Glassfort ISO (UEFI, 4 GiB RAM, an empty 60 GiB sparse disk as
installer target) and takes screenshots for four minutes: boot menu, live
desktop, the installer starting by itself. Results go to
`~/.cache/glassfort-vm/results/live-<time>/`. The ISO download is about
2.5 GB and is kept in the cache (checksum verified).

First run: 2026-11-25 – the live session reaches the Glassfort desktop and
the installer opens on its first screen after about 40 seconds.

Without a virtual 3D GPU, KWin renders with llvmpipe and leaves its blur
effect off, so translucent Plasma popups (Breeze style) show the windows
behind them sharply. That only happens in such VMs; on real hardware the
background is blurred.

## Installing from the ISO (manual, with `vmctl.py`)

[`vmctl.py`](vmctl.py) drives a running VM: screenshots, keys and text
(QEMU monitor), mouse clicks (QMP, absolute coordinates for the USB tablet;
start QEMU with `vmport=off`, otherwise the VMware mouse emulation takes the
pointer events) and commands in the live system (QEMU guest agent, which is
on the ISO).

First installation: 2026-11-25. Language and layout screen, Wi-Fi skipped
when wired, disk and account screens driven in the UI; the installation
itself through the backend with the plan the UI sends (mouse clicks in the
VM are not reliable enough yet for the remaining screens). The installed
system boots through the Plymouth LUKS prompt to a German SDDM and the
Glassfort desktop. Not automated yet: a full unattended run like
`tests/vm/phase1`.
