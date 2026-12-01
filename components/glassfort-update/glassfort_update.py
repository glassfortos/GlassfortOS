# SPDX-License-Identifier: GPL-3.0-or-later
"""Unprivileged parts of the Glassfort update flow (docs/02-system.md,
"Update flow"): Arch news that needs manual intervention, free space
before an upgrade and a plain-language summary afterwards.

Everything here runs as the user. The upgrade itself goes through
glassfort-helper (D-49); this module never runs pacman.
"""

from __future__ import annotations

import argparse
import gettext
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

NEWS_URL = "https://archlinux.org/feeds/news/"
PACMAN_LOG = Path("/var/log/pacman.log")
ESP = Path("/boot")  # docs/02: the ESP is mounted at /boot

# Below these, the upgrade does not start. A kernel plus its initramfs
# takes about 150 MiB on the ESP; Limine snapshot entries need more
# (docs/02), limine-snapper-sync keeps its own limit on top of this.
MIN_FREE_ROOT = 3 * 1024**3
MIN_FREE_ESP = 300 * 1024**2

# Packages worth naming in the summary, in this order of importance.
NOTABLE = (
    ("Linux kernel", re.compile(r"^linux(-lts|-zen|-hardened)?$")),
    ("Plasma", re.compile(r"^(plasma-workspace|plasma-desktop|kwin)$")),
    ("Graphics drivers", re.compile(r"^(mesa|nvidia(-open)?(-dkms)?|nvidia-utils|vulkan-radeon)$")),
    ("Firmware", re.compile(r"^linux-firmware$")),
    ("System core", re.compile(r"^(systemd|glibc)$")),
)
# Updated packages after which a restart is recommended: the running kernel,
# the session or core libraries only change after one.
RESTART_RE = re.compile(
    r"^(linux(-lts|-zen|-hardened)?|linux-firmware|systemd|glibc|mesa|"
    r"nvidia(-open)?(-dkms)?|nvidia-utils|plasma-workspace|kwin|qt6-base|"
    r"glassfort-.*|limine)$"
)

_LOG_LINE = re.compile(r"^\[(?P<ts>[^\]]+)\] \[(?P<src>[^\]]+)\] (?P<msg>.*)$")
_ALPM_CHANGE = re.compile(
    r"^(?P<action>upgraded|installed|removed|downgraded|reinstalled) (?P<pkg>\S+) "
    r"\((?P<ver>[^)]*)\)$"
)


# --- Arch news -------------------------------------------------------------------


@dataclass
class NewsItem:
    title: str
    link: str
    published: datetime
    summary: str

    @property
    def needs_manual_intervention(self) -> bool:
        # Arch's convention: such posts say so in the title.
        return "manual intervention" in self.title.lower()


