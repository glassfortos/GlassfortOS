#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Glassfort installer backend.

Runs as root on the live medium. The installer UI (glassfort-installer)
collects a *plan* (language, keyboard, disk, user, look) and pipes it as
JSON into ``glassfort-install install``. This module

1. validates the plan,
2. turns it into an archinstall configuration (the layout from
   docs/02-system.md: 4 GiB ESP at /boot, LUKS2 -> Btrfs with Glassfort's
   subvolumes, Limine, linux + linux-lts, glassfort-desktop from the
   [glassfort] repository on the medium) and runs archinstall with it,
3. finishes the installed system: [glassfort] repository, the live
   session's Wi-Fi connections, light/dark look, no copy-on-write for the VM
   subvolume, and a LUKS recovery key that the UI shows once.

Progress goes to stdout as JSON lines (``{"event": ...}``) so the UI can
show it; archinstall's own output goes to the log file. We do not write
partitioning logic ourselves (D-12): archinstall does all of it.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

# --- Constants -------------------------------------------------------------------

ESP_MIB = 4096  # docs/02-system.md: snapshot entries need kernels on the ESP
MIN_DISK_GIB = 40
MOUNT_OPTIONS = ["compress=zstd:1", "noatime"]
SUBVOLUMES = [  # docs/02-system.md
    ("@", "/"),
    ("@home", "/home"),
    ("@var_log", "/var/log"),
    ("@var_cache_pacman_pkg", "/var/cache/pacman/pkg"),
    ("@snapshots", "/.snapshots"),
    ("@vm", "/var/lib/glassfort/vm"),
]
KERNELS = ["linux", "linux-lts"]
ARCH_MIRRORS = [
    "https://geo.mirror.pkgbuild.com/$repo/os/$arch",
    "https://mirror.rackspace.com/archlinux/$repo/os/$arch",
]
PACKAGES = ["glassfort-desktop", "linux-headers", "linux-lts-headers"]
# The [glassfort] repository baked into the medium (scripts/build-iso). The
# same path is the server in glassfort-mirrorlist, so the installed system
# gets a copy at the same place until the repository is hosted (D-33).
REPO_DIR = Path("/srv/glassfort/repo/x86_64")
LOOKS = {
    "auto": None,
    "light": "org.glassfort.desktop",
    "dark": "org.glassfort.dark.desktop",
}
TARGET = Path("/mnt/glassfort-target")
LOG = Path("/var/log/glassfort-install.log")

USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
HOSTNAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
LOCALE_RE = re.compile(r"^[a-z]{2,3}_[A-Z]{2}(@[a-z]+)?$")
KEYBOARD_RE = re.compile(r"^[a-z]{2,8}[0-9]?(_[A-Z]{2})?(-[a-z0-9]+)*$")
DISK_RE = re.compile(r"^/dev/(sd[a-z]+|vd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)$")


class PlanError(ValueError):
    """The plan from the UI is invalid."""


# --- Plan ------------------------------------------------------------------------


@dataclass(frozen=True)
class Plan:
    locale: str  # e.g. de_DE (UTF-8 is implied)
    keyboard: str  # console keymap, e.g. de-latin1 or us
    timezone: str  # e.g. Europe/Berlin
    disk: str  # e.g. /dev/nvme0n1 (erased completely)
    username: str
    full_name: str
    password: str
    encrypt: bool = True
    disk_passphrase: str | None = None  # None: same as the user password
    hostname: str = "glassfort"
    look: str = "auto"
    tpm: bool = False  # unlock with the TPM (needs encryption and Secure Boot)
    # Install next to Windows (D-53): the size in bytes Windows keeps (its
    # current size: no shrinking). None erases the whole disk.
    windows_size: int | None = None

    @property
    def passphrase(self) -> str:
        return self.disk_passphrase or self.password


def parse_plan(data: dict, zoneinfo: Path = Path("/usr/share/zoneinfo")) -> Plan:
    """Validate the UI's plan. Raises PlanError with a short reason."""
    known = set(Plan.__dataclass_fields__)
    unknown = set(data) - known
    if unknown:
        raise PlanError(f"unknown fields: {', '.join(sorted(unknown))}")
    try:
        plan = Plan(**data)
    except TypeError as err:
        raise PlanError(str(err)) from None

    if not LOCALE_RE.match(plan.locale):
        raise PlanError("invalid locale")
    if not KEYBOARD_RE.match(plan.keyboard):
        raise PlanError("invalid keyboard layout")
    tz = plan.timezone
    if ".." in tz or tz.startswith("/") or not (zoneinfo / tz).is_file():
        raise PlanError("unknown time zone")
    if not DISK_RE.match(plan.disk):
        raise PlanError("invalid disk")
    if not USERNAME_RE.match(plan.username) or plan.username == "root":
        raise PlanError("invalid user name")
    if any(c in plan.full_name for c in ":\n\r"):
        raise PlanError("invalid full name")
    if not plan.password:
        raise PlanError("empty password")
    if plan.disk_passphrase is not None and len(plan.disk_passphrase) < 8:
        raise PlanError("disk passphrase too short")
    if not HOSTNAME_RE.match(plan.hostname):
        raise PlanError("invalid host name")
    if plan.look not in LOOKS:
        raise PlanError("invalid look")
    if plan.tpm and not plan.encrypt:
        raise PlanError("TPM unlock needs encryption")
    ws = plan.windows_size
    if ws is not None and (type(ws) is not int or ws <= 0):
        raise PlanError("invalid Windows size")
    return plan


