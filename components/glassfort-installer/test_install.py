# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the installer backend (no root, no disks touched)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import glassfort_install as gi

GIB = 1024**3


@pytest.fixture
def zoneinfo(tmp_path: Path) -> Path:
    (tmp_path / "Europe").mkdir()
    (tmp_path / "Europe" / "Berlin").write_text("TZif")
    (tmp_path / "UTC").write_text("TZif")
    return tmp_path


def plan_data(**over) -> dict:
    data = {
        "locale": "de_DE",
        "keyboard": "de-latin1",
        "timezone": "Europe/Berlin",
        "disk": "/dev/nvme0n1",
        "username": "jan",
        "full_name": "Jan",
        "password": "correct horse",
    }
    data.update(over)
    return data


def test_valid_plan(zoneinfo: Path) -> None:
    plan = gi.parse_plan(plan_data(), zoneinfo)
    assert plan.encrypt is True
    assert plan.passphrase == "correct horse"
    assert plan.look == "auto"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("locale", "de_DE.UTF-8; rm -rf /"),
        ("keyboard", "de latin1"),
        ("timezone", "../../etc/passwd"),
        ("timezone", "Mars/Olympus"),
        ("disk", "/dev/sda1"),
        ("disk", "/dev/../sda"),
        ("username", "root"),
        ("username", "Jan"),
        ("username", "-x"),
        ("full_name", "a:b"),
        ("password", ""),
        ("disk_passphrase", "short"),
        ("hostname", "my_host"),
        ("look", "neon"),
    ],
)
def test_invalid_plan(zoneinfo: Path, field: str, value: str) -> None:
    with pytest.raises(gi.PlanError):
        gi.parse_plan(plan_data(**{field: value}), zoneinfo)


def test_unknown_field(zoneinfo: Path) -> None:
    with pytest.raises(gi.PlanError, match="unknown"):
        gi.parse_plan(plan_data(shell="/bin/sh"), zoneinfo)


def test_separate_disk_passphrase(zoneinfo: Path) -> None:
    plan = gi.parse_plan(plan_data(disk_passphrase="long enough"), zoneinfo)
    assert plan.passphrase == "long enough"


def test_partition_path() -> None:
    assert gi.partition_path("/dev/sda", 2) == "/dev/sda2"
    assert gi.partition_path("/dev/vda", 1) == "/dev/vda1"
    assert gi.partition_path("/dev/nvme0n1", 2) == "/dev/nvme0n1p2"
    assert gi.partition_path("/dev/mmcblk0", 2) == "/dev/mmcblk0p2"


def test_list_disks_filters() -> None:
    lsblk = {
        "blockdevices": [
            {
                "path": "/dev/nvme0n1",
                "size": 512 * GIB,
                "model": "Fast SSD ",
                "type": "disk",
                "tran": "nvme",
                "rm": False,
                "ro": False,
                "log-sec": 512,
            },
            {
                "path": "/dev/sda",
                "size": 16 * GIB,
                "model": "Stick",
                "type": "disk",
                "tran": "usb",
                "rm": True,
                "ro": False,
                "log-sec": 512,
            },
            {
                "path": "/dev/sdb",
                "size": 64 * GIB,
                "model": "Boot",
                "type": "disk",
                "tran": "usb",
                "rm": True,
                "ro": False,
                "log-sec": 512,
            },
            {"path": "/dev/sr0", "size": 2 * GIB, "type": "rom", "ro": True},
            {"path": "/dev/loop0", "size": 2 * GIB, "type": "loop"},
            {"path": "/dev/zram0", "size": 4 * GIB, "type": "disk"},
        ]
    }
    disks = gi.list_disks(json.dumps(lsblk), exclude={"/dev/sdb"})
    assert [d["path"] for d in disks] == ["/dev/nvme0n1", "/dev/sda"]
    assert disks[0]["model"] == "Fast SSD"
    assert disks[0]["big_enough"] and not disks[1]["big_enough"]


