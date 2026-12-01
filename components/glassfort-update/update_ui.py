# SPDX-License-Identifier: GPL-3.0-or-later
"""Glassfort update app: PySide6 bridge between the Kirigami UI (Main.qml)
and the system (docs/02-system.md, "Update flow"; D-49, D-50).

The app runs as the user. The checks before and after the upgrade
(glassfort_update.py) need no privileges; the upgrade itself is the
helper's SystemUpgrade method on the system bus, which asks polkit for the
password. The app never runs pacman.

States: checking → ready → upgrading → done | failed.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    SLOT,
    Property,
    QObject,
    QProcess,
    QTranslator,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtDBus import (
    QDBusConnection,
    QDBusInterface,
    QDBusPendingCall,
    QDBusPendingCallWatcher,
)
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from glassfort_update import _, error_message, parse_after, parse_before

QML_DIR = Path(os.environ.get("GLASSFORT_UPDATE_QML", "/usr/share/glassfort-update/qml"))
CHECK = os.environ.get("GLASSFORT_UPDATE_CHECK", "/usr/bin/glassfort-update-check")

HELPER = "org.glassfort.Helper1"
HELPER_PATH = "/org/glassfort/Helper1"
# The call returns when pacman has finished; big upgrades on slow mirrors
# take long. QtDBus needs a finite timeout (milliseconds, int).
UPGRADE_TIMEOUT_MS = 6 * 60 * 60 * 1000
# Lines of pacman output kept for the details view.
LOG_LINES = 400


class GettextTranslator(QTranslator):
    """Serves QML's qsTr() from gettext, so the app has one catalogue."""

    def translate(self, context, source_text, disambiguation=None, n=-1):
        # Always return text (an empty string would blank the label).
        return _(source_text)


class Updater(QObject):
    stateChanged = Signal()
    checkChanged = Signal()
    logChanged = Signal()
    summaryChanged = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._state = "checking"
        self._check: dict = parse_before("")
        self._log: list[str] = []
        self._error = ""
        self._summary: dict = parse_after("")
        self._proc: QProcess | None = None
        self._watcher: QDBusPendingCallWatcher | None = None
        self._started = datetime.now()
        bus = QDBusConnection.systemBus()
        bus.connect(
            HELPER, HELPER_PATH, HELPER, "UpgradeOutput", self, SLOT("onUpgradeOutput(QString)")
        )

    # --- properties ------------------------------------------------------------

    @Property(str, notify=stateChanged)
    def state(self) -> str:
        return self._state

    @Property(str, notify=stateChanged)
    def error(self) -> str:
        return self._error

    @Property(str, notify=checkChanged)
    def lastUpgrade(self) -> str:
        return self._check["last_upgrade"]

    @Property("QVariantList", notify=checkChanged)
    def news(self) -> list:
        return self._check["news"]

    @Property(bool, notify=checkChanged)
    def newsFailed(self) -> bool:
        return self._check["news_failed"]

    @Property("QVariantList", notify=checkChanged)
    def spaceProblems(self) -> list:
        return self._check["space_problems"]

    @Property(str, notify=logChanged)
    def log(self) -> str:
        return "\n".join(self._log)

    @Property("QVariantMap", notify=summaryChanged)
    def summary(self) -> dict:
        return self._summary

    def _set_state(self, state: str, error: str = "") -> None:
        self._state, self._error = state, error
        self.stateChanged.emit()

    def _run_check(self, mode: str, done) -> None:
        proc = QProcess(self)
        proc.setProgram(CHECK)
        proc.setArguments([mode])

        def finished(_code: int, _status) -> None:
            done(bytes(proc.readAllStandardOutput()).decode(errors="replace"))
            proc.deleteLater()

        proc.finished.connect(finished)
        proc.errorOccurred.connect(
            lambda _e: proc.state() == QProcess.NotRunning and finished(1, None)
        )
        self._proc = proc
        proc.start()

    # --- actions ---------------------------------------------------------------

    @Slot()
    def check(self) -> None:
        self._set_state("checking")

        def done(text: str) -> None:
            self._check = parse_before(text)
            self.checkChanged.emit()
            self._set_state("ready")

        self._run_check("before", done)

    @Slot()
    def upgrade(self) -> None:
        if self._state == "upgrading":
            return
        self._log = []
        self.logChanged.emit()
        # Snapshot dates have second precision; the pre snapshot is taken
        # after this moment.
        self._started = datetime.now().replace(microsecond=0)
        self._set_state("upgrading")
        iface = QDBusInterface(HELPER, HELPER_PATH, HELPER, QDBusConnection.systemBus(), self)
        iface.setTimeout(UPGRADE_TIMEOUT_MS)
        call: QDBusPendingCall = iface.asyncCall("SystemUpgrade")
        self._watcher = QDBusPendingCallWatcher(call, self)
        self._watcher.finished.connect(self._upgrade_finished)

    def _upgrade_finished(self, watcher: QDBusPendingCallWatcher) -> None:
        if watcher.isError():
            err = watcher.error()
            self._set_state("failed", error_message(err.name(), err.message()))
        else:
            # Remember the upgrade's post snapshot; it is pinned as "known
            # good" at the next normal login (docs/02, step 6).
            QProcess.startDetached(CHECK, ["record", "--since", self._started.isoformat()])

            def done(text: str) -> None:
                self._summary = parse_after(text)
                self.summaryChanged.emit()
                self._set_state("done")

            self._run_check("after", done)
        watcher.deleteLater()
        self._watcher = None

    @Slot(str)
    def onUpgradeOutput(self, line: str) -> None:
        self._log.append(line)
        del self._log[:-LOG_LINES]
        self.logChanged.emit()

    @Slot()
    def restart(self) -> None:
        QProcess.startDetached("systemctl", ["reboot"])

    @Slot()
    def openRestorePoints(self) -> None:
        QProcess.startDetached("systemsettings", ["kcm_glassfort_timemachine"])


def main() -> int:
    QGuiApplication.setApplicationName("glassfort-update")
    QGuiApplication.setApplicationDisplayName(_("Updates"))
    QGuiApplication.setDesktopFileName("org.glassfort.update")
    app = QGuiApplication(sys.argv)
    app.setWindowIcon(QIcon.fromTheme("system-software-update"))
    translator = GettextTranslator(app)
    app.installTranslator(translator)
    updater = Updater()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("updater", updater)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        return 1
    updater.check()
    code = app.exec()
    # Free the QML first, so no binding reads `updater` while it is deleted.
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
