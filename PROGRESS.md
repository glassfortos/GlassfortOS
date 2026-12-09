# Progress

This file is the single source of truth for "what is happening right now".
Claude Code updates it **before** changing any other file (see `CLAUDE.md` §2).

## Current task

- **Status:** in progress  <!-- idle | in progress | blocked -->
- **Task:** Phase 2 – own ISO, installer, Time Machine, update app
- **Roadmap item:** Phase 2
- **Started:** 2026-11-22T22:25:00+01:00 (sub-task started 2026-11-23T22:36:57+01:00)
- **Plan:**
  - [x] Decisions from maintainer: dependencies of glassfort-settings, repo hosting + signing key, palette/fonts
  - [x] third-party: limine-mkinitcpio-hook, limine-snapper-sync (review upstream + licence, package)
  - [x] glassfort-settings: sysctl, zram, snapper root config, snap-pac, limine defaults, firewalld, AppArmor, keyd, pacman.conf
  - [x] CI: third-party packages cached, so only own components are rebuilt (verified in run 45074478611)
  - [x] glassfort-mirrorlist (file:// server for Phase 1, D-33) + docs for adding [glassfort] to pacman.conf
  - [x] repo/publish: sign packages and build a local repo database (repo-add --sign)
  - [ ] glassfort-keyring – deferred by maintainer until the real key exists (D-26); VM tests use repo/vm-test-key
  - [x] glassfort-theme (VM check of the live look pending, see VM test)
    - [x] record decisions D-34 (theme dependencies), D-35 (placeholder wallpapers)
    - [x] package skeleton + colour schemes GlassfortLight/GlassfortDark + kitty themes
    - [x] Kvantum theme (generated from the colour schemes by generate)
    - [x] GTK theme Glassfort (adw-gtk3 + palette, generated) and default settings.ini
    - [x] wallpapers: vector recreation of the maintainer's draft, light + dark, no logo (PNG rendered at build time)
    - [x] Global Theme: org.glassfort.desktop + org.glassfort.dark.desktop, /etc/xdg defaults, auto light/dark
  - [x] glassfort-branding (sub-task started 2026-11-24; maintainer decided: logo = their draft in images/, optimised + redrawn as vector):
    - [x] docs: D-24 Decided, docs/03 logo section
    - [x] logo SVGs: symbol (light/dark bg), app icon, flat monochrome (dark/white), lockups (wordmark as Inter Semibold outlines)
    - [x] package glassfort-branding (hicolor icon, /usr/share/glassfort/branding)
    - [x] Plymouth (b5ca80d), login screen (4416454), lock screen (glassfort-theme kscreenlockerrc) – already done, note was stale
    - [x] Limine boot menu theme (sub-task started 2026-12-09, maintainer request; checked with real Limine 12.11.3 in a QEMU/OVMF mini VM): glassfort-boot-theme in glassfort-branding writes a marked block of global options into limine.conf (wallpaper = dark Glassfort wallpaper copied to /boot/glassfort/ with its BLAKE2B hash, palette colours, branding "Glassfort"); pacman hook on wallpaper/script changes; glassfort-setup calls it; docs/02, docs/03, README
      - [x] VM check on an installed system: phase2-20261209-105858/07-limine-menu.png shows wallpaper (hash accepted with Secure Boot on), title and colours
  - [ ] glassfort-shell (sub-task started 2026-11-24; D-36: own QML plasmoids from the start):
    - [x] record D-36
    - [x] package skeleton + start menu plasmoid org.glassfort.startmenu (search, pinned grid, all apps, recent files, power menu, Super) + scripts/plasmoid-screenshot
    - [x] start menu: pin/unpin context menu (drag to reorder later)
    - [x] dock plasmoid org.glassfort.dock (jump lists + drag to reorder later):
      - [x] research org.kde.taskmanager TasksModel (jump list backend is applet-internal, not importable)
      - [x] dock: pinned + running icons, running indicator, click focuses/minimises/cycles, middle-click new instance
      - [x] context menu: new window, pin/unpin, close (jump lists later)
      - [x] hover window previews (live PipeWire thumbnails, click to switch, close button)
    - [x] control center plasmoid org.glassfort.controlcenter (Wi-Fi, Bluetooth, volume, brightness, night light, dark mode, DND, screen recording)
    - [x] panel layout (top bar + floating dock) in the global themes; verified with scripts/session-screenshot
    - [x] shortcut overlay: Super+/ (D-48), hold Super later
  - [x] meta package glassfort-desktop (keyring dependency added once D-26 key exists):
    - [x] decisions D-37 (curated Plasma), D-38 (SDDM), D-39 (apps as hard deps), D-40 (libreoffice-fresh)
    - [x] glassfort-setup applies every 50-glassfort*.preset (settings commit)
    - [x] glassfort-desktop PKGBUILD + 50-glassfort-desktop.preset (sddm, NetworkManager, bluetooth, power-profiles-daemon)
  - [x] VM test: plain Arch → pacman -S glassfort-desktop → break update → roll back from boot menu (tests/vm/phase1 PASSED 2026-11-25):
    - [x] check host tools (qemu, OVMF, KVM ok; no swtpm – not needed for Phase 1); maintainer approved a 3 GB VM
    - [x] automated plain Arch install in QEMU/OVMF (Btrfs layout per docs/02, Limine) – tests/vm/phase1 (uncommitted)
    - [x] local [glassfort] repo from CI packages, signed with repo/vm-test-key
    - [x] pacman -S glassfort-desktop + glassfort-setup, boot into Plasma – run 6: all first-boot checks ok incl. AppArmor
    - [x] break an update, roll back from the Limine snapshot menu – run 8 PASSED (15/15 checks)
- **Files expected to change:** tests/vm/*, PROGRESS.md
- **Next step if interrupted:** Phase 2 work is done in the VM (2026-12-09: phase2 --tpm 67/67 on the signed ISO). v0.2 released 2026-12-09. Open: Secure Boot/TPM on real hardware (deferred by the maintainer), then Phase 2.1 (dual boot).
- **Blocked because:** –

### Phase 2.1 – Dual boot next to Windows (sub-task started 2026-12-09T14:00:00+01:00, maintainer request, D-52/D-53, docs/09)
  - design (D-53 Decided): installer finds a Windows Boot Manager, shrinks the Windows NTFS partition itself (ntfsresize: --info for the minimum, then filesystem, then partition), or uses free space / a second disk; refuses with a guide when Windows hibernates (Fast Startup) or the partition is BitLocker-encrypted; own FAT boot partition (ESP type, 4 GiB like today) for Limine + kernels; Limine entry chainloads bootmgfw.efi; Microsoft keys stay; BitLocker warning; hardware clock in local time; test with the Windows 11 evaluation ISO in QEMU
  - implementation notes: archinstall `manual_partitioning`, `wipe: false`, only the new partitions listed (an existing ESP with the esp flag would be taken as archinstall's EFI partition); Limine stays in the removable path of Glassfort's own ESP, plus an NVRAM entry "Glassfort" first in BootOrder (efibootmgr), because the firmware would otherwise start the Windows Boot Manager
  - [x] commit 1 backend: detect Windows (ESPs with EFI/Microsoft/Boot/bootmgfw.efi, NTFS system partition, BitLocker, hibernation via ntfsresize --info, smallest size), free space; unit tests with recorded tool output
  - [x] commit 2 backend: plan mode "alongside" (windows_gib from the slider), shrink (ntfsresize then sfdisk), archinstall config with the new boot + system partitions, finish: Limine Windows entry, NVRAM entry, hardware clock local time; tests
  - [x] commit 3 UI: disk page "Install next to Windows" / "Erase disk", slider, backup confirmation, BitLocker recovery-key confirmation, guide when blocked; German strings
  - [x] commit 4 docs: docs/04, docs/02 (boot with two ESPs), installer README, docs/09
  - [x] commit 5 VM test: tests/vm/phase2 --dual-boot (Windows 11 evaluation ISO, unattended install, shrink, install, both boot, rollback) – check host disk space first (Windows ISO ~6 GB + VM disk)
  - [ ] VM runs: --dual-boot with and without Secure Boot
  - Files: components/glassfort-installer/*, iso/packages.x86_64 (ntfs-3g), tests/vm/*, docs/02, docs/04, docs/09
  - DiskPage rendered offscreen with test data (shrink, free space, BitLocker): layout and canContinue as intended
  - wiki (Installing-Glassfort) describes the released v0.2: update with the release that ships dual boot
  - commit 5 design: tests/vm/windows/autounattend.xml + gftest.cmd (startup task: GFWIN markers on COM1, chkdsk, shutdown); Windows base image cached as qcow2 backing file, per-run overlay; AHCI disk (/dev/sda); a "Windows Boot Manager" NVRAM entry is created first in the live ISO (like a real PC); vmdriver --windows-entry (one more Up for Snapshots) and --boot-windows; host has 31 GB free, results/ holds 14 GB (ask before deleting)
  - 2026-12-09 maintainer approved deleting old VM results; Windows 11 eval ISO (26H2) in ~/.cache/glassfort-vm/windows/, base image built (windows-base.qcow2)
  - VM run 1 (--dual-boot, ISO 48315586187): stage 1 failed, `ntfsresize` missing on the ISO (Arch moved it to `ntfsprogs`) and the disk list crashed with it -> ntfsprogs on the ISO, detection catches a missing tool; CD key prompt answered too briefly (fixed)
  - Next step if interrupted: wait for the CI ISO with ntfsprogs, then tests/vm/phase2 --dual-boot (then with --secure-boot)

### Release v0.2 (sub-task started 2026-12-09T11:40:00+01:00, maintainer request)
  - maintainer 2026-12-09: release v0.2 now, update every doc incl. features and screenshots; ISO name glassfort-2026.12.09 (second release in a month carries the day, D-25)
  - release ISO: CI run 48269268014 (e139697), tested phase2 --tpm 67/67 (phase2-20261209-105858)
  - [x] screenshots: update app (English, from a kept phase2 disk, launched via KRunner with LANGUAGE=en) + boot menu (phase2-20261209-105858), website/img + docs/images (webp)
  - [x] release workflow: requires the tag pushed beforehand at the CI run's commit, uses --verify-tag instead of --target (untested until the next release: a test would publish a tag)
  - [x] docs: D-25 addition, D-54 v0.2 scope (Decided by the maintainer 2026-12-09) (Proposed->confirm), docs/releases/v0.2.md, CHANGELOG, README, docs/07 release table, docs/09, docs/08, website (features + release.json), release workflow iso_name pattern
  - [x] wiki: Installing (Secure Boot/TPM), Updating (update app), Restore Points, Security, FAQ, Home version (pushed 8b27b2d)
  - [x] release: the workflow failed twice with HTTP 403 on POST /releases although the token had contents: write (likely: the tested commit's workflow files differ from main); tag v0.2 pushed at e139697, assets split and uploaded locally with gh (digests match SHA256SUMS), published 2026-12-09T11:26Z. Follow-up: fix the release workflow
  - [x] website release.json
  - [x] GitHub project board (keyring item done, v0.2 item), discussion announcement #2
  - Next step if interrupted: done

### Repository signing in CI (sub-task started 2026-12-09T00:00:00+01:00, maintainer decision 2026-12-09, changes D-26)
  - maintainer 2026-12-09: no hardware token; CI signs packages and the repository database with a key stored as a GitHub secret (risk explained: whoever takes over the GitHub account or the pipeline can sign packages)
  - [x] commit 1 docs: D-26 rewritten (CI signing, GitHub environment `signing` limited to main, offline backup + revocation certificate with the maintainer), docs/01 pipeline, docs/08 signing key, CLAUDE.md rule 7, README, docs/09
  - [x] commit 2 repo/create-signing-key: the maintainer runs it once; key is created in a temporary GNUPGHOME, secret goes straight to `gh secret set --env signing`, backup + revocation certificate to ~/glassfort-signing-key-backup, public key into components/glassfort-keyring
  - [x] GitHub environment `signing` (deployment branches: main only)
  - [x] maintainer runs `repo/create-signing-key` (2026-12-09, fingerprint C1D00859988DE160E90E501B9495319D52536F9E; secret + main-only environment verified)
  - [x] commit 3 glassfort-keyring package (public key, trusted, revoked)
  - [x] commit 4 CI: sign job (environment signing) -> signed repo artifact; build-iso uses it, ISO checks signatures, installer requires them when the medium's repo is signed; glassfort-desktop depends on glassfort-keyring
  - [x] VM run phase2 on the signed ISO (PASSED 67/67, 2026-12-09)
  - Files: docs/*, CLAUDE.md, README.md, repo/*, components/glassfort-keyring/*, components/glassfort-desktop/PKGBUILD, components/glassfort-installer/*, iso/*, scripts/build-iso, .github/workflows/ci.yml
  - Next step if interrupted: done

### Dual boot planned as Phase 2.1 (sub-task started 2026-12-02T17:30:00+01:00, maintainer request)
  - maintainer 2026-12-02: allow dual boot; schedule it as "Phase 2.1" (after v0.2, before Phase 3)
  - [x] DECISIONS: D-52 timing (Decided), D-53 MVP scope/design (Proposed)
  - [x] docs/09 Phase 2.1 section (out of Phase 4), docs/04 disk screen
  - [x] project board: new item "Phase 2.1 – Dual boot next to Windows" (Phase field: Phase 2, since adding a field option would rewrite all options); Phase 4 item renamed to "Installer: more languages"
  - maintainer 2026-12-02: the installer itself must be able to shrink the Windows partition -> D-53 and docs/09 updated
  - maintainer 2026-12-02: D-53 confirmed (Decided)
  - Next step if interrupted: done; Phase 2.1 starts after the v0.2 release

### Phase 2 follow-ups (sub-task started 2026-12-02T16:20:00+01:00, maintainer: follow-ups before v0.2/Phase 3; real hardware deferred)
  - [x] Ctrl+Alt+T: no terminal (Konsole's .desktop carries the shortcut, Glassfort ships kitty) -> hidden org.glassfort.terminal-shortcut.desktop in glassfort-shell, overlay row, docs/03
  - [x] translations (de) for the glassfort-shell plasmoids (none exist: overlay, start menu, dock, control center; domain plasma_applet_<id>)
  - [x] limine-snapper-notify vs. Glassfort restore banner: no duplicate (limine-restore-notify is already removed; limine-snapper-notify only turns journal errors mentioning limine-snapper into notifications) -> agent checks for such errors in every boot
  - [x] real SystemUpgrade with pending packages: agent installs the previous nano from archive.archlinux.org first
  - [x] VM run with both (phase2 --tpm)
    - run 1 (b7cc953, phase2-20261202-165612): 66/67; pending-update-prepared FAIL: nano is not installed on Glassfort and the archive download stalled; system-upgrade-upgraded-pending passed falsely (empty version == empty version)
    - [x] fix: pending package cowsay (installed just before, arch any), curl with retries to a local file, refuse an empty version
    - run 2 (8d5e718, CI 46929436895, results phase2-20261209-095512): 65/67; the two pending checks failed because the test VM is German and `pacman -Qi` prints "Architektur", so the agent found no archived cowsay (test bug) -> LC_ALL=C
    - [x] run 3 on the ISO of e139697 (CI 48269268014, green incl. Sign repository; also covers repository signing and the Limine boot menu look)
      - attempt 1 stopped: gh run download stalled at 1.97 of 2.54 GB, its zip sat in /tmp (tmpfs, RAM) -> phase2/live-iso download with TMPDIR=$cache (b5fe1bc)
      - attempt 2 PASSED 67/67 (results phase2-20261209-105858): pending update prepared and upgraded by SystemUpgrade, install from the signed repository, themed Limine menu with Secure Boot on
  - Next step if interrupted: done

### TPM2 unlock (sub-task started 2026-12-02T15:10:00+01:00, roadmap Phase 2, D-09, docs/02 "Encryption")
  - maintainer 2026-12-02: systemd initramfs (sd-encrypt) for all installs; offered in the installer (checkbox, off by default) and as `sudo glassfort-tpm-enable`; only with Secure Boot (Glassfort keys, PCR 7)
  - finding: PCR 7 during the install (setup mode) differs from the installed system's, so the installer only marks the wish; the enrollment runs at the first boot with Secure Boot on
  - [x] read installer/glassfort-setup: archinstall writes udev/keymap/consolefont/encrypt + cryptdevice=PARTUUID unless a FIDO2 key is used
  - [x] commit 1: sd-encrypt initramfs for all installs (installer converts after glassfort-setup, then limine-update; VM test uses rd.luks.key=)
  - [x] VM test of commit 1: covered by the --tpm and plain runs on commit 4
  - [x] commit 2: glassfort-tpm-enable + glassfort-tpm-firstboot(.service) in glassfort-settings 0.4.0, docs/02; tpm2-tss already comes with gnupg (no new dependency)
  - [x] commit 3: installer checkbox (TPM2 present + setup mode), one-time key, DonePage messages, German strings
  - [x] commit 4: phase2 --tpm (swtpm), checks: offered, one-time key, enrolled, slots kept, every later boot unlocked by the TPM (driver: 5 min without agent = FAIL)
  - [x] VM run phase2 --tpm on the ISO with commit 4: PASSED 63/63 (CI 46893482452, results phase2-20261202-151304); slots after enrollment: 0 password, 2 recovery, 3 password (test key), 4 tpm2
  - [x] check `tpm-unlocked-boot` matched only ACPI lines (weak): replaced by logging systemd-cryptsetup lines; proof = boot without key file + driver timeout
  - [x] same ISO without options: PASSED 38/38 (phase2-20261202-154318); docs/07, docs/09, tests/vm/README updated; wiki waits for real hardware (D-47)
  - Real hardware (Secure Boot + TPM on 3–4 firmware vendors): deferred by the maintainer 2026-12-02
  - Files: components/glassfort-installer/*, components/glassfort-settings/*, tests/vm/*, docs/02, docs/04, docs/07
  - Next step if interrupted: sub-task done (VM); next: real hardware with the maintainer

### Secure Boot with Limine (sub-task started 2026-12-02T11:50:00+01:00, roadmap Phase 2, D-08, docs/02)
  - [x] research (2026-12-02, QEMU: OVMF_CODE.secboot + fresh VARS, disk of phase2-20261202-110829; experiment dir ~/.cache/glassfort-vm/sb):
    - sbctl create-keys + enroll-keys --microsoft from the installed system works (setup mode -> keys, SB on after reboot)
    - ENABLE_ENROLL_LIMINE_CONFIG=yes + limine-update: enrolls + signs only EFI/limine/limine_x64.efi; EFI/BOOT/BOOTX64.EFI (the path our installs boot, removable layout) stays unsigned -> "Access Denied" with SB on
    - copying the signed limine_x64.efi to BOOTX64.EFI boots with SB on
    - after ONE normal pacman transaction (snap-pac snapshots -> limine-snapper-sync rewrites limine.conf): limine_x64.efi re-enrolled but NOT signed; BOOTX64.EFI keeps the old checksum -> "PANIC: CHECKSUM MISMATCH FOR CONFIG FILE", also with SB off (Limine's own check): docs/02 recovery step 7 does not work, needs a live USB
    - likely cause of the missing signature: limine-snapper-sync.service sandbox (CapabilityBoundingSet=CAP_SYS_ADMIN, ProtectKernelTunables) -> to verify
    - sbctl's mkinitcpio post hook signs /boot/vmlinuz-* (CLAUDE.md rule 5): must be disabled (NoExtract)
    - the ESP also has EFI/BOOT/BOOTIA32.EFI from archinstall (unsigned, 32-bit)
  - [x] maintainer 2026-12-02: sbctl in glassfort-settings, kernel signing hook off; own path unit; correct docs/02 recovery
  - [x] commit 1 settings: sbctl dep; /etc/initcpio/post/sbctl -> /dev/null (mkinitcpio skips sbctl's kernel signing, CLAUDE.md rule 5); glassfort-secureboot-sync (enroll + sign limine_x64.efi, copy to BOOTX64.EFI, re-check after a pause because limine-snapper-sync's own post hook can overwrite it unsigned) run by a .path unit on /boot/limine.conf and a pacman hook on limine upgrades; docs/02
  - [x] commit 2 installer: firmware in setup mode -> sbctl create-keys, enroll-keys --microsoft, ENABLE_ENROLL_LIMINE_CONFIG=yes, sync
  - [x] commit 3 VM test pushed (2923096); its CI (46867162051) failed in Lint: d08d6ad changed installer files without updpkgsums -> fixed in commit 4
  - [x] commit 4 (maintainer request): glassfort-secureboot-enable in glassfort-settings (same steps as the installer, for later use after putting the firmware in setup mode); installer calls it; DonePage shows the Secure Boot result (enrolled / setup mode off -> short guide)
  - [ ] re-run phase2 --secure-boot (and once without) on the ISO with commit 4
    - run 2026-12-02 (CI 46867734237): 46 ok, 1 FAIL "boot files settled" after the broken update. Cause: `pacman -Rdd systemd` removes /usr/lib/systemd/systemd-executor, so PID 1 can no longer start glassfort-secureboot-sync.service; limine-snapper-sync enrolled the new entry, BOOTX64.EFI stayed stale (NVRAM entry boots limine_x64.efi, so the boot worked). Test gap, not product: fix = settle before the break (path unit with systemd intact), after the break the agent runs the sync script itself
    - [x] commit 5: test fix (settle checks named after-updates/after-break/after-restore)
    - [x] re-run --secure-boot on the ISO with commit 5: PASSED 49/49 (CI 46877546363, results phase2-20261202-133257)
    - [x] same ISO without --secure-boot: PASSED 36/36 (results phase2-20261202-140636)
    - [x] docs/07, docs/09, tests/vm/README updated; wiki page waits for real hardware (D-47: only tested features; the VM is not real firmware)
  - Open (needs maintainer): Secure Boot on 3–4 real firmware vendors; TPM unlock with swtpm untested
  - Files: components/glassfort-installer/*, components/glassfort-settings/*, components/third-party/*, tests/vm/*, docs/02, docs/07
  - Next step if interrupted: sub-task done (VM); next: real hardware with the maintainer, swtpm TPM unlock

### glassfort-update, part 2 (sub-task started 2026-12-01T23:10:00+01:00, roadmap Phase 2, D-49/D-50)
  - [x] commit 1 helper: SystemUpgrade() (no args; polkit org.glassfort.helper.system-upgrade auth_admin_keep; fixed `pacman -Syu --noconfirm`; refuses while pacman's lock exists; output lines as D-Bus signal UpgradeOutput; audit log; unit tests); README, docs/02
  - [x] commit 2 glassfort-update UI (PySide6 + Kirigami): check -> news/space -> update through the helper -> summary -> restart
  - [x] commit 3 known-good: after a successful session start, pin the post snapshot of the last upgrade
  - Files: components/glassfort-helper/*, components/glassfort-update/*, docs/02-system.md, tests/vm/*
  - maintainer 2026-12-02: glassfort-desktop depends on glassfort-update (yes)
  - [x] commit 4 VM test pushed (cf1f306); its CI failed on shellcheck SC2016 in the agent -> fix commit
  - [x] VM test of the update app PASSED 2026-12-02 (36/36, CI run 46852108957); SystemUpgrade had nothing to upgrade there, so a real upgrade with packages is still unobserved
  - Next step if interrupted: sub-task done; next Secure Boot (QEMU OVMF with custom keys + swtpm first)

### v0.1 everywhere in the docs (sub-task started 2026-12-01T22:50:00+01:00, maintainer request)
  - [x] find every place that describes the release state (repo docs, website, wiki, GitHub About/Project, CHANGELOG)
  - [x] update them; checks: links, JSON, consistency with DECISIONS
  - [x] commit + push repo (ff9478e), push wiki, GitHub Project board (Restore Points done, update app in progress, v0.1 item), Discussions announcement #1
  - [x] fix: Pages deploy fails on the first attempt ("No artifacts named github-pages") – split build and deploy jobs as in GitHub's starter workflow
  - done: Website run of 79a1974 deployed on the first attempt. Was: grep for "no public", "being tested", "not released", "coming", "preview", "Phase 2" across docs/, website/, README, CONTRIBUTING, wiki

### Side tasks while the Phase 2 VM run downloads (sub-task started 2026-12-01T14:45:00+01:00, maintainer request)
  - [x] 1 CI: keep the ISO artifact 14 days instead of 3 (expired ISO blocked today's VM rerun); phase2 says so when no ISO is left
  - [x] 2 installer: language switch blocks the UI ~10 s. Cause (likely): the time zone ComboBox binding reads installer.timezones, which runs `timedatectl list-timezones` synchronously, on every plan change (3 per click) and on retranslate. Fix: cache time zones/keyboards in installer_ui.py, one plan update per click (committed)
  - [ ] 2b verify the language switch is instant in the live ISO VM (tests/vm/live-iso, after the phase2 run frees memory)
  - [x] 3 installer: hide the Wi-Fi step dot when that screen is skipped (was a faded dot)
  - [x] 4 PROGRESS: tick Restore Points commit 1 (D-44 is already Decided and in docs/09)
  - Files: .github/workflows/ci.yml, tests/vm/phase2, components/glassfort-installer/*
  - [x] 6 fix: c6b7587/46c3a7d/57d5383 changed package sources without updating sha256sums -> CI package build failed; sums updated, all PKGBUILDs pass makepkg --verifysource
  - [x] 7 CI lint: check PKGBUILD source checksums early (fast job, no chroot)
  - [x] 8 Ctrl+Shift+Esc opens the system monitor: /etc/xdg/kglobalshortcutsrc from glassfort-shell (Plasma 6.8 default is Meta+Esc, not Ctrl+Esc); verify in the VM session (5b)
  - [x] 9 glassfort-update, first part without VM:
    - [x] 9a docs: D-49, D-50 (Proposed), docs/01, docs/02 update flow, docs/09
    - [x] 9b package skeleton + Python backend (Arch news + manual intervention since last upgrade, free space on / and the ESP, summary of the transaction) + pytest + CI lint step
    - [ ] later (needs VM): helper SystemUpgrade method, Kirigami UI, known-good pin on next boot
  - [x] 10 decisions review with the maintainer 2026-12-01: Decided D-25, D-27 (no telemetry), D-42, D-46, D-47, D-48, D-49, D-50; D-43 stays Proposed (ask what to change)
  - [x] 2b live ISO VM (ISO of 46662941191): language switch done in < 2.6 s incl. click+screenshot (was ~10 s); 4 step dots when wired
  - [x] 11 live VM findings (fixed: a, b; verified live with German layout): (a) Super+/ does nothing on the German layout (/ = Shift+7) -> maintainer chose Super+K (D-48); (b) /etc/xdg/kglobalshortcutsrc is NOT read by kglobalaccel (KWin), Ctrl+Shift+Esc only works from a .desktop file with X-KDE-Shortcuts (verified live) -> replace bc1cf6e's file; (c) later: Meta+A is Plasma's "next activity", conflicts with the assistant key (Phase 3); overlay popup is very transparent over windows in the VM
  - [x] 12 installer window title on German: "Glassfort installieren — Install Glassfort" -> display name retranslated (verified live)
  - [x] 13 popup transparency: VM-only (llvmpipe, KWin blur off); noted in tests/vm/README. Later, with Glassfort's own Plasma style: a more opaque fallback when blur is off (many people try a distro in a VM without 3D)
  - [x] 14 v0.1 developer preview (published 2026-12-01) (maintainer request 2026-12-01; chose: ISO on GitHub in 2 parts, tag v0.1 + ISO name glassfort-2026.12, rebuild + test before release):
    - [x] 14a docs for "ISO exists": README, docs/01 (hosting exception), docs/04, docs/07, docs/08, docs/09 (D-29 v0.1 scope), DECISIONS (D-29, D-51), website, wiki
    - [x] 14b release workflow: publish the tested CI ISO artifact (split < 2 GiB, SHA256SUMS) to a GitHub pre-release
    - [x] 14c CI ISO of the release commit -> phase2 VM test + Super+K/Ctrl+Shift+Esc check (run 46685411543: 28/28, shortcuts ok)
    - [x] 14d tag v0.1, run the release workflow, fill website/release.json
  - Maintainer answers 2026-12-01 for glassfort-update (record as decisions when that work starts): pacman -Syu runs through a typed glassfort-helper D-Bus method (SystemUpgrade, polkit auth_admin_keep, journal log; extends D-44 already in Phase 2); app in Python + PySide6/Kirigami like the installer
  - [x] 5 shortcut overlay: maintainer chose Super+/ now, hold-Super later (D-48 Proposed); plasmoid org.glassfort.shortcuts in the top bar, layout.js sets Meta+/; screenshot via plasmoid-screenshot ok
  - [x] 5b check in a VM session (2026-12-01, live ISO; Super+/ failed on German layout -> Super+K): Super+/ opens it (also with the German layout, where / is Shift+7), icon placement in the top bar; then add it to the wiki page The-desktop (D-47: only tested features)

### Wiki as user guide (sub-task started 2026-11-26T22:00:00+01:00, maintainer request)
  - [x] D-47 (Proposed): Wiki = user guide for stable, user-facing topics; docs/ stays the specification
  - [x] pages: Home, sidebar/footer, Installing, Restore Points, Desktop, Security, Getting help, FAQ, Glossary, For contributors
  - [x] only what is built and unlikely to change; each page says which version it applies to
  - [x] link wiki from README, website, CONTRIBUTING; remove the open wiki question

### Repository polish (sub-task started 2026-11-26T21:45:00+01:00, maintainer request)
  - [x] 1 GitHub Actions to current majors (Node 24) + Dependabot (actions, cargo)
  - [x] 2 README: dark/light logo via <picture>, badges (CI, website, licence)
  - [x] 3 .gitignore: .vscode/, images/ (maintainer's reference drafts)
  - [x] 4 security: Dependabot alerts, secret scanning + push protection
  - [x] 6 topics
  - [x] 7 GitHub Project "Glassfort Roadmap" (https://github.com/orgs/glassfortos/projects/1, public, linked; 23 draft items with Phase + Status; keep in sync with docs/09) (phases from docs/09) linked to the repo

### GitHub issues and discussions (sub-task started 2026-11-26T21:20:00+01:00, maintainer request)
  - [x] issue forms: bug report, feature request; config.yml (no blank issues, links: Q&A discussions, private security report, website)
  - [x] discussion category forms (Q&A, Ideas); enable Discussions (gh api); labels triage + area labels
  - [x] D-46 (Proposed): GitHub Discussions as the support channel for now (docs/08 "Support channel" was Open); CONTRIBUTING, README links
  - [x] check private vulnerability reporting is enabled (SECURITY.md relies on it)

### Restore Points / glassfort-timemachine (sub-task started 2026-11-26T16:10:00+01:00, roadmap Phase 2)
  - [x] research (2026-11-26): snapper root config already has ALLOW_GROUPS="wheel" (list/pin via snapper D-Bus without root); `limine-snapper-sync --restore` can restore any snapshot in its manifest, also from the normal system, but only interactively (stdin prompts) -> needs a small non-interactive patch (`--restore <id> --yes`); no Rust/cmake/ECM on this host. Was: research: snapper D-Bus permissions, limine-snapper-restore (non-interactive?), helper/polkit per docs/02, tooling here (Rust, KF6 dev)
  - [x] maintainer decided 2026-11-26: minimal glassfort-helper now (Rust, D-Bus + polkit, snapshot actions only) -> D-44; maintainer installs rust, cmake, extra-cmake-modules on the host
  - [x] commit 1 docs: D-44, docs/02 (helper scope for Phase 2), docs/09 (helper partly in Phase 2)
  - [x] commit 2 third-party/limine-snapper-sync: patch for non-interactive `--restore <id>` (no prompts), reviewed
  - [x] commit 3 glassfort-helper: Rust system service org.glassfort.Helper1, RestoreSnapshot(id) with polkit (auth_admin_keep), journal audit log, D-Bus activation, unit tests
  - [x] commit 4 glassfort-timemachine: KCM (C++/QML): timeline from snapper D-Bus, pin/unpin, restore via helper
  - [x] commit 5 banner after booting a snapshot ("You are running an earlier state. Restore it permanently?") opening the Time Machine; replaces upstream's terminal notifier
  - [x] commit 6 glassfort-desktop depends on helper + timemachine; VM test restores through the helper instead of limine-snapper-restore
  - Files: components/glassfort-timemachine/ (new), maybe components/glassfort-helper/, docs/02, docs/DECISIONS.md

### Website (sub-task started 2026-11-26T15:40:00+01:00, parallel to the phase2 VM run)
  - [x] PROGRESS note; D-43 (Proposed): static site in website/, GitHub Pages via Actions, no trackers, no external requests, self-hosted Inter (OFL)
  - [x] website/: hero with logo + animated glass shapes, vision, six promises, features, screenshots, download (from website/release.json; "coming soon" until an ISO is published), docs link, footer
  - [x] Pages workflow (.github/workflows/pages.yml), CLAUDE.md scope `website`, docs/01 layout, docs/08 hosting
  - [x] check locally (headless Chromium screenshots, link check), commit, push
  - [x] enable GitHub Pages (Actions source), maintainer approved 2026-11-26: live at https://glassfortos.github.io/GlassfortOS/
  - Open: Impressum/privacy page (docs/08, legal; maintainer's data needed)

### Follow-ups (sub-task started 2026-11-25, maintainer: open items first)
  - [x] qmllint in CI (scripts/check-qml, CI job qml in an Arch container, allowlist)
  - [x] wallpaper dithering against banding (zero-mean grain filter)
  - [x] SDDM login theme (glassfort-branding: theme 'glassfort' reusing Breeze's QML, dark wallpaper, lockup as logo)
  - [x] lock screen wallpaper (glassfort-theme: /etc/xdg/kscreenlockerrc)
  - [x] Plymouth (D-41) + Glassfort KSplash; VM test 18/18 with realistic cmdline, boot fully branded
  - [x] dock jump lists (Kicker app model, looked up per app on menu open)

### GitHub page (sub-task started 2026-11-25)
  - [x] README: status after Phase 1, features, screenshot
  - [x] About: description, topics (gh repo edit); social preview image only via web UI

### Move to the glassfortos organisation (2026-11-25)
  - [x] maintainer created org glassfortos and transferred the repo; git remote updated
  - [x] replace the project URL in PKGBUILDs, metadata, docs (checksums)

### Phase 2 (started 2026-11-25)
  - [x] D-12: no interim Calamares; own installer moves into Phase 2 (docs/04, docs/09, docs/01)
  - [x] iso/: archiso profile (releng-based): live session with the Glassfort desktop, local [glassfort] repo (installer autostart follows with the installer)
  - [x] ISO build: script + CI job (privileged archlinux container), boot test in QEMU (tests/vm/live-iso)
  - [x] glassfort-installer backend: glassfort-install (plan JSON -> archinstall config, run, post-install: repo, Wi-Fi, look, recovery key) + pytest
  - [x] glassfort-installer frontend: PySide6 + Kirigami QML, 5 screens (docs/04)
  - [x] ISO: bake [glassfort] repo into /srv/glassfort/repo, installer autostart
  - [x] VM test: install from the ISO (first install 2026-11-25; fixes committed; boots to the desktop)
  - [x] ISO install test + rollback on the installed system: tests/vm/phase2 PASSED 2026-11-26 (21/21; UI clicks still manual, backend driven with the UI's plan)
  - [ ] Follow-ups: Limine menu label "Glassfort" verified (phase2 check), tray network icon missing on installed desktop (check), UI translations (de): done, verified live in the ISO VM 2026-11-26 (language switch retranslates the running UI); new: language switch blocks the UI ~10 s (setKeyboard/kwriteconfig synchronous?), step dots look odd when the Wi-Fi page is skipped