def config_for(zoneinfo: Path, **over) -> tuple[dict, dict]:
    plan = gi.parse_plan(plan_data(**over), zoneinfo)
    disk = {"size": 100 * GIB, "sector_size": 512}
    return gi.archinstall_config(plan, disk, "file:///srv/glassfort/repo/x86_64")


def test_config_layout(zoneinfo: Path) -> None:
    config, creds = config_for(zoneinfo)
    disk = config["disk_config"]
    (mod,) = disk["device_modifications"]
    assert mod["device"] == "/dev/nvme0n1" and mod["wipe"] is True
    esp, system = mod["partitions"]
    assert esp["size"]["value"] == 4096 and esp["mountpoint"] == "/boot"
    assert esp["fs_type"] == "fat32" and "esp" in esp["flags"]
    assert system["start"]["value"] == 4097
    assert system["start"]["value"] + system["size"]["value"] < 100 * 1024
    assert system["fs_type"] == "btrfs"
    assert {(v["name"], v["mountpoint"]) for v in system["btrfs"]} == set(gi.SUBVOLUMES)
    assert system["mount_options"] == ["compress=zstd:1", "noatime"]
    assert disk["disk_encryption"]["partitions"] == [system["obj_id"]]
    assert disk["btrfs_options"] == {"snapshot_config": None}

    assert config["bootloader_config"] == {"bootloader": "Limine", "uki": False, "removable": True}
    assert config["kernels"] == ["linux", "linux-lts"]
    assert "glassfort-desktop" in config["packages"]
    assert config["swap"] == {"enabled": False}
    assert config["locale_config"]["sys_lang"] == "de_DE.UTF-8"
    servers = [s["url"] for s in config["mirror_config"]["custom_servers"]]
    assert servers[0] == "https://geo.mirror.pkgbuild.com/$repo/os/$arch"
    (repo,) = config["mirror_config"]["custom_repositories"]
    assert repo["name"] == "glassfort" and repo["url"].startswith("file:///")
    assert (repo["sign_check"], repo["sign_option"]) == ("Optional", "TrustAll")

    # Secrets only in the credentials, never in the config.
    dumped = json.dumps(config)
    assert "correct horse" not in dumped
    assert creds["users"][0] == {"username": "jan", "!password": "correct horse", "sudo": True}
    assert creds["encryption_password"] == "correct horse"


def test_config_without_encryption(zoneinfo: Path) -> None:
    config, creds = config_for(zoneinfo, encrypt=False)
    assert "disk_encryption" not in config["disk_config"]
    assert "encryption_password" not in creds


def test_config_disk_too_small(zoneinfo: Path) -> None:
    plan = gi.parse_plan(plan_data(), zoneinfo)
    with pytest.raises(gi.PlanError, match="too small"):
        gi.archinstall_config(plan, {"size": 30 * GIB, "sector_size": 512}, "file:///x")


PACMAN_CONF = """[options]
HoldPkg = pacman glibc

[core]
Include = /etc/pacman.d/mirrorlist

[extra]
Include = /etc/pacman.d/mirrorlist


[glassfort]
SigLevel = Optional TrustAll
Server = file:///srv/glassfort/repo/x86_64
"""


def test_target_pacman_conf() -> None:
    out = gi.target_pacman_conf(PACMAN_CONF)
    assert "file://" not in out and "TrustAll" not in out
    assert out.count("[glassfort]") == 1
    assert out.index("[glassfort]") < out.index("[core]")
    assert "[glassfort]\nInclude = /etc/pacman.d/glassfort-mirrorlist\n\n[core]" in out
    assert out.rstrip().endswith("Include = /etc/pacman.d/mirrorlist")
    # Idempotent.
    assert gi.target_pacman_conf(out) == out


