// SPDX-License-Identifier: GPL-3.0-or-later
// Screen 3: disk. Default: erase the whole disk, encrypted (docs/04). With a
// Windows on the chosen disk: install next to it (D-53), Windows shrunk to
// the size the slider gives it.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: page

    required property var plan
    property bool active: false
    readonly property string title: qsTr("Disk")
    readonly property var selected: installer.disks.find(d => d.path === plan.disk) || null
    readonly property var windows: selected ? selected.windows || null : null
    readonly property bool nextToWindows: plan.windows_size !== null && plan.windows_size !== undefined
    readonly property real gib: 1024 * 1024 * 1024
    readonly property bool shrinking: nextToWindows && windows !== null && windows.fits && plan.windows_size < Math.floor(windows.system_size / 1048576) * 1048576
    readonly property bool canContinue: plan.disk !== "" && (nextToWindows ? windows !== null && windows.fits && (!shrinking || backedUp.checked) && (!windows.bitlocker || bitlockerKey.checked) : confirm.checked)

    // A size in GB for the labels (the slider works in whole GiB).
    function gb(bytes) {
        return Math.round(bytes / gib);
    }
    // The default split: half of what can be taken from Windows.
    function defaultWindowsSize(w) {
        const mid = Math.round((w.windows_min + w.windows_max) / 2 / gib) * gib;
        return Math.min(Math.max(mid, w.windows_min), w.windows_max);
    }
    function chooseDisk(d) {
        page.edited("disk", d.path);
        const w = d.windows || null;
        // Next to Windows by default; 0 when Windows cannot make room (the
        // page then shows why and does not continue).
        page.edited("windows_size", w ? (w.fits ? page.defaultWindowsSize(w) : 0) : null);
        confirm.checked = false;
        backedUp.checked = false;
        bitlockerKey.checked = false;
    }

    signal edited(string key, var value)

    onActiveChanged: if (active)
        installer.refreshDisks()

    Connections {
        target: installer
        function onDisksChanged() {
            // Preselect the only (or first) big enough disk.
            // A disk with Windows that has room for Glassfort comes first.
            const ok = installer.disks.filter(d => d.big_enough);
            const win = ok.filter(d => d.windows && d.windows.fits);
            if (page.plan.disk === "" && ok.length > 0)
                page.chooseDisk(win.length > 0 ? win[0] : ok[0]);
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: page.nextToWindows ? qsTr("Glassfort is installed next to Windows. At every start you choose which system to use. Glassfort is encrypted, so nobody can read your files without your password – even if the computer is stolen.") : qsTr("Glassfort uses the whole disk. It is encrypted, so nobody can read your files without your password – even if the computer is stolen.")
        }

        QQC2.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListView {
                model: installer.disks
                clip: true
                spacing: Kirigami.Units.smallSpacing
                delegate: QQC2.ItemDelegate {
                    id: disk
                    required property var modelData
                    width: ListView.view.width
                    enabled: modelData.big_enough
                    highlighted: page.plan.disk === modelData.path
                    onClicked: if (page.plan.disk !== modelData.path)
                        page.chooseDisk(modelData)
                    contentItem: RowLayout {
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            source: disk.modelData.removable ? "drive-removable-media" : disk.modelData.transport === "nvme" ? "drive-harddisk-solidstate" : "drive-harddisk"
                            implicitWidth: Kirigami.Units.iconSizes.large
                            implicitHeight: implicitWidth
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            QQC2.Label {
                                text: disk.modelData.label
                                font.bold: true
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            QQC2.Label {
                                text: !disk.modelData.big_enough ? qsTr("%1 – too small (at least 40 GB)").replace("%1", disk.modelData.sizeText) : disk.modelData.windows ? qsTr("%1 · %2 · Windows is installed").replace("%1", disk.modelData.sizeText).replace("%2", disk.modelData.path) : disk.modelData.sizeText + " · " + disk.modelData.path
                                opacity: 0.7
                            }
                        }
                    }
                }
                Kirigami.PlaceholderMessage {
                    anchors.centerIn: parent
                    width: parent.width - Kirigami.Units.gridUnit * 4
                    visible: parent.count === 0
                    icon.name: "drive-harddisk"
                    text: qsTr("No disk found")
                    explanation: qsTr("Glassfort needs a disk with at least 40 GB.")
                }
            }
        }

        // --- Next to Windows (D-53) ---
        QQC2.RadioButton {
            Layout.fillWidth: true
            visible: page.windows !== null
            checked: page.nextToWindows
            text: qsTr("Install next to Windows")
            onToggled: if (checked)
                page.edited("windows_size", page.windows.fits ? page.defaultWindowsSize(page.windows) : 0)
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.gridUnit * 2
            visible: page.nextToWindows && page.windows !== null
            spacing: Kirigami.Units.smallSpacing

            // Windows cannot make room right now: a short guide (D-53).
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: page.windows !== null && !page.windows.fits
                type: Kirigami.MessageType.Warning
                text: {
                    const w = page.windows;
                    if (w === null)
                        return "";
                    switch (w.state) {
                    case "hibernated":
                        return qsTr("Windows was not shut down completely (Fast Startup or hibernation), so it cannot be made smaller safely. Start Windows, turn off “Fast startup” under Control Panel › Power Options › Choose what the power buttons do, then shut down. Afterwards start this installer again.");
                    case "dirty":
                        return qsTr("Windows wants to check its disk first. Start Windows, let it finish and shut down. Afterwards start this installer again.");
                    case "bitlocker":
                        return qsTr("The Windows drive is encrypted with BitLocker, so Glassfort cannot make it smaller. In Windows, open Disk Management, right-click drive C: and choose “Shrink Volume” to free at least 40 GB. Afterwards start this installer again.");
                    case "ok":
                        return qsTr("Windows needs most of this disk for its files: there are not 40 GB to spare. Free space in Windows or choose another disk.");
                    default:
                        return qsTr("Glassfort could not read the Windows drive. Start Windows, let it check its disk and shut down. Afterwards start this installer again.");
                    }
                }
            }

            // Only existing free space can be used: no slider.
            QQC2.Label {
                Layout.fillWidth: true
                visible: page.windows !== null && page.windows.fits && page.windows.windows_min === page.windows.windows_max
                wrapMode: Text.WordWrap
                text: page.windows === null ? "" : qsTr("Glassfort uses the free space on this disk (%1 GB). Windows stays as it is.").replace("%1", page.gb(page.windows.free))
            }

            ColumnLayout {
                Layout.fillWidth: true
                visible: page.windows !== null && page.windows.fits && page.windows.windows_min < page.windows.windows_max
                spacing: 0

                QQC2.Slider {
                    id: split
                    Layout.fillWidth: true
                    from: page.windows === null ? 0 : Math.ceil(page.windows.windows_min / page.gib)
                    to: page.windows === null ? 0 : Math.floor(page.windows.windows_max / page.gib)
                    stepSize: 1
                    snapMode: QQC2.Slider.SnapAlways
                    value: page.nextToWindows ? Math.round(page.plan.windows_size / page.gib) : from
                    onMoved: page.edited("windows_size", Math.min(Math.max(value * page.gib, page.windows.windows_min), page.windows.windows_max))
                    Accessible.name: qsTr("Size of Windows")
                }
                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label {
                        text: qsTr("Windows: %1 GB").replace("%1", page.nextToWindows ? page.gb(page.plan.windows_size) : 0)
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    QQC2.Label {
                        font.bold: true
                        text: page.windows === null || !page.nextToWindows ? "" : qsTr("Glassfort: %1 GB").replace("%1", page.gb(page.windows.system_size - page.plan.windows_size + page.windows.after))
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                    text: page.windows === null ? "" : qsTr("Windows uses %1 GB for its files now and keeps at least 10 GB free.").replace("%1", page.gb(page.windows.windows_min) - 10)
                }
            }

            QQC2.CheckBox {
                id: backedUp
                Layout.fillWidth: true
                visible: page.shrinking
                text: qsTr("My files in Windows are backed up")
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: page.shrinking
                wrapMode: Text.WordWrap
                font: Kirigami.Theme.smallFont
                text: qsTr("Windows is made smaller to make room. This is safe in almost every case, but a power cut at the wrong moment can damage it.")
            }

            QQC2.CheckBox {
                id: bitlockerKey
                Layout.fillWidth: true
                visible: page.windows !== null && page.windows.bitlocker && page.windows.fits
                text: qsTr("I have my BitLocker recovery key")
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: bitlockerKey.visible
                wrapMode: Text.WordWrap
                font: Kirigami.Theme.smallFont
                text: qsTr("Windows is encrypted with BitLocker. When Glassfort sets up Secure Boot, Windows asks for its recovery key once at the next start. You find it at aka.ms/myrecoverykey or on a printout from when BitLocker was turned on.")
            }
        }

        QQC2.RadioButton {
            id: eraseChoice
            Layout.fillWidth: true
            visible: page.windows !== null
            checked: !page.nextToWindows
            text: qsTr("Erase the disk, including Windows")
            onToggled: if (checked)
                page.edited("windows_size", null)
        }

        QQC2.CheckBox {
            id: confirm
            Layout.fillWidth: true
            visible: !page.nextToWindows
            enabled: page.plan.disk !== ""
            text: qsTr("Erase everything on this disk and install Glassfort")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: confirm.checked && confirm.visible
            type: Kirigami.MessageType.Warning
            text: qsTr("All files, programs and systems on %1 will be deleted.").replace("%1", page.plan.disk)
        }

        QQC2.CheckBox {
            Layout.fillWidth: true
            checked: page.plan.encrypt
            text: qsTr("Encrypt the disk (recommended)")
            onToggled: {
                page.edited("encrypt", checked);
                if (!checked)
                    page.edited("tpm", false);
            }
        }

        // Only with a TPM 2.0 and firmware in setup mode: TPM unlock needs
        // the Secure Boot the installer sets up (docs/02 "Encryption").
        QQC2.CheckBox {
            id: tpm
            Layout.fillWidth: true
            visible: installer.tpmAvailable && page.plan.encrypt
            checked: page.plan.tpm
            text: qsTr("Unlock automatically with the computer's security chip (TPM)")
            onToggled: page.edited("tpm", checked)
        }
        QQC2.Label {
            Layout.fillWidth: true
            visible: tpm.visible
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: qsTr("You no longer type the disk password at start, as long as Secure Boot stays on. If the disk is taken out of this computer, it stays locked. Your password and the recovery key keep working.")
        }
    }
}