# --- Disks -----------------------------------------------------------------------


def live_medium_disks() -> set[str]:
    """Disks holding the live medium (never offered as a target)."""
    out = set()
    for mnt in ("/run/archiso/bootmnt", "/run/archiso/img_dev"):
        src = subprocess.run(
            ["findmnt", "-no", "SOURCE", mnt], check=False, capture_output=True, text=True
        ).stdout.strip()
        if src:
            parent = subprocess.run(
                ["lsblk", "-no", "PKNAME", src], check=False, capture_output=True, text=True
            ).stdout.strip()
            out.add(f"/dev/{parent}" if parent else src)
    return out


def list_disks(
    lsblk_json: str | None = None, exclude: set[str] | None = None, windows: bool = False
) -> list[dict]:
    """Disks the user may install to: whole, writable, big enough. With
    windows, each disk also says whether Glassfort can go next to a Windows
    on it (detect_windows, needs root)."""
    if lsblk_json is None:
        lsblk_json = subprocess.run(
            ["lsblk", "-J", "-b", "-d", "-o", "PATH,SIZE,MODEL,TYPE,TRAN,RM,RO,LOG-SEC"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    if exclude is None:
        exclude = live_medium_disks()
    disks = []
    for dev in json.loads(lsblk_json).get("blockdevices", []):
        path = dev.get("path") or ""
        if dev.get("type") != "disk" or dev.get("ro") or not DISK_RE.match(path):
            continue
        if path in exclude:
            continue
        size = int(dev.get("size") or 0)
        disks.append(
            {
                "path": path,
                "size": size,
                "model": (dev.get("model") or "").strip(),
                "transport": dev.get("tran") or "",
                "removable": bool(dev.get("rm")),
                "sector_size": int(dev.get("log-sec") or 512),
                "big_enough": size >= MIN_DISK_GIB * 1024**3,
            }
        )
    if windows:
        for disk in disks:
            disk["windows"] = detect_windows(disk)
    return disks


# --- Windows next to Glassfort (dual boot, D-53) ---------------------------------

MIB = 1024**2
GIB = 1024**3
ESP_GUID = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
BASIC_DATA_GUID = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
WINDOWS_BOOTMGR = "EFI/Microsoft/Boot/bootmgfw.efi"
# Room Windows keeps above the smallest size ntfsresize allows, for its
# updates and the user's files.
WINDOWS_HEADROOM_GIB = 10
# GPT keeps a backup header in the last sectors; leave the last MiB free.
GPT_TAIL = MIB


def disk_partitions(disk: str, lsblk_json: str | None = None) -> list[dict]:
    """The partitions of a disk, in bytes, sorted by start."""
    if lsblk_json is None:
        lsblk_json = subprocess.run(
            ["lsblk", "-J", "-b", "-o", "PATH,TYPE,PARTN,START,SIZE,FSTYPE,PARTTYPE", disk],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    parts = []

    def walk(devs: list[dict]) -> None:
        for dev in devs:
            if dev.get("type") == "part":
                parts.append(
                    {
                        "path": dev["path"],
                        "number": int(dev.get("partn") or 0),
                        # lsblk's START counts 512-byte sectors (sysfs).
                        "start": int(dev.get("start") or 0) * 512,
                        "size": int(dev.get("size") or 0),
                        "fstype": dev.get("fstype") or "",
                        "parttype": (dev.get("parttype") or "").lower(),
                    }
                )
            walk(dev.get("children") or [])

    walk(json.loads(lsblk_json).get("blockdevices", []))
    return sorted(parts, key=lambda p: p["start"])


def free_regions(parts: list[dict], disk_size: int) -> list[tuple[int, int]]:
    """Unpartitioned (start, size) regions in bytes, aligned to whole MiB."""
    regions = []
    pos = MIB  # the GPT and alignment before the first partition
    for part in [*parts, {"start": disk_size - GPT_TAIL, "size": 0}]:
        start = -(-pos // MIB) * MIB
        end = part["start"] // MIB * MIB
        if end - start >= MIB:
            regions.append((start, end - start))
        pos = max(pos, part["start"] + part["size"])
    return regions


def parse_ntfsresize_info(output: str) -> dict:
    """State of an NTFS volume from `ntfsresize --info`: ok (with the smallest
    size in bytes), hibernated (hibernation or Fast Startup), dirty (Windows
    marked it for a disk check) or error."""
    low = output.lower()
    if "hibernat" in low:
        return {"state": "hibernated", "min_size": None}
    if "scheduled for check" in low or "inconsistent" in low or "chkdsk" in low:
        return {"state": "dirty", "min_size": None}
    m = re.search(r"You might resize at (\d+) bytes", output)
    if m:
        return {"state": "ok", "min_size": int(m.group(1))}
    return {"state": "error", "min_size": None}


def windows_option(
    parts: list[dict], disk_size: int, bootmgr_esps: list[str], ntfs: dict | None
) -> dict | None:
    """What "Install next to Windows" can do on this disk, or None without a
    Windows Boot Manager. ntfs is parse_ntfsresize_info() of the Windows
    partition (None for BitLocker). Sizes in bytes:
    - windows_min/windows_max: the range the slider may give Windows;
      windows_max = the current size means no shrinking (free space)
    - state: ok, hibernated, dirty, bitlocker or error; anything but ok
      blocks shrinking (D-53), free space can still be used
    - fits: Glassfort gets at least MIN_DISK_GIB somewhere"""
    if not bootmgr_esps:
        return None
    candidates = [
        p
        for p in parts
        if p["parttype"] == BASIC_DATA_GUID and p["fstype"].lower() in ("ntfs", "bitlocker")
    ]
    if not candidates:
        return None
    system = max(candidates, key=lambda p: p["size"])
    need = MIN_DISK_GIB * GIB
    end = system["start"] + system["size"]
    regions = free_regions(parts, disk_size)
    after = next((size for start, size in regions if start - end < MIB and start >= end), 0)
    largest_free = max((size for _, size in regions), default=0)

    if system["fstype"].lower() == "bitlocker":
        state, min_size = "bitlocker", None
    else:
        state = (ntfs or {}).get("state", "error")
        min_size = (ntfs or {}).get("min_size")

    size = system["size"] // MIB * MIB
    if largest_free >= need:
        # Enough free space: Glassfort goes there (the installer always uses
        # the largest free region), Windows stays as it is.
        windows_min = size
    elif state == "ok" and min_size:
        windows_min = -(-(min_size + WINDOWS_HEADROOM_GIB * GIB) // GIB) * GIB
        windows_min = min(windows_min, size)
    else:
        windows_min = size  # no shrinking
    # Shrinking frees space right behind Windows; with the free region there
    # Glassfort needs `need` in total.
    windows_max = min(size, size + after - need)
    if largest_free >= need:
        windows_max = size  # enough free space without shrinking
    fits = windows_max >= windows_min
    return {
        "esp": bootmgr_esps[0],
        "system": system["path"],
        "system_size": system["size"],
        "state": state,
        "bitlocker": state == "bitlocker",
        "windows_min": windows_min,
        "windows_max": max(windows_max, windows_min) if fits else windows_min,
        "free": largest_free,
        # free space right behind Windows, which grows when it shrinks
        "after": after,
        "fits": fits,
    }


def esp_has_bootmgr(partition: str) -> bool:
    """Mount an EFI system partition read-only and look for the Windows Boot
    Manager."""
    with tempfile.TemporaryDirectory(prefix="glassfort-esp.") as mnt:
        r = subprocess.run(
            ["mount", "-o", "ro", partition, mnt], capture_output=True, text=True, check=False
        )
        if r.returncode != 0:
            return False
        try:
            # vfat looks names up without regard to case.
            return (Path(mnt) / WINDOWS_BOOTMGR).is_file()
        finally:
            subprocess.run(["umount", mnt], capture_output=True, check=False)


def detect_windows(disk: dict) -> dict | None:
    """Windows on this disk (windows_option), read without changing anything."""
    try:
        parts = disk_partitions(disk["path"])
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return None
    esps = [p["path"] for p in parts if p["parttype"] == ESP_GUID and esp_has_bootmgr(p["path"])]
    if not esps:
        return None
    ntfs = None
    candidates = [p for p in parts if p["parttype"] == BASIC_DATA_GUID and p["fstype"] == "ntfs"]
    if candidates:
        system = max(candidates, key=lambda p: p["size"])
        try:
            r = subprocess.run(
                ["ntfsresize", "--info", "--no-progress-bar", system["path"]],
                capture_output=True,
                text=True,
                check=False,
            )
            ntfs = parse_ntfsresize_info(r.stdout + r.stderr)
        except OSError:
            # Without ntfsresize Windows cannot be shrunk, but the disk list
            # must still work.
            ntfs = {"state": "error", "min_size": None}
    return windows_option(parts, disk["size"], esps, ntfs)


def check_windows_size(win: dict | None, size: int) -> bool:
    """Validate the size the user gave Windows. Returns True when the Windows
    partition must shrink. Raises PlanError when it cannot be done."""
    if win is None:
        raise PlanError("no Windows found on this disk")
    if not win["fits"]:
        raise PlanError("not enough space next to Windows")
    if not win["windows_min"] <= size <= win["windows_max"]:
        raise PlanError("Windows size out of range")
    shrink = size < win["system_size"] // MIB * MIB
    if shrink and win["state"] != "ok":
        raise PlanError(f"Windows cannot be shrunk ({win['state']})")
    return shrink


def shrink_windows(disk: dict, partition: str, size: int, log) -> None:
    """Shrink the Windows NTFS file system, then its partition, to size bytes
    (D-53). ntfsresize first tries without writing anything."""

    def run(argv: list[str], data: bytes | None = None) -> None:
        subprocess.run(argv, input=data, stdout=log, stderr=subprocess.STDOUT, check=True)

    run(["ntfsresize", "--no-action", "--size", str(size), partition])
    run(["ntfsresize", "--force", "--no-progress-bar", "--size", str(size), partition], b"y\n")
    part = next(p for p in disk_partitions(disk["path"]) if p["path"] == partition)
    sector = disk["sector_size"]
    # sfdisk: change only this partition, same start, new size (in sectors).
    run(
        ["sfdisk", "--no-reread", "-N", str(part["number"]), disk["path"]],
        f"{part['start'] // sector},{size // sector}\n".encode(),
    )
    run(["partx", "-u", disk["path"]])
    subprocess.run(["udevadm", "settle"], check=False)


def largest_free_region(disk: dict) -> tuple[int, int]:
    regions = free_regions(disk_partitions(disk["path"]), disk["size"])
    region = max(regions, key=lambda r: r[1], default=(0, 0))
    if region[1] < MIN_DISK_GIB * GIB:
        raise PlanError("not enough free space next to Windows")
    return region


@dataclass(frozen=True)
class Targets:
    """Glassfort's boot (EFI system) and system partitions."""

    boot: str
    system: str


def find_targets(plan: Plan, region: tuple[int, int] | None, parts: list[dict] | None = None):
    """The partitions archinstall created: 1 and 2 on an erased disk, next to
    Windows the ones at the start of the free region (numbers vary)."""
    if region is None:
        return Targets(partition_path(plan.disk, 1), partition_path(plan.disk, 2))
    if parts is None:
        parts = disk_partitions(plan.disk)
    by_start = {p["start"]: p["path"] for p in parts}
    try:
        return Targets(by_start[region[0]], by_start[region[0] + ESP_MIB * MIB])
    except KeyError:
        raise RuntimeError("the new partitions were not found") from None


# --- archinstall configuration ---------------------------------------------------


def _size(value: int, unit: str, sector: int) -> dict:
    return {"sector_size": {"unit": "B", "value": sector}, "unit": unit, "value": value}


def partition_path(disk: str, number: int) -> str:
    """/dev/sda + 2 -> /dev/sda2, /dev/nvme0n1 + 2 -> /dev/nvme0n1p2."""
    return f"{disk}p{number}" if disk[-1].isdigit() else f"{disk}{number}"


def archinstall_config(
    plan: Plan,
    disk: dict,
    repo_url: str,
    signed: bool = False,
    region: tuple[int, int] | None = None,
) -> tuple[dict, dict]:
    """Return archinstall's (config, credentials) for the plan. With signed,
    pacman requires the repository key's signatures (glassfort-keyring, D-26).
    region (start, size in bytes, whole MiB) is the free space next to
    Windows; without it the whole disk is erased."""
    sector = disk["sector_size"]
    if region is None:
        total_mib = disk["size"] // MIB
        # 1 MiB alignment at the start, 1 MiB left for the backup GPT at the end.
        start_mib = 1
        system_mib = total_mib - 1 - ESP_MIB - 1
    else:
        start_mib = region[0] // MIB
        system_mib = region[1] // MIB - ESP_MIB
    if system_mib < MIN_DISK_GIB * 1024 - ESP_MIB - 2:
        raise PlanError("disk too small")

    esp_id, sys_id = str(uuid.uuid4()), str(uuid.uuid4())
    partitions = [
        {
            "obj_id": esp_id,
            "status": "create",
            "type": "primary",
            "start": _size(start_mib, "MiB", sector),
            "size": _size(ESP_MIB, "MiB", sector),
            "fs_type": "fat32",
            "mountpoint": "/boot",
            "mount_options": [],
            "flags": ["boot", "esp"],
            "btrfs": [],
            "dev_path": None,
        },
        {
            "obj_id": sys_id,
            "status": "create",
            "type": "primary",
            "start": _size(start_mib + ESP_MIB, "MiB", sector),
            "size": _size(system_mib, "MiB", sector),
            "fs_type": "btrfs",
            "mountpoint": None,
            "mount_options": MOUNT_OPTIONS,
            "flags": [],
            "btrfs": [{"name": n, "mountpoint": m} for n, m in SUBVOLUMES],
            "dev_path": None,
        },
    ]
    disk_config: dict = {
        # Next to Windows only the new partitions are listed, without wiping:
        # archinstall leaves the others alone.
        "config_type": "default_layout" if region is None else "manual_partitioning",
        "device_modifications": [
            {"device": plan.disk, "wipe": region is None, "partitions": partitions}
        ],
        # Snapper is set up by glassfort-setup (glassfort-settings), not here.
        "btrfs_options": {"snapshot_config": None},
    }
    if plan.encrypt:
        disk_config["disk_encryption"] = {
            "encryption_type": "luks",
            "partitions": [sys_id],
            "lvm_volumes": [],
        }

    config = {
        "archinstall-language": "English",
        "audio_config": {"audio": "pipewire"},
        # Limine with the removable path (EFI/BOOT/BOOTX64.EFI), as
        # glassfort-settings expects (docs/02-system.md, D-08).
        "bootloader_config": {"bootloader": "Limine", "uki": False, "removable": True},
        "disk_config": disk_config,
        "hostname": plan.hostname,
        "kernels": KERNELS,
        "locale_config": {
            "kb_layout": plan.keyboard,
            "sys_enc": "UTF-8",
            "sys_lang": f"{plan.locale}.UTF-8",
        },
        "mirror_config": {
            # The live medium's mirror list is all commented out; Arch's
            # geo-routed mirror first (archinstall puts it at the top of the
            # live and the target mirror list).
            "custom_servers": [{"url": url} for url in ARCH_MIRRORS],
            "custom_repositories": [
                {
                    "name": "glassfort",
                    "url": repo_url,
                    # Signed in CI (D-26); a development medium built from
                    # unsigned packages is trusted as it is.
                    "sign_check": "Required" if signed else "Optional",
                    "sign_option": "TrustedOnly" if signed else "TrustAll",
                }
            ],
        },
        "network_config": {"type": "nm"},
        "ntp": True,
        "packages": PACKAGES,
        "profile_config": None,
        # zram comes from glassfort-settings.
        "swap": {"enabled": False},
        "timezone": plan.timezone,
    }
    creds = {
        "users": [{"username": plan.username, "!password": plan.password, "sudo": True}],
    }
    if plan.encrypt:
        creds["encryption_password"] = plan.passphrase
    return config, creds


# --- Finishing the installed system ----------------------------------------------


def target_pacman_conf(text: str) -> str:
    """Replace archinstall's [glassfort] section (appended at the end, with the
    medium's file:// URL) by the permanent one above [core]."""
    text = re.sub(r"\n*\[glassfort\]\n(?:(?!\[)[^\n]*\n?)*", "\n\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"
    section = "[glassfort]\nInclude = /etc/pacman.d/glassfort-mirrorlist\n\n"
    return re.sub(r"^\[core\]", section + "[core]", text, count=1, flags=re.MULTILINE)


def look_kdeglobals(look: str) -> str | None:
    package = LOOKS[look]
    if package is None:
        return None  # the system default switches by time of day
    return f"[KDE]\nLookAndFeelPackage={package}\nAutomaticLookAndFeel=false\n"


class Emitter:
    """Writes one JSON object per line to stdout (read by the UI)."""

    def __call__(self, event: str, **data) -> None:
        sys.stdout.write(json.dumps({"event": event, **data}) + "\n")
        sys.stdout.flush()


# Lines of archinstall's output that mark a stage (shown as progress).
STAGES = [
    ("Wiping partitions", "disk", 5),
    ("Creating partitions", "disk", 8),
    ("Starting installation", "base", 12),
    ("Installing packages", "base", 15),
    ("Installing Limine", "boot", 60),
    ("Installing additional packages", "desktop", 65),
    ("Setting timezone", "settings", 92),
    ("genfstab", "settings", 94),
]


def run_archinstall(config: dict, creds: dict, emit: Emitter, log) -> None:
    with tempfile.TemporaryDirectory(prefix="glassfort-install-") as tmp:
        os.chmod(tmp, 0o700)
        cfg, crd = Path(tmp, "config.json"), Path(tmp, "creds.json")
        cfg.write_text(json.dumps(config))
        fd = os.open(crd, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(creds, f)
        proc = subprocess.Popen(
            [
                "archinstall",
                "--config",
                str(cfg),
                "--creds",
                str(crd),
                "--mountpoint",
                str(TARGET),
                "--silent",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        last = 0
        for line in proc.stdout or ():
            log.write(line)
            for marker, stage, percent in STAGES:
                # Report each stage once, never going backwards.
                if marker in line and percent > last:
                    last = percent
                    emit("progress", stage=stage, percent=percent)
        if proc.wait() != 0:
            raise RuntimeError(f"archinstall failed (exit {proc.returncode})")


def _is_mounted(path: Path) -> bool:
    return subprocess.run(["mountpoint", "-q", str(path)], check=False).returncode == 0


def _close_crypt(partition: str) -> None:
    """Close every dm-crypt mapping on a partition (archinstall's or ours)."""
    out = subprocess.run(
        ["lsblk", "-nro", "NAME,TYPE", partition], capture_output=True, text=True, check=False
    ).stdout
    for line in out.splitlines():
        name, _, kind = line.partition(" ")
        if kind == "crypt":
            subprocess.run(["cryptsetup", "close", name], check=False)


@contextlib.contextmanager
def mounted_target(plan: Plan, targets: Targets):
    """The installed system, mounted at TARGET.

    archinstall leaves it mounted (and the LUKS container open) when it
    finishes; if it is not, open and mount it again. Afterwards everything is
    unmounted and closed.
    """
    system = targets.system
    TARGET.mkdir(parents=True, exist_ok=True)
    try:
        if not _is_mounted(TARGET):
            dev = system
            if plan.encrypt:
                subprocess.run(
                    ["cryptsetup", "open", "--key-file=-", system, "glassfort-finish"],
                    input=plan.passphrase.encode(),
                    check=True,
                )
                dev = "/dev/mapper/glassfort-finish"
            subprocess.run(["mount", "-o", "subvol=@", dev, str(TARGET)], check=True)
            for name, mnt in SUBVOLUMES[1:]:
                subprocess.run(
                    ["mount", "-o", f"subvol={name}", dev, str(TARGET) + mnt], check=True
                )
            subprocess.run(["mount", targets.boot, str(TARGET / "boot")], check=True)
        yield TARGET
    finally:
        subprocess.run(["umount", "-R", str(TARGET)], check=False)
        if plan.encrypt:
            _close_crypt(system)


def fstab_with_snapshots(text: str) -> str:
    """Add /.snapshots (subvolume @snapshots) to fstab if it is missing, with
    the root entry's device and options."""
    if re.search(r"^\S+\s+/\.snapshots\s", text, re.MULTILINE):
        return text
    m = re.search(r"^(\S+)\s+/\s+btrfs\s+(\S+)\s+(\d+)\s+(\d+)\s*$", text, re.MULTILINE)
    if not m:
        return text
    opts = re.sub(r"subvol(id)?=[^,]*,?", "", m.group(2)).rstrip(",")
    line = f"{m.group(1)}\t/.snapshots\tbtrfs\t{opts},subvol=/@snapshots\t0 0\n"
    return text.rstrip("\n") + "\n" + line


# archinstall writes the busybox initramfs (udev, keymap, encrypt) unless a
# FIDO2 key is used. Glassfort boots with systemd in the initramfs: only
# systemd-cryptsetup can unlock with the TPM (docs/02 "Encryption", D-09),
# and every install takes the same boot path.
SYSTEMD_HOOKS = {
    "udev": "systemd",
    "keymap": "sd-vconsole",
    "consolefont": "",
    "encrypt": "sd-encrypt",
    "btrfs-overlayfs": "sd-btrfs-overlayfs",
}


def systemd_hooks(conf: str) -> str:
    """mkinitcpio.conf with its HOOKS line moved to the systemd hooks."""

    def convert(m: re.Match) -> str:
        hooks: list[str] = []
        for old in m.group(2).split():
            new = SYSTEMD_HOOKS.get(old, old)
            if new and new not in hooks:
                hooks.append(new)
        return f"{m.group(1)}({' '.join(hooks)})"

    return re.sub(r"^(HOOKS=)\(([^)]*)\)", convert, conf, flags=re.MULTILINE)


def systemd_cmdline(cmdline: str, luks_uuid: str) -> str:
    """Kernel command line for sd-encrypt: rd.luks.name= (by the LUKS UUID)
    instead of the encrypt hook's cryptdevice=."""
    words = [w for w in cmdline.split() if not w.startswith(("cryptdevice=", "cryptkey="))]
    if luks_uuid and not any(w.startswith("rd.luks.name=") for w in words):
        words.insert(0, f"rd.luks.name={luks_uuid}=root")
    return " ".join(words)


def use_systemd_initramfs(plan: Plan, system: str, root: Path, log) -> None:
    conf = root / "etc/mkinitcpio.conf"
    conf.write_text(systemd_hooks(conf.read_text()))
    if plan.encrypt:
        uuid = subprocess.run(
            ["cryptsetup", "luksUUID", system],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        cmdline = root / "etc/kernel/cmdline"
        cmdline.write_text(systemd_cmdline(cmdline.read_text(), uuid) + "\n")
    # Rebuilds the initramfs and the boot entries with the new command line.
    subprocess.run(
        ["arch-chroot", str(root), "limine-update"],
        stdout=log,
        stderr=subprocess.STDOUT,
        check=True,
    )


def finish(plan: Plan, targets: Targets, emit: Emitter, root: Path) -> None:
    """Glassfort steps on the mounted, installed system."""
    conf = root / "etc/pacman.conf"
    conf.write_text(target_pacman_conf(conf.read_text()))
    # Local copy of the repository until it is hosted (D-33).
    dest = root / str(REPO_DIR).lstrip("/")
    shutil.copytree(REPO_DIR, dest, dirs_exist_ok=True)

    # Wi-Fi the user connected to in the installer.
    nm = Path("/etc/NetworkManager/system-connections")
    if nm.is_dir():
        nm_dest = root / "etc/NetworkManager/system-connections"
        nm_dest.mkdir(parents=True, exist_ok=True)
        for f in nm.glob("*.nmconnection"):
            shutil.copy2(f, nm_dest / f.name)
            os.chmod(nm_dest / f.name, 0o600)

    # snapper's mount point (see glassfort-setup); then the Glassfort setup
    # again on the complete system: during pacstrap it runs early, before
    # most packages and before fstab exists. It is idempotent.
    # archinstall writes limine.conf next to the removable EFI binary
    # (EFI/BOOT/); Glassfort keeps it at the root of the ESP, the layout
    # tested with snapshot entries and rollback (tests/vm). Limine finds it
    # there as well.
    # If glassfort-setup already made limine-entry-tool write its own
    # /boot/limine.conf during pacstrap, archinstall's copy must go: Limine
    # loads the file next to its EFI binary first and would ignore ours.
    esp_conf, root_conf = root / "boot/EFI/BOOT/limine.conf", root / "boot/limine.conf"
    if esp_conf.exists():
        if root_conf.exists():
            esp_conf.unlink()
        else:
            shutil.move(esp_conf, root_conf)

    fstab = root / "etc/fstab"
    fstab.write_text(fstab_with_snapshots(fstab.read_text()))
    (root / ".snapshots").mkdir(exist_ok=True)
    if not _is_mounted(root / ".snapshots"):
        dev = subprocess.run(
            ["findmnt", "-no", "SOURCE", str(root)], capture_output=True, text=True, check=True
        ).stdout.strip()
        dev = re.sub(r"\[.*\]$", "", dev)
        subprocess.run(
            ["mount", "-o", "subvol=@snapshots", dev, str(root / ".snapshots")], check=True
        )
    with LOG.open("a") as log:
        subprocess.run(
            ["arch-chroot", str(root), "glassfort-setup"],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
        use_systemd_initramfs(plan, targets.system, root, log)

    # Windows VM images: no copy-on-write (docs/02-system.md).
    subprocess.run(["chattr", "+C", str(root / "var/lib/glassfort/vm")], check=False)

    if text := look_kdeglobals(plan.look):
        home = root / "home" / plan.username
        cfg = home / ".config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "kdeglobals").write_text(text)
        st = home.stat()
        for p in (cfg, cfg / "kdeglobals"):
            os.chown(p, st.st_uid, st.st_gid)
    emit("progress", stage="finish", percent=97)


# Windows keeps the hardware clock in local time (D-53).
ADJTIME_LOCAL = "0.0 0 0.0\n0\nLOCAL\n"


def finish_next_to_windows(win: dict, root: Path, log) -> None:
    """Boot menu entry that starts the Windows Boot Manager from Windows' own
    EFI partition, and the hardware clock in local time (D-53).
    limine-entry-tool writes the entry (uuid() path) and keeps it when it
    rewrites limine.conf."""
    (root / "etc/adjtime").write_text(ADJTIME_LOCAL)
    mnt = root / "mnt/glassfort-windows-esp"
    mnt.mkdir(parents=True, exist_ok=True)
    subprocess.run(["mount", "-o", "ro", win["esp"], str(mnt)], check=True)
    try:
        subprocess.run(
            [
                "arch-chroot",
                str(root),
                "limine-entry-tool",
                "--add-efi",
                "Windows",
                f"/mnt/glassfort-windows-esp/{WINDOWS_BOOTMGR}",
                "--priority",
                "90",
                "--overwrite",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    finally:
        subprocess.run(["umount", str(mnt)], check=False)
        mnt.rmdir()


def add_firmware_entry(disk: str, boot: str, log) -> None:
    """A firmware boot entry for Glassfort's own EFI partition, first in the
    boot order: with Windows installed the firmware would otherwise start
    the Windows Boot Manager directly. Erased disks boot the removable path."""
    number = next(p["number"] for p in disk_partitions(disk) if p["path"] == boot)
    subprocess.run(
        [
            "efibootmgr",
            "--create",
            "--disk",
            disk,
            "--part",
            str(number),
            "--label",
            "Glassfort",
            "--loader",
            "\\EFI\\BOOT\\BOOTX64.EFI",
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
        check=True,
    )


EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
EFIVARS = Path("/sys/firmware/efi/efivars")


def efi_flag(name: str, efivars: Path | None = None) -> bool:
    """A one-byte global EFI variable such as SetupMode or SecureBoot
    (efivarfs: 4 attribute bytes, then the value)."""
    try:
        data = ((efivars or EFIVARS) / f"{name}-{EFI_GLOBAL}").read_bytes()
    except OSError:
        return False
    return len(data) >= 5 and data[4] == 1


def setup_secure_boot(root: Path, log) -> str:
    """Enroll Glassfort's own Secure Boot keys when the firmware is in setup
    mode (docs/02 "Secure Boot with Limine", docs/04). Returns "enrolled",
    "setup-mode-off" (the UI shows a short guide) or "no-uefi"."""
    if not EFIVARS.is_dir():
        return "no-uefi"
    if not efi_flag("SetupMode"):
        return "setup-mode-off"

    # The same command users run later (glassfort-settings): own keys with
    # sbctl, Microsoft's keys kept, config enrollment on, both Limine
    # binaries enrolled and signed.
    subprocess.run(
        ["arch-chroot", str(root), "glassfort-secureboot-enable"],
        stdout=log,
        stderr=subprocess.STDOUT,
        check=True,
    )
    return "enrolled"


TPM = Path("/sys/class/tpm/tpm0")
TPM_ENROLL_KEY = "var/lib/glassfort/tpm-enroll.key"


def tpm_available(tpm: Path | None = None, efivars: Path | None = None) -> bool:
    """TPM unlock can be offered: a TPM 2.0, and firmware in setup mode, so
    the installer can set up Secure Boot (TPM unlock needs it, docs/02)."""
    try:
        major = ((tpm or TPM) / "tpm_version_major").read_text().strip()
    except OSError:
        return False
    return major == "2" and efi_flag("SetupMode", efivars)


def prepare_tpm_unlock(plan: Plan, system: str, root: Path, secure_boot: str) -> str:
    """TPM unlock chosen in the installer (docs/02 "Encryption"). PCR 7 has
    its final value only at the first start with Secure Boot on, so this
    adds a one-time key file inside the encrypted system as an extra key
    slot; glassfort-tpm-firstboot.service enrolls the TPM with it and then
    removes it. Returns "pending", "no-secure-boot" or "" (not chosen)."""
    if not (plan.tpm and plan.encrypt):
        return ""
    if secure_boot != "enrolled":
        return "no-secure-boot"
    key = root / TPM_ENROLL_KEY
    key.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(secrets.token_bytes(64))
    subprocess.run(
        ["cryptsetup", "luksAddKey", "--key-file=-", system, str(key)],
        input=plan.passphrase.encode(),
        check=True,
    )
    return "pending"


def enroll_recovery_key(plan: Plan, system: str) -> str:
    """Add a LUKS recovery key (shown once by the UI, docs/02-system.md)."""
    with tempfile.NamedTemporaryFile("w", prefix="glassfort-key-") as key:
        os.chmod(key.name, 0o600)
        key.write(plan.passphrase)
        key.flush()
        out = subprocess.run(
            [
                "systemd-cryptenroll",
                f"--unlock-key-file={key.name}",
                "--recovery-key",
                system,
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    match = re.search(r"([cbdefghijklnrtuv]{8}(?:-[cbdefghijklnrtuv]{8}){7})", out)
    if not match:
        raise RuntimeError("no recovery key in systemd-cryptenroll's output")
    return match.group(1)


def repo_signed(repo_dir: Path = REPO_DIR) -> bool:
    """True if the medium's [glassfort] database is signed (scripts/build-iso)."""
    return (repo_dir / "glassfort.db.sig").exists()


def install(plan: Plan, emit: Emitter) -> None:
    disks = {d["path"]: d for d in list_disks()}
    disk = disks.get(plan.disk)
    if disk is None or not disk["big_enough"]:
        raise PlanError("disk not available")
    if not (REPO_DIR / "glassfort.db").exists():
        raise RuntimeError(f"no [glassfort] repository at {REPO_DIR}")
    win, region = None, None
    emit("progress", stage="start", percent=1)
    if plan.windows_size is not None:
        win = detect_windows(disk)
        shrink = check_windows_size(win, plan.windows_size)
        if shrink:
            with LOG.open("a") as log:
                shrink_windows(disk, win["system"], plan.windows_size, log)
        region = largest_free_region(disk)
    config, creds = archinstall_config(
        plan, disk, f"file://{REPO_DIR}", repo_signed(), region=region
    )
    with LOG.open("a") as log:
        run_archinstall(config, creds, emit, log)
    targets = find_targets(plan, region)
    with mounted_target(plan, targets) as root:
        finish(plan, targets, emit, root)
        with LOG.open("a") as log:
            if win is not None:
                finish_next_to_windows(win, root, log)
            secure_boot = setup_secure_boot(root, log)
            log.write(f"secure boot: {secure_boot}\n")
            tpm = prepare_tpm_unlock(plan, targets.system, root, secure_boot)
            log.write(f"tpm: {tpm or 'not chosen'}\n")
    if win is not None and EFIVARS.is_dir():
        with LOG.open("a") as log:
            add_firmware_entry(plan.disk, targets.boot, log)
    key = enroll_recovery_key(plan, targets.system) if plan.encrypt else None
    emit("done", recovery_key=key, secure_boot=secure_boot, tpm=tpm)


# --- CLI -------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="glassfort-install", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("disks", help="list target disks as JSON")
    sub.add_parser("tpm", help="whether TPM unlock can be offered, as JSON")
    p_cfg = sub.add_parser("config", help="print the archinstall config for a plan (stdin)")
    p_cfg.add_argument("--disk-size", type=int, required=True, help="bytes")
    sub.add_parser("install", help="install from a plan (JSON on stdin)")
    args = ap.parse_args(argv)
    emit = Emitter()

    if args.cmd == "disks":
        print(json.dumps(list_disks(windows=True)))
        return 0
    if args.cmd == "tpm":
        print(json.dumps({"available": tpm_available()}))
        return 0
    try:
        plan = parse_plan(json.load(sys.stdin))
        if args.cmd == "config":
            disk = {"size": args.disk_size, "sector_size": 512}
            config, _ = archinstall_config(plan, disk, f"file://{REPO_DIR}", repo_signed())
            print(json.dumps(config, indent=2))
            return 0
        if os.geteuid() != 0:
            raise PlanError("must run as root")
        install(plan, emit)
        return 0
    except (PlanError, json.JSONDecodeError) as err:
        emit("error", reason="plan", message=str(err))
        return 2
    except (RuntimeError, OSError, subprocess.CalledProcessError) as err:
        emit("error", reason="install", message=str(err), log=str(LOG))
        return 1


if __name__ == "__main__":
    sys.exit(main())