def test_look() -> None:
    assert gi.look_kdeglobals("auto") is None
    assert "org.glassfort.dark.desktop" in gi.look_kdeglobals("dark")
    assert "AutomaticLookAndFeel=false" in gi.look_kdeglobals("light")


def test_cli_config(zoneinfo: Path, monkeypatch, capsys) -> None:
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(plan_data(timezone="UTC"))))
    monkeypatch.setattr(gi, "parse_plan", lambda d: gi.Plan(**d))
    assert gi.main(["config", "--disk-size", str(64 * GIB)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["hostname"] == "glassfort"


def test_cli_bad_plan(monkeypatch, capsys) -> None:
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO('{"locale": "x"}'))
    assert gi.main(["install"]) == 2
    event = json.loads(capsys.readouterr().out)
    assert event["event"] == "error" and event["reason"] == "plan"


FSTAB = """# /dev/mapper/root
UUID=abc\t/\tbtrfs\trw,noatime,compress=zstd:1,space_cache=v2,subvolid=256,subvol=/@\t0 0
UUID=abc\t/home     \tbtrfs     \trw,noatime,compress=zstd:1,space_cache=v2,subvol=/@home\t0 0
UUID=E1\t/boot     \tvfat      \trw,relatime\t0 2
"""


def test_fstab_with_snapshots() -> None:
    out = gi.fstab_with_snapshots(FSTAB)
    line = out.splitlines()[-1].split("\t")
    assert line[0] == "UUID=abc" and line[1] == "/.snapshots"
    assert line[3] == "rw,noatime,compress=zstd:1,space_cache=v2,subvol=/@snapshots"
    # Idempotent; no root entry -> unchanged.
    assert gi.fstab_with_snapshots(out) == out
    assert gi.fstab_with_snapshots("UUID=x /home btrfs rw 0 0\n") == "UUID=x /home btrfs rw 0 0\n"


def test_efi_flag(tmp_path: Path) -> None:
    var = tmp_path / f"SetupMode-{gi.EFI_GLOBAL}"
    var.write_bytes(b"\x06\x00\x00\x00\x01")
    assert gi.efi_flag("SetupMode", tmp_path)
    var.write_bytes(b"\x06\x00\x00\x00\x00")
    assert not gi.efi_flag("SetupMode", tmp_path)
    assert not gi.efi_flag("SecureBoot", tmp_path)  # missing


def test_setup_secure_boot(tmp_path: Path, monkeypatch) -> None:
    efivars, root = tmp_path / "efivars", tmp_path / "root"
    root.mkdir()
    monkeypatch.setattr(gi, "EFIVARS", efivars)
    calls: list[list[str]] = []
    monkeypatch.setattr(gi.subprocess, "run", lambda argv, **kw: calls.append(argv))

    assert gi.setup_secure_boot(root, None) == "no-uefi"
    efivars.mkdir()
    assert gi.setup_secure_boot(root, None) == "setup-mode-off"
    assert calls == []

    (efivars / f"SetupMode-{gi.EFI_GLOBAL}").write_bytes(b"\x06\x00\x00\x00\x01")
    assert gi.setup_secure_boot(root, None) == "enrolled"
    assert calls == [["arch-chroot", str(root), "glassfort-secureboot-enable"]]


def test_systemd_hooks() -> None:
    conf = (
        "MODULES=()\n"
        "HOOKS=(base udev plymouth autodetect microcode modconf kms keyboard keymap consolefont"
        " block encrypt filesystems btrfs-overlayfs fsck)\n"
        "#HOOKS=(base udev)\n"
    )
    out = gi.systemd_hooks(conf)
    assert (
        "HOOKS=(base systemd plymouth autodetect microcode modconf kms keyboard sd-vconsole"
        " block sd-encrypt filesystems sd-btrfs-overlayfs fsck)\n"
    ) in out
    assert "#HOOKS=(base udev)" in out
    assert gi.systemd_hooks(out) == out


def test_systemd_cmdline() -> None:
    old = (
        "cryptdevice=PARTUUID=44ea:root root=/dev/mapper/root rootflags=subvol=@ rw"
        " lsm=landlock,apparmor quiet splash"
    )
    new = gi.systemd_cmdline(old, "1234-uuid")
    assert new == (
        "rd.luks.name=1234-uuid=root root=/dev/mapper/root rootflags=subvol=@ rw"
        " lsm=landlock,apparmor quiet splash"
    )
    assert gi.systemd_cmdline(new, "1234-uuid") == new


def test_tpm_needs_encryption(zoneinfo: Path) -> None:
    assert gi.parse_plan(plan_data(tpm=True), zoneinfo).tpm
    with pytest.raises(gi.PlanError, match="TPM"):
        gi.parse_plan(plan_data(tpm=True, encrypt=False), zoneinfo)


def test_tpm_available(tmp_path: Path) -> None:
    tpm, efivars = tmp_path / "tpm0", tmp_path / "efivars"
    efivars.mkdir()
    assert not gi.tpm_available(tpm, efivars)  # no TPM
    tpm.mkdir()
    (tpm / "tpm_version_major").write_text("2\n")
    assert not gi.tpm_available(tpm, efivars)  # not in setup mode
    (efivars / f"SetupMode-{gi.EFI_GLOBAL}").write_bytes(b"\x06\x00\x00\x00\x01")
    assert gi.tpm_available(tpm, efivars)
    (tpm / "tpm_version_major").write_text("1\n")
    assert not gi.tpm_available(tpm, efivars)  # TPM 1.2


def test_prepare_tpm_unlock(zoneinfo: Path, tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple[list[str], bytes]] = []
    monkeypatch.setattr(
        gi.subprocess, "run", lambda argv, **kw: calls.append((argv, kw.get("input")))
    )
    plan = gi.parse_plan(plan_data(tpm=True), zoneinfo)
    sys_part = "/dev/nvme0n1p2"
    no_tpm = gi.parse_plan(plan_data(), zoneinfo)
    assert gi.prepare_tpm_unlock(no_tpm, sys_part, tmp_path, "enrolled") == ""
    assert gi.prepare_tpm_unlock(plan, sys_part, tmp_path, "setup-mode-off") == "no-secure-boot"
    assert calls == []

    assert gi.prepare_tpm_unlock(plan, sys_part, tmp_path, "enrolled") == "pending"
    key = tmp_path / gi.TPM_ENROLL_KEY
    assert key.stat().st_mode & 0o777 == 0o600
    assert len(key.read_bytes()) == 64
    ((argv, given),) = calls
    assert argv == ["cryptsetup", "luksAddKey", "--key-file=-", sys_part, str(key)]
    assert given == plan.passphrase.encode()


def test_signed_repository_requires_signatures(zoneinfo: Path, tmp_path: Path) -> None:
    plan = gi.parse_plan(plan_data(), zoneinfo)
    disk = {"size": 100 * GIB, "sector_size": 512}
    config, _ = gi.archinstall_config(plan, disk, "file:///x", signed=True)
    (repo,) = config["mirror_config"]["custom_repositories"]
    assert (repo["sign_check"], repo["sign_option"]) == ("Required", "TrustedOnly")

    assert not gi.repo_signed(tmp_path)
    (tmp_path / "glassfort.db.sig").write_bytes(b"sig")
    assert gi.repo_signed(tmp_path)


# --- Windows next to Glassfort (D-53) ---------------------------------------------

MIB, GIB = 1024**2, 1024**3
DISK_SIZE = 256 * GIB
# C: fills the disk up to the recovery partition and the GPT backup header.
C_FULL = DISK_SIZE - 117 * MIB - 750 * MIB - 2 * MIB


def lsblk_windows(c_size: int = C_FULL, c_fstype: str = "ntfs", gap: int = 0) -> str:
    """A typical Windows 11 disk: EFI 100 MiB, MSR 16 MiB, C:, recovery 750 MiB
    at the end; `gap` bytes free between C: and the recovery partition."""
    sec = 512
    esp_start, msr_start = MIB, 101 * MIB
    c_start = 117 * MIB
    rec_start = c_start + c_size + gap
    parts = [
        (1, esp_start, 100 * MIB, "vfat", gi.ESP_GUID),
        (2, msr_start, 16 * MIB, None, "e3c9e316-0b5c-4db8-817d-f92df00215ae"),
        (3, c_start, c_size, c_fstype, gi.BASIC_DATA_GUID),
        (4, rec_start, 750 * MIB, "ntfs", "de94bba4-06d1-4d40-a16a-bfd50179d6ac"),
    ]
    children = [
        {
            "path": f"/dev/nvme0n1p{n}",
            "type": "part",
            "partn": n,
            "start": start // sec,
            "size": size,
            "fstype": fs,
            "parttype": ptype.upper(),
        }
        for n, start, size, fs, ptype in parts
    ]
    disk = {"path": "/dev/nvme0n1", "type": "disk", "size": DISK_SIZE, "children": children}
    return json.dumps({"blockdevices": [disk]})


NTFSRESIZE_OK = """ntfsresize v2022.10.3 (libntfs-3g)
Device name        : /dev/nvme0n1p3
NTFS volume version: 3.1
Cluster size       : 4096 bytes
Current volume size: 210453397504 bytes (210454 MB)
Checking filesystem consistency ...
Space in use       : 30113 MB (14.3%)
Collecting resizing constraints ...
You might resize at 30112874496 bytes or 30113 MB (freeing 180341 MB).
Please make a test run using both the -n and -s options before real resizing!
"""
NTFSRESIZE_HIBERNATED = """ntfsresize v2022.10.3 (libntfs-3g)
The NTFS partition is hibernated. Windows must be resumed and turned off
properly, so resizing could be done safely.
"""
NTFSRESIZE_DIRTY = """ntfsresize v2022.10.3 (libntfs-3g)
Volume is scheduled for check.
Run chkdsk /f and please try again, or see option -f.
"""


def test_disk_partitions_in_bytes() -> None:
    parts = gi.disk_partitions("/dev/nvme0n1", lsblk_windows())
    assert [p["number"] for p in parts] == [1, 2, 3, 4]
    assert parts[0]["start"] == MIB and parts[0]["parttype"] == gi.ESP_GUID
    assert parts[2]["fstype"] == "ntfs" and parts[2]["start"] == 117 * MIB


def test_free_regions() -> None:
    full = gi.disk_partitions("/dev/nvme0n1", lsblk_windows())
    # Only the sub-MiB rest before the GPT backup header: nothing usable.
    assert all(size < GIB for _, size in gi.free_regions(full, DISK_SIZE))
    gapped = gi.disk_partitions("/dev/nvme0n1", lsblk_windows(c_size=150 * GIB, gap=100 * GIB))
    (start, size), *_ = gi.free_regions(gapped, DISK_SIZE)
    assert start == 117 * MIB + 150 * GIB and size == 100 * GIB


def test_parse_ntfsresize_info() -> None:
    assert gi.parse_ntfsresize_info(NTFSRESIZE_OK) == {"state": "ok", "min_size": 30112874496}
    assert gi.parse_ntfsresize_info(NTFSRESIZE_HIBERNATED)["state"] == "hibernated"
    assert gi.parse_ntfsresize_info(NTFSRESIZE_DIRTY)["state"] == "dirty"
    assert gi.parse_ntfsresize_info("ERROR(2): failed to open")["state"] == "error"


def option(c_size=C_FULL, c_fstype="ntfs", gap=0, ntfs=None, esps=("/dev/nvme0n1p1",)):
    parts = gi.disk_partitions("/dev/nvme0n1", lsblk_windows(c_size, c_fstype, gap))
    return gi.windows_option(parts, DISK_SIZE, list(esps), ntfs)


def test_windows_option_shrink() -> None:
    opt = option(ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_OK))
    assert opt["system"] == "/dev/nvme0n1p3" and opt["esp"] == "/dev/nvme0n1p1"
    assert opt["state"] == "ok" and opt["fits"] and not opt["bitlocker"]
    # 28 GiB in use + 10 GiB headroom, rounded up to whole GiB.
    assert opt["windows_min"] == 39 * GIB
    # Glassfort needs 40 GiB behind Windows (the recovery partition follows).
    assert opt["windows_max"] == C_FULL // MIB * MIB - gi.MIN_DISK_GIB * GIB


