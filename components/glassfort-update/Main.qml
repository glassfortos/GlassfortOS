// SPDX-License-Identifier: GPL-3.0-or-later
// Glassfort update app (docs/02-system.md, "Update flow"): check, update
// through glassfort-helper, summary, restart. `updater` is update_ui.Updater.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: window

    // Manual-intervention news must be confirmed before the update starts.
    property bool newsRead: false
    readonly property bool blocked: updater.spaceProblems.length > 0
        || (updater.news.length > 0 && !newsRead)

    title: qsTr("Updates")
    width: Kirigami.Units.gridUnit * 34
    height: Kirigami.Units.gridUnit * 28
    minimumWidth: Kirigami.Units.gridUnit * 24
    minimumHeight: Kirigami.Units.gridUnit * 20
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.None

    function formatDate(iso) {
        if (!iso)
            return "";
        return new Date(iso).toLocaleString(Qt.locale(), Locale.ShortFormat);
    }

    function formatSize(bytes) {
        return (bytes / (1024 * 1024 * 1024)).toLocaleString(Qt.locale(), "f", 1) + " GB";
    }

    pageStack.initialPage: Kirigami.ScrollablePage {
        id: page

        title: qsTr("Updates")

        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: {
                    switch (updater.state) {
                    case "checking":
                        return qsTr("Checking for important notes…");
                    case "ready":
                        return qsTr("Update Glassfort");
                    case "upgrading":
                        return qsTr("Updating…");
                    case "done":
                        return qsTr("Your system is up to date");
                    default:
                        return qsTr("The update did not finish");
                    }
                }
            }

            // --- checking ---------------------------------------------------------
            QQC2.BusyIndicator {
                visible: updater.state === "checking"
                Layout.alignment: Qt.AlignHCenter
            }

            // --- ready ------------------------------------------------------------
            QQC2.Label {
                visible: updater.state === "ready"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: (updater.lastUpgrade
                        ? qsTr("Last update: %1.").arg(window.formatDate(updater.lastUpgrade)) + " "
                        : "")
                    + qsTr("Glassfort saves a restore point before the update, so you can always go back.")
            }

            Kirigami.InlineMessage {
                visible: updater.state === "ready" && updater.newsFailed
                Layout.fillWidth: true
                type: Kirigami.MessageType.Information
                text: qsTr("The Arch Linux news could not be loaded. You can still update.")
            }

            Repeater {
                model: updater.state === "ready" ? updater.spaceProblems : []

                Kirigami.InlineMessage {
                    required property var modelData

                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    text: modelData.where === "boot"
                        ? qsTr("The boot partition has only %1 free; the update needs %2. Remove old restore points first.")
                            .arg(window.formatSize(modelData.free)).arg(window.formatSize(modelData.needed))
                        : qsTr("The system disk has only %1 free; the update needs %2. Free up some space first.")
                            .arg(window.formatSize(modelData.free)).arg(window.formatSize(modelData.needed))
                }
            }

            Repeater {
                model: updater.state === "ready" ? updater.news : []

                Kirigami.AbstractCard {
                    id: card

                    required property var modelData

                    Layout.fillWidth: true
                    contentItem: ColumnLayout {
                        Kirigami.Heading {
                            level: 3
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: card.modelData.title
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: card.modelData.summary
                        }
                        Kirigami.UrlButton {
                            url: card.modelData.link
                            text: qsTr("Read the full note")
                        }
                    }
                }
            }

            QQC2.CheckBox {
                visible: updater.state === "ready" && updater.news.length > 0
                Layout.fillWidth: true
                text: qsTr("I have read these notes and done what they ask")
                checked: window.newsRead
                onToggled: window.newsRead = checked
            }

            // --- upgrading ----------------------------------------------------------
            QQC2.ProgressBar {
                visible: updater.state === "upgrading"
                Layout.fillWidth: true
                indeterminate: true
            }

            QQC2.Label {
                visible: updater.state === "upgrading"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("You can keep working. Do not turn off the computer until the update has finished.")
            }

            // --- done -------------------------------------------------------------
            QQC2.Label {
                visible: updater.state === "done"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: {
                    const s = updater.summary;
                    if (!s.upgraded && !s.installed && !s.removed)
                        return qsTr("There was nothing to update.");
                    let t = qsTr("%1 updated, %2 new, %3 removed.").arg(s.upgraded).arg(s.installed).arg(s.removed);
                    if (s.notable.length > 0)
                        t += " " + qsTr("Includes: %1.").arg(s.notable.join(", "));
                    return t;
                }
            }

            Kirigami.InlineMessage {
                visible: updater.state === "done" && updater.summary.restart_recommended
                Layout.fillWidth: true
                type: Kirigami.MessageType.Warning
                text: qsTr("Restart soon, so the new system parts are used.")
            }

            // --- failed -----------------------------------------------------------
            Kirigami.InlineMessage {
                visible: updater.state === "failed"
                Layout.fillWidth: true
                type: Kirigami.MessageType.Error
                text: updater.error
            }

            QQC2.Label {
                visible: updater.state === "failed"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("Nothing is lost: the state before the update was saved. If something does not work, go back to it in Restore Points.")
            }

            // --- details (pacman output) ------------------------------------------
            QQC2.Button {
                id: detailsButton

                visible: updater.log.length > 0
                checkable: true
                flat: true
                icon.name: checked ? "arrow-down" : "arrow-right"
                text: qsTr("Details")
            }

            QQC2.TextArea {
                visible: detailsButton.visible && detailsButton.checked
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                readOnly: true
                wrapMode: TextEdit.NoWrap
                font.family: "monospace"
                text: updater.log
                onTextChanged: cursorPosition = length
            }

            // --- buttons ----------------------------------------------------------
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    visible: updater.state === "failed"
                    text: qsTr("Open Restore Points")
                    icon.name: "document-revert"
                    onClicked: updater.openRestorePoints()
                }
                QQC2.Button {
                    visible: updater.state === "failed"
                    text: qsTr("Try again")
                    onClicked: updater.check()
                }
                QQC2.Button {
                    visible: updater.state === "ready"
                    enabled: !window.blocked
                    text: qsTr("Update now")
                    icon.name: "system-software-update"
                    onClicked: updater.upgrade()
                }
                QQC2.Button {
                    visible: updater.state === "done" && updater.summary.restart_recommended
                    text: qsTr("Restart now")
                    icon.name: "system-reboot"
                    onClicked: updater.restart()
                }
                QQC2.Button {
                    visible: updater.state === "done"
                    text: qsTr("Close")
                    onClicked: window.close()
                }
            }
        }
    }
}