def _plain_text(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_news(feed: str) -> list[NewsItem]:
    """Parse Arch's RSS news feed. Malformed items are skipped."""
    # The feed comes from archlinux.org over HTTPS; Python's expat (>= 2.4)
    # limits entity expansion, so ElementTree is safe enough here.
    root = ET.fromstring(feed)  # noqa: S314
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        date = item.findtext("pubDate")
        if not title or not date:
            continue
        try:
            published = parsedate_to_datetime(date)
        except (TypeError, ValueError):
            continue
        items.append(
            NewsItem(
                title=title,
                link=(item.findtext("link") or "").strip(),
                published=published,
                summary=_plain_text(item.findtext("description") or ""),
            )
        )
    return items


def news_needing_attention(items: list[NewsItem], since: datetime | None) -> list[NewsItem]:
    """News since the last upgrade that asks for manual intervention,
    oldest first. Without a last upgrade, every such item counts."""
    found = [i for i in items if i.needs_manual_intervention]
    if since is not None:
        found = [i for i in found if i.published > since]
    return sorted(found, key=lambda i: i.published)


def fetch_news(url: str = NEWS_URL, timeout: float = 15) -> str:
    if not url.startswith("https://"):
        raise ValueError("news URL must use https")
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 (https only, checked above)
        return resp.read().decode("utf-8", errors="replace")


# --- pacman.log ------------------------------------------------------------------


def _parse_ts(ts: str) -> datetime | None:
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def last_upgrade(log: str) -> datetime | None:
    """Start time of the last full system upgrade in pacman.log."""
    last = None
    for line in log.splitlines():
        m = _LOG_LINE.match(line)
        if m and m["src"] == "PACMAN" and m["msg"] == "starting full system upgrade":
            last = _parse_ts(m["ts"]) or last
    return last


@dataclass
class Change:
    action: str  # upgraded, installed, removed, downgraded, reinstalled
    package: str
    version: str  # "old -> new" for upgrades, else the version


def changes_of_last_upgrade(log: str) -> list[Change]:
    """Package changes of the last full system upgrade: everything ALPM
    logged after its "starting full system upgrade" line."""
    lines = log.splitlines()
    start = None
    for i, line in enumerate(lines):
        m = _LOG_LINE.match(line)
        if m and m["src"] == "PACMAN" and m["msg"] == "starting full system upgrade":
            start = i
    if start is None:
        return []
    changes = []
    for line in lines[start + 1 :]:
        m = _LOG_LINE.match(line)
        if not m:
            continue
        if m["src"] == "PACMAN" and m["msg"].startswith("Running "):
            break  # the next pacman command
        if m["src"] != "ALPM":
            continue
        c = _ALPM_CHANGE.match(m["msg"])
        if c:
            changes.append(Change(c["action"], c["pkg"], c["ver"]))
    return changes


@dataclass
class Summary:
    upgraded: int = 0
    installed: int = 0
    removed: int = 0
    notable: list[str] = field(default_factory=list)  # e.g. "Linux kernel"
    restart_recommended: bool = False


def summarize(changes: list[Change]) -> Summary:
    s = Summary()
    names = []
    for c in changes:
        if c.action in ("upgraded", "downgraded", "reinstalled"):
            s.upgraded += 1
        elif c.action == "installed":
            s.installed += 1
        elif c.action == "removed":
            s.removed += 1
        if c.action != "removed":
            names.append(c.package)
            if RESTART_RE.match(c.package):
                s.restart_recommended = True
    for label, pattern in NOTABLE:
        if any(pattern.match(n) for n in names):
            s.notable.append(label)
    return s


# --- Free space ------------------------------------------------------------------


@dataclass
class SpaceProblem:
    where: str  # "system" or "boot"
    free: int
    needed: int


def space_problems(root_free: int, esp_free: int) -> list[SpaceProblem]:
    problems = []
    if root_free < MIN_FREE_ROOT:
        problems.append(SpaceProblem("system", root_free, MIN_FREE_ROOT))
    if esp_free < MIN_FREE_ESP:
        problems.append(SpaceProblem("boot", esp_free, MIN_FREE_ESP))
    return problems


def check_space(root: Path = Path("/"), esp: Path = ESP) -> list[SpaceProblem]:
    return space_problems(shutil.disk_usage(root).free, shutil.disk_usage(esp).free)


# --- Command line ----------------------------------------------------------------


# --- UI helpers (no Qt, so they are testable without PySide6) --------------------

# GLASSFORT_UPDATE_LOCALEDIR: for tests with uninstalled catalogues.
_translation = gettext.translation(
    "glassfort-update", localedir=os.environ.get("GLASSFORT_UPDATE_LOCALEDIR"), fallback=True
)


def _(text: str) -> str:
    return _translation.gettext(text)


def parse_before(text: str) -> dict:
    """Normalise `glassfort-update-check before` output for the UI."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {}
    news = data.get("news")
    return {
        "last_upgrade": data.get("last_upgrade") or "",
        # None: the feed could not be read (offline); the UI says so but
        # does not block the update.
        "news": news if isinstance(news, list) else [],
        "news_failed": news is None,
        "space_problems": data.get("space_problems") or [],
    }


def parse_after(text: str) -> dict:
    """Normalise `glassfort-update-check after` output for the UI."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {}
    return {
        "upgraded": int(data.get("upgraded") or 0),
        "installed": int(data.get("installed") or 0),
        "removed": int(data.get("removed") or 0),
        "notable": list(data.get("notable") or []),
        "restart_recommended": bool(data.get("restart_recommended")),
    }


def error_message(name: str, message: str) -> str:
    """Plain-language text for a failed SystemUpgrade call."""
    if name == "org.freedesktop.DBus.Error.AccessDenied":
        return _("The update needs an administrator password.")
    if name in (
        "org.freedesktop.DBus.Error.ServiceUnknown",
        "org.freedesktop.DBus.Error.NameHasNoOwner",
    ):
        return _("The Glassfort helper service is not available.")
    if name == "org.freedesktop.DBus.Error.NoReply":
        return _("The update is taking very long. Check again later.")
    # The helper's own messages (glassfort-helper upgrade.rs, main.rs).
    if message.startswith("The update failed:"):
        detail = message.removeprefix("The update failed:").strip()
        return _("The update failed.") + ("\n" + detail if detail else "")
    if message.startswith("Another program is installing"):
        return _("Another program is updating software right now. Try again later.")
    if message.startswith("Another system change is running"):
        return _("Another system change is running. Try again later.")
    return message or _("The update failed.")


# --- Known good (docs/02 "Update flow", step 6) ---------------------------------
#
# After an upgrade through the app, `record` remembers the post snapshot of
# that upgrade and the current boot. At the next login, `confirm` (autostart)
# pins it when the computer started normally (a new boot, not from a
# snapshot): it is the newest state known to boot to a desktop. Only the
# newest KNOWN_GOOD_KEEP of these pins are kept; pins the user set in
# Restore Points are never touched (they lack the "glassfort" key).

SNAPPER = "snapper"
KNOWN_GOOD_KEEP = 3
KNOWN_GOOD_MARK = ("glassfort", "known-good")
_BOOTED_SNAPSHOT = re.compile(r"(^|\s)rootflags=\S*subvol=/?@snapshots/\d+/snapshot([,\s]|$)")


def state_file() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "glassfort-update" / "known-good.json"


def boot_id() -> str:
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return ""


def booted_from_snapshot(cmdline: str) -> bool:
    return bool(_BOOTED_SNAPSHOT.search(cmdline))


@dataclass
class Snapshot:
    number: int
    type: str
    date: datetime | None
    userdata: dict[str, str]


def parse_snapper_list(text: str) -> list[Snapshot]:
    """`snapper --jsonout -c root list` → snapshots (number 0 left out)."""
    snaps = []
    for s in json.loads(text).get("root", []):
        number = int(s.get("number", 0))
        if number == 0:
            continue
        try:
            date = datetime.strptime(s.get("date", ""), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            date = None
        snaps.append(Snapshot(number, s.get("type", ""), date, dict(s.get("userdata") or {})))
    return snaps


def post_snapshot_since(snaps: list[Snapshot], since: datetime) -> int | None:
    """Newest post snapshot taken at or after `since` (the upgrade's)."""
    posts = [s.number for s in snaps if s.type == "post" and s.date and s.date >= since]
    return max(posts, default=None)


def known_good_changes(snaps: list[Snapshot], new: int) -> dict[int, dict[str, str]]:
    """Userdata changes: pin `new`, unpin our older pins beyond the limit.
    An empty value removes a key (snapper modify --userdata)."""
    key, value = KNOWN_GOOD_MARK
    if not any(s.number == new for s in snaps):
        return {}
    ours = sorted({s.number for s in snaps if s.userdata.get(key) == value} | {new}, reverse=True)
    changes = {new: {"important": "yes", key: value}}
    for number in ours[KNOWN_GOOD_KEEP:]:
        changes[number] = {"important": "", key: ""}
    return changes


def _snapper_list() -> list[Snapshot]:
    out = subprocess.run(
        [SNAPPER, "--jsonout", "-c", "root", "list"],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout
    return parse_snapper_list(out)


def record(since: datetime) -> int | None:
    """After a successful upgrade: remember its post snapshot and this boot."""
    post = post_snapshot_since(_snapper_list(), since)
    if post is None:
        return None
    f = state_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"post": post, "boot_id": boot_id()}))
    return post


