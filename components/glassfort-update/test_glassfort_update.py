# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the unprivileged update checks."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import glassfort_update as gu

FEED = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Arch Linux: Recent news updates</title>
<item>
  <title>foo &gt;= 2.0 update requires manual intervention</title>
  <link>https://archlinux.org/news/foo-update/</link>
  <description>&lt;p&gt;Run &lt;code&gt;pacman -Syu --overwrite '*'&lt;/code&gt;
    &amp;amp; reboot.&lt;/p&gt;</description>
  <pubDate>Mon, 30 Nov 2026 10:00:00 +0000</pubDate>
</item>
<item>
  <title>New mirror policy</title>
  <link>https://archlinux.org/news/mirrors/</link>
  <description>Nothing to do.</description>
  <pubDate>Sun, 29 Nov 2026 10:00:00 +0000</pubDate>
</item>
<item>
  <title>Old change: Manual Intervention needed for bar</title>
  <link>https://archlinux.org/news/bar/</link>
  <description>old</description>
  <pubDate>Fri, 02 Jan 2026 10:00:00 +0000</pubDate>
</item>
<item><title>No date</title></item>
<item><title>Bad date</title><pubDate>yesterday</pubDate></item>
</channel></rss>
"""

LOG = """\
[2026-11-01T09:00:00+0100] [PACMAN] Running 'pacman -Syu'
[2026-11-01T09:00:05+0100] [PACMAN] starting full system upgrade
[2026-11-01T09:00:30+0100] [ALPM] upgraded firefox (140.0-1 -> 141.0-1)
[2026-11-01T09:00:40+0100] [ALPM] transaction completed
[2026-11-28T18:00:00+0100] [PACMAN] Running 'pacman -Syu'
[2026-11-28T18:00:04+0100] [PACMAN] synchronizing package lists
[2026-11-28T18:00:09+0100] [PACMAN] starting full system upgrade
[2026-11-28T18:00:20+0100] [ALPM] transaction started
[2026-11-28T18:00:21+0100] [ALPM] upgraded linux-lts (6.12.60-1 -> 6.12.61-1)
[2026-11-28T18:00:22+0100] [ALPM] upgraded kwin (6.8.2-1 -> 6.8.3-1)
[2026-11-28T18:00:23+0100] [ALPM] installed libfoo (1.0-1)
[2026-11-28T18:00:24+0100] [ALPM] removed oldlib (0.9-2)
[2026-11-28T18:00:25+0100] [ALPM] upgraded mesa (1:25.2.0-1 -> 1:25.2.1-1)
[2026-11-28T18:00:26+0100] [ALPM-SCRIPTLET] some output (not a change)
[2026-11-28T18:00:30+0100] [ALPM] transaction completed
[2026-11-28T19:00:00+0100] [PACMAN] Running 'pacman -S htop'
[2026-11-28T19:00:05+0100] [ALPM] installed htop (3.4.1-1)
"""


def test_parse_news_skips_malformed_items_and_strips_markup() -> None:
    items = gu.parse_news(FEED)
    assert [i.title for i in items][:2] == [
        "foo >= 2.0 update requires manual intervention",
        "New mirror policy",
    ]
    assert len(items) == 3
    assert items[0].summary == "Run pacman -Syu --overwrite '*' & reboot."
    assert items[0].published == datetime(2026, 11, 30, 10, tzinfo=UTC)


def test_news_needing_attention_since_last_upgrade() -> None:
    items = gu.parse_news(FEED)
    since = gu.last_upgrade(LOG)
    found = gu.news_needing_attention(items, since)
    assert [i.link for i in found] == ["https://archlinux.org/news/foo-update/"]


def test_news_needing_attention_without_last_upgrade_is_oldest_first() -> None:
    found = gu.news_needing_attention(gu.parse_news(FEED), None)
    assert [i.link for i in found] == [
        "https://archlinux.org/news/bar/",
        "https://archlinux.org/news/foo-update/",
    ]


def test_fetch_news_refuses_plain_http() -> None:
    try:
        gu.fetch_news("http://archlinux.org/feeds/news/")
    except ValueError:
        return
    raise AssertionError("plain http accepted")


def test_last_upgrade() -> None:
    assert gu.last_upgrade(LOG) == datetime.fromisoformat("2026-11-28T18:00:09+01:00")
    assert gu.last_upgrade("") is None
    assert gu.last_upgrade("[2026-11-28T18:00:09+0100] [PACMAN] Running 'pacman -S x'\n") is None


def test_changes_of_last_upgrade_stop_at_next_command() -> None:
    changes = gu.changes_of_last_upgrade(LOG)
    assert [(c.action, c.package) for c in changes] == [
        ("upgraded", "linux-lts"),
        ("upgraded", "kwin"),
        ("installed", "libfoo"),
        ("removed", "oldlib"),
        ("upgraded", "mesa"),
    ]
    assert changes[0].version == "6.12.60-1 -> 6.12.61-1"
    assert gu.changes_of_last_upgrade("") == []


def test_summarize() -> None:
    s = gu.summarize(gu.changes_of_last_upgrade(LOG))
    assert (s.upgraded, s.installed, s.removed) == (3, 1, 1)
    assert s.notable == ["Linux kernel", "Plasma", "Graphics drivers"]
    assert s.restart_recommended


def test_summarize_small_update_needs_no_restart() -> None:
    s = gu.summarize([gu.Change("upgraded", "firefox", "140.0-1 -> 141.0-1")])
    assert s.notable == []
    assert not s.restart_recommended
    # A removed kernel package alone is no reason to restart.
    assert not gu.summarize([gu.Change("removed", "linux", "6.1-1")]).restart_recommended


def test_space_problems() -> None:
    assert gu.space_problems(gu.MIN_FREE_ROOT, gu.MIN_FREE_ESP) == []
    problems = gu.space_problems(gu.MIN_FREE_ROOT - 1, gu.MIN_FREE_ESP - 1)
    assert [p.where for p in problems] == ["system", "boot"]


def test_after_command_prints_json(tmp_path: Path, monkeypatch, capsys) -> None:
    log = tmp_path / "pacman.log"
    log.write_text(LOG)
    monkeypatch.setattr(gu, "PACMAN_LOG", log)
    assert gu.main(["after"]) == 0
    out = capsys.readouterr().out
    assert '"restart_recommended": true' in out
    assert '"upgraded": 3' in out


# --- UI helpers ---------------------------------------------------------------------


def test_parse_before_normalises_check_output():
    text = json.dumps(
        {
            "last_upgrade": "2026-11-30T10:00:00",
            "news": [{"title": "t", "link": "l", "published": "p", "summary": "s"}],
            "space_problems": [{"where": "boot", "free": 1, "needed": 2}],
        }
    )
    r = gu.parse_before(text)
    assert r["last_upgrade"] == "2026-11-30T10:00:00"
    assert r["news"][0]["title"] == "t"
    assert not r["news_failed"]
    assert r["space_problems"][0]["where"] == "boot"


def test_parse_before_offline_and_garbage():
    r = gu.parse_before(json.dumps({"last_upgrade": None, "news": None, "space_problems": []}))
    assert r["news"] == [] and r["news_failed"] and r["last_upgrade"] == ""
    r = gu.parse_before("not json")
    assert r["news"] == [] and r["space_problems"] == []


def test_parse_after():
    r = gu.parse_after(
        json.dumps(
            {
                "upgraded": 3,
                "installed": 1,
                "removed": 0,
                "notable": ["Linux kernel"],
                "restart_recommended": True,
            }
        )
    )
    assert r == {
        "upgraded": 3,
        "installed": 1,
        "removed": 0,
        "notable": ["Linux kernel"],
        "restart_recommended": True,
    }
    assert gu.parse_after("")["upgraded"] == 0


def test_error_message_is_plain_language():
    assert "password" in gu.error_message("org.freedesktop.DBus.Error.AccessDenied", "x")
    assert "helper" in gu.error_message("org.freedesktop.DBus.Error.ServiceUnknown", "x")
    assert gu.error_message("org.freedesktop.DBus.Error.Failed", "The update failed:\nboom") == (
        "The update failed.\nboom"
    )
    assert "Another program" in gu.error_message(
        "org.freedesktop.DBus.Error.Failed", "Another program is installing ... (lock file)"
    )
    assert gu.error_message("org.freedesktop.DBus.Error.Failed", "odd") == "odd"
    assert gu.error_message("org.freedesktop.DBus.Error.Failed", "") == "The update failed."


# --- Known good -----------------------------------------------------------------------

SNAPPER_JSON = json.dumps(
    {
        "root": [
            {"number": 0, "type": "single", "date": "", "userdata": None},
            {"number": 10, "type": "pre", "date": "2026-11-20 10:00:00", "userdata": None},
            {
                "number": 11,
                "type": "post",
                "date": "2026-11-20 10:05:00",
                "userdata": {"important": "yes", "glassfort": "known-good"},
            },
            {
                "number": 12,
                "type": "single",
                "date": "2026-11-25 09:00:00",
                "userdata": {"important": "yes"},
            },
            {"number": 20, "type": "pre", "date": "2026-12-01 22:00:05", "userdata": None},
            {"number": 21, "type": "post", "date": "2026-12-01 22:03:10", "userdata": None},
        ]
    }
)


def test_parse_snapper_list_skips_current_system():
    snaps = gu.parse_snapper_list(SNAPPER_JSON)
    assert [s.number for s in snaps] == [10, 11, 12, 20, 21]
    assert snaps[1].userdata["glassfort"] == "known-good"
    assert snaps[0].userdata == {}


def test_post_snapshot_since_picks_the_upgrades_post():
    snaps = gu.parse_snapper_list(SNAPPER_JSON)
    assert gu.post_snapshot_since(snaps, datetime(2026, 12, 1, 22, 0, 0)) == 21
    assert gu.post_snapshot_since(snaps, datetime(2026, 12, 2)) is None


def test_known_good_pins_new_and_keeps_user_pins():
    snaps = gu.parse_snapper_list(SNAPPER_JSON)
    assert gu.known_good_changes(snaps, 21) == {21: {"important": "yes", "glassfort": "known-good"}}
    assert gu.known_good_changes(snaps, 99) == {}


def test_known_good_unpins_only_our_old_pins(monkeypatch):
    monkeypatch.setattr(gu, "KNOWN_GOOD_KEEP", 1)
    snaps = gu.parse_snapper_list(SNAPPER_JSON)
    changes = gu.known_good_changes(snaps, 21)
    assert changes[11] == {"important": "", "glassfort": ""}
    assert 12 not in changes  # pinned by the user


def test_booted_from_snapshot():
    assert gu.booted_from_snapshot(
        "root=/dev/mapper/root rootflags=subvol=/@snapshots/4/snapshot rw"
    )
    assert gu.booted_from_snapshot("rootflags=subvol=@snapshots/12/snapshot,compress=zstd quiet")
    assert not gu.booted_from_snapshot("root=/dev/mapper/root rootflags=subvol=@ rw")


def test_confirm_waits_for_a_new_boot_and_drops_rollbacks(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setattr(gu, "boot_id", lambda: "boot-1")
    monkeypatch.setattr(gu, "_snapper_list", lambda: gu.parse_snapper_list(SNAPPER_JSON))
    calls = []
    monkeypatch.setattr(gu.subprocess, "run", lambda argv, **kw: calls.append(argv))
    state = gu.state_file()
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"post": 21, "boot_id": "boot-1"}))

    assert gu.confirm("rootflags=subvol=@") == {}  # same boot
    assert state.exists() and calls == []

    assert gu.confirm("rootflags=subvol=/@snapshots/20/snapshot") == {}  # rollback
    assert not state.exists() and calls == []

    state.write_text(json.dumps({"post": 21, "boot_id": "boot-0"}))
    assert list(gu.confirm("rootflags=subvol=@")) == [21]
    assert calls == [
        [
            "snapper",
            "-c",
            "root",
            "modify",
            "--userdata",
            "important=yes,glassfort=known-good",
            "21",
        ]
    ]
    assert not state.exists()