def test_windows_option_free_space_needs_no_shrinking() -> None:
    opt = option(c_size=150 * GIB, gap=100 * GIB, ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_OK))
    assert opt["fits"] and opt["windows_min"] == opt["windows_max"] == 150 * GIB
    assert opt["free"] == opt["after"] == 100 * GIB


def test_windows_option_blocked_states() -> None:
    hib = option(ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_HIBERNATED))
    assert hib["state"] == "hibernated" and not hib["fits"]
    bl = option(c_fstype="BitLocker")
    assert bl["bitlocker"] and bl["state"] == "bitlocker" and not bl["fits"]
    # BitLocker with enough free space: no shrinking, the warning stays.
    bl_free = option(c_size=150 * GIB, c_fstype="BitLocker", gap=100 * GIB)
    assert bl_free["fits"] and bl_free["windows_min"] == bl_free["windows_max"] == 150 * GIB


def test_windows_option_needs_boot_manager() -> None:
    assert option(esps=()) is None


def test_plan_windows_size(zoneinfo: Path) -> None:
    assert gi.parse_plan(plan_data(), zoneinfo).windows_size is None
    assert gi.parse_plan(plan_data(windows_size=100 * GIB), zoneinfo).windows_size == 100 * GIB
    for bad in (0, -1, "100", 1.5, True):
        with pytest.raises(gi.PlanError):
            gi.parse_plan(plan_data(windows_size=bad), zoneinfo)


