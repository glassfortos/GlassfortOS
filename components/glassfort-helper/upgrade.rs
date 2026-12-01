// SPDX-License-Identifier: GPL-3.0-or-later
//! Full system upgrade with pacman (D-49, docs/02 "Update flow").
//!
//! The command line is fixed: `pacman -Syu` (never `-Sy` alone), without
//! questions, so it never waits for a terminal. The caller passes nothing;
//! it gets pacman's output line by line and the result. snap-pac takes the
//! pre/post snapshots around the transaction as for any other pacman run.
//!
//! pacman runs in its own transient systemd unit (`systemd-run`), not inside
//! the helper: the helper's unit is sandboxed (no network, read-only kernel
//! modules), which an upgrade needs. The fixed unit name also means only one
//! upgrade can run at a time, even across helper restarts.

use std::collections::VecDeque;
use std::path::Path;
use std::process::Stdio;

use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Command;
use tokio::sync::mpsc::UnboundedSender;

const SYSTEMD_RUN: &str = "/usr/bin/systemd-run";
const UNIT: &str = "glassfort-system-upgrade";
const LOCK: &str = "/var/lib/pacman/db.lck";
/// Output lines kept for the error message.
const TAIL: usize = 8;

/// Command line of the upgrade; no shell is involved.
pub fn command_line() -> Vec<String> {
    [
        SYSTEMD_RUN,
        "--unit",
        UNIT,
        "--description",
        "Glassfort system upgrade",
        "--wait",
        "--pipe",
        "--collect",
        "--quiet",
        "--setenv=LANG=C.UTF-8",
        "--",
        "/usr/bin/pacman",
        "-Syu",
        "--noconfirm",
        "--noprogressbar",
        "--color",
        "never",
    ]
    .iter()
    .map(|s| s.to_string())
    .collect()
}

/// pacman's lock exists while another package manager runs (or after one
/// crashed). Never remove it here: that could break a running transaction.
pub fn check_lock(lock: &Path) -> Result<(), String> {
    if lock.exists() {
        return Err(format!(
            "Another program is installing or updating software right now. \
             Try again when it has finished. (If nothing is running, the lock \
             file {} is left over from a crash.)",
            lock.display()
        ));
    }
    Ok(())
}

fn push_tail(tail: &mut VecDeque<String>, line: &str) {
    if line.trim().is_empty() {
        return;
    }
    if tail.len() == TAIL {
        tail.pop_front();
    }
    tail.push_back(line.to_string());
}

/// Run the upgrade. Every output line goes to the journal and to `lines`.
pub async fn run(lines: UnboundedSender<String>) -> Result<(), String> {
    check_lock(Path::new(LOCK))?;
    let argv = command_line();
    let mut child = Command::new(&argv[0])
        .args(&argv[1..])
        .env_clear()
        .env("PATH", "/usr/local/sbin:/usr/local/bin:/usr/bin")
        .env("LANG", "C.UTF-8")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("cannot start pacman: {e}"))?;

    // Split on bytes, not `lines()`: a line that is not valid UTF-8 must not
    // stop the reading, or pacman would block on a full pipe.
    let mut out = BufReader::new(child.stdout.take().expect("piped stdout")).split(b'\n');
    let mut err = BufReader::new(child.stderr.take().expect("piped stderr")).split(b'\n');
    let mut tail = VecDeque::with_capacity(TAIL);

    let read_all = async {
        let (mut out_open, mut err_open) = (true, true);
        while out_open || err_open {
            let (from_out, line) = tokio::select! {
                l = out.next_segment(), if out_open => (true, l),
                l = err.next_segment(), if err_open => (false, l),
            };
            match line {
                Ok(Some(bytes)) => {
                    let l = String::from_utf8_lossy(&bytes).into_owned();
                    eprintln!("pacman: {l}");
                    push_tail(&mut tail, &l);
                    let _ = lines.send(l);
                }
                // This stream ended (or broke); keep reading the other one.
                Ok(None) | Err(_) if from_out => out_open = false,
                Ok(None) | Err(_) => err_open = false,
            }
        }
        child.wait().await
    };

    // No time limit: stopping pacman in the middle of a transaction would
    // do more harm than a long wait. It never asks questions (--noconfirm,
    // no stdin), so it cannot wait for input.
    let status = read_all.await.map_err(|e| format!("pacman failed: {e}"))?;
    if status.success() {
        Ok(())
    } else {
        Err(format!(
            "The update failed:\n{}",
            tail.into_iter().collect::<Vec<_>>().join("\n")
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn command_line_is_a_full_upgrade_without_questions() {
        let argv = command_line();
        assert_eq!(argv[0], "/usr/bin/systemd-run");
        let sep = argv.iter().position(|a| a == "--").unwrap();
        assert_eq!(argv[sep + 1], "/usr/bin/pacman");
        assert!(argv.contains(&"-Syu".to_string()));
        assert!(argv.contains(&"--noconfirm".to_string()));
        // Never a bare refresh (partial upgrade).
        assert!(!argv.contains(&"-Sy".to_string()));
    }

    #[test]
    fn lock_file_refuses() {
        let dir = std::env::temp_dir().join(format!("gf-lock-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let lock = dir.join("db.lck");
        assert!(check_lock(&lock).is_ok());
        std::fs::write(&lock, "").unwrap();
        assert!(check_lock(&lock).is_err());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn tail_keeps_last_non_empty_lines() {
        let mut tail = VecDeque::new();
        for i in 0..20 {
            push_tail(&mut tail, &format!("line {i}"));
            push_tail(&mut tail, "  ");
        }
        assert_eq!(tail.len(), TAIL);
        assert_eq!(tail.front().unwrap(), "line 12");
        assert_eq!(tail.back().unwrap(), "line 19");
    }
}