def confirm(cmdline: str) -> dict[int, dict[str, str]]:
    """At login: pin the recorded post snapshot if this is a normal new boot."""
    f = state_file()
    try:
        state = json.loads(f.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    if booted_from_snapshot(cmdline):
        # The user went back to an earlier state: the upgrade is not known
        # good. (The state file is in the home folder, which a restore keeps.)
        f.unlink(missing_ok=True)
        return {}
    if state.get("boot_id") == boot_id():
        return {}  # still the boot of the upgrade; decide at the next one
    changes = known_good_changes(_snapper_list(), int(state.get("post", 0)))
    for number, userdata in changes.items():
        arg = ",".join(f"{k}={v}" for k, v in userdata.items())
        subprocess.run(
            [SNAPPER, "-c", "root", "modify", "--userdata", arg, str(number)],
            timeout=60,
            check=True,
        )
    f.unlink(missing_ok=True)
    return changes


def _json_default(obj: object) -> str:
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(type(obj).__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="glassfort-update-check",
        description="Checks before and after a Glassfort system upgrade (JSON output).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("before", help="news needing manual intervention and free space")
    sub.add_parser("after", help="summary of the last upgrade from pacman.log")
    rec = sub.add_parser("record", help="remember the post snapshot of the upgrade just done")
    rec.add_argument("--since", required=True, help="upgrade start (ISO 8601, local time)")
    sub.add_parser("confirm", help="at login: pin the recorded snapshot after a normal boot")
    args = parser.parse_args(argv)

    if args.cmd == "record":
        post = record(datetime.fromisoformat(args.since))
        print(json.dumps({"post": post}))
        return 0
    if args.cmd == "confirm":
        cmdline = Path("/proc/cmdline").read_text()
        changes = confirm(cmdline)
        print(json.dumps({"changed": sorted(changes)}))
        return 0

    log = PACMAN_LOG.read_text(errors="replace") if PACMAN_LOG.exists() else ""
    if args.cmd == "before":
        result: dict = {"last_upgrade": last_upgrade(log)}
        try:
            news = news_needing_attention(parse_news(fetch_news()), result["last_upgrade"])
            result["news"] = [asdict(n) for n in news]
        except (OSError, ET.ParseError, ValueError) as err:
            result["news"] = None
            result["news_error"] = str(err)
        result["space_problems"] = [asdict(p) for p in check_space()]
    else:
        result = asdict(summarize(changes_of_last_upgrade(log)))
    json.dump(result, sys.stdout, default=_json_default, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