def test_check_windows_size() -> None:
    opt = option(ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_OK))
    assert gi.check_windows_size(opt, 100 * GIB) is True
    with pytest.raises(gi.PlanError, match="range"):
        gi.check_windows_size(opt, 20 * GIB)  # below what Windows uses
    with pytest.raises(gi.PlanError, match="range"):
        gi.check_windows_size(opt, opt["windows_max"] + GIB)
    with pytest.raises(gi.PlanError, match="no Windows"):
        gi.check_windows_size(None, 100 * GIB)
    hib = option(ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_HIBERNATED))
    with pytest.raises(gi.PlanError, match="not enough space"):
        gi.check_windows_size(hib, 100 * GIB)
    # Free space next to a hibernated Windows: allowed without shrinking.
    hib_free = option(
        c_size=150 * GIB, gap=100 * GIB, ntfs=gi.parse_ntfsresize_info(NTFSRESIZE_HIBERNATED)
    )
    assert gi.check_windows_size(hib_free, 150 * GIB) is False


def test_archinstall_config_next_to_windows(zoneinfo: Path) -> None:
    plan = gi.parse_plan(plan_data(windows_size=150 * GIB), zoneinfo)
    disk = {"path": "/dev/nvme0n1", "size": DISK_SIZE, "sector_size": 512}
    start = 117 * MIB + 150 * GIB
    config, _ = gi.archinstall_config(plan, disk, "file:///repo", region=(start, 100 * GIB))
    dc = config["disk_config"]
    assert dc["config_type"] == "manual_partitioning"
    (mod,) = dc["device_modifications"]
    assert mod["wipe"] is False
    boot, system = mod["partitions"]
    assert boot["status"] == system["status"] == "create"
    assert boot["start"]["value"] == start // MIB and boot["flags"] == ["boot", "esp"]
    assert system["start"]["value"] == start // MIB + gi.ESP_MIB
    assert system["size"]["value"] == 100 * 1024 - gi.ESP_MIB
    with pytest.raises(gi.PlanError, match="too small"):
        gi.archinstall_config(plan, disk, "file:///repo", region=(start, 30 * GIB))
    erase, _ = gi.archinstall_config(gi.parse_plan(plan_data(), zoneinfo), disk, "file:///repo")
    assert erase["disk_config"]["device_modifications"][0]["wipe"] is True


def test_find_targets(zoneinfo: Path) -> None:
    erase = gi.parse_plan(plan_data(), zoneinfo)
    assert gi.find_targets(erase, None) == gi.Targets("/dev/nvme0n1p1", "/dev/nvme0n1p2")
    plan = gi.parse_plan(plan_data(windows_size=150 * GIB), zoneinfo)
    start = 117 * MIB + 150 * GIB
    parts = gi.disk_partitions("/dev/nvme0n1", lsblk_windows(c_size=150 * GIB, gap=100 * GIB))
    parts += [
        {"path": "/dev/nvme0n1p5", "start": start, "size": gi.ESP_MIB * MIB},
        {"path": "/dev/nvme0n1p6", "start": start + gi.ESP_MIB * MIB, "size": 90 * GIB},
    ]
    targets = gi.find_targets(plan, (start, 100 * GIB), parts)
    assert targets == gi.Targets("/dev/nvme0n1p5", "/dev/nvme0n1p6")
    with pytest.raises(RuntimeError):
        gi.find_targets(plan, (start + MIB, 100 * GIB), parts)


def test_finish_next_to_windows(tmp_path: Path, monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(gi.subprocess, "run", lambda argv, **kw: calls.append(argv))
    (tmp_path / "etc").mkdir()
    gi.finish_next_to_windows({"esp": "/dev/nvme0n1p1"}, tmp_path, None)
    assert (tmp_path / "etc/adjtime").read_text().splitlines()[2] == "LOCAL"
    mount, entry, umount = calls
    assert mount == [
        "mount",
        "-o",
        "ro",
        "/dev/nvme0n1p1",
        str(tmp_path / "mnt/glassfort-windows-esp"),
    ]
    assert entry[2:5] == ["limine-entry-tool", "--add-efi", "Windows"]
    assert entry[5] == "/mnt/glassfort-windows-esp/EFI/Microsoft/Boot/bootmgfw.efi"
    assert umount[0] == "umount"
    assert not (tmp_path / "mnt/glassfort-windows-esp").exists()


def test_add_firmware_entry(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(gi.subprocess, "run", lambda argv, **kw: calls.append(argv))
    monkeypatch.setattr(
        gi, "disk_partitions", lambda disk: [{"path": "/dev/nvme0n1p5", "number": 5}]
    )
    gi.add_firmware_entry("/dev/nvme0n1", "/dev/nvme0n1p5", None)
    ((argv),) = calls
    assert argv[:6] == ["efibootmgr", "--create", "--disk", "/dev/nvme0n1", "--part", "5"]
    assert argv[-1] == "\\EFI\\BOOT\\BOOTX64.EFI"


def test_detect_windows_without_ntfsresize(monkeypatch) -> None:
    lsblk = lsblk_windows()

    def run(argv, **kw):
        if argv[0] == "lsblk":
            return subprocess.CompletedProcess(argv, 0, stdout=lsblk)
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr(gi.subprocess, "run", run)
    monkeypatch.setattr(gi, "esp_has_bootmgr", lambda part: part == "/dev/nvme0n1p1")
    opt = gi.detect_windows({"path": "/dev/nvme0n1", "size": DISK_SIZE})
    assert opt["state"] == "error" and not opt["fits"]
