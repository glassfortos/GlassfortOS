// SPDX-License-Identifier: GPL-3.0-or-later
// Done: show the recovery key once (docs/04, screen 4), then restart.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: page

    property string recoveryKey: ""
    // glassfort-install's result: "enrolled", "setup-mode-off", "no-uefi"
    property string secureBoot: ""
    // TPM unlock: "pending" (set up at the first start), "no-secure-boot", ""
    property string tpm: ""

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing * 2
        spacing: Kirigami.Units.largeSpacing * 2

        Item {
            Layout.fillHeight: true
        }
        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            source: "emblem-success"
            implicitWidth: Kirigami.Units.iconSizes.huge
            implicitHeight: implicitWidth
        }
        Kirigami.Heading {
            Layout.alignment: Qt.AlignHCenter
            level: 1
            text: qsTr("Glassfort is installed")
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.recoveryKey !== ""
            spacing: Kirigami.Units.largeSpacing

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: qsTr("This is your recovery key. If you ever forget your disk password, it is the only way to get to your files. Write it down or take a photo and keep it somewhere safe – it is shown only now.")
            }
            QQC2.TextArea {
                Layout.fillWidth: true
                readOnly: true
                wrapMode: TextEdit.WrapAnywhere
                horizontalAlignment: TextEdit.AlignHCenter
                font.family: "JetBrains Mono"
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.3
                text: page.recoveryKey
            }
            QQC2.CheckBox {
                id: saved
                text: qsTr("I have written down my recovery key")
            }
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.secureBoot === "enrolled"
            type: Kirigami.MessageType.Positive
            text: qsTr("Secure Boot is set up with Glassfort's own keys. It turns on when the computer restarts.")
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.secureBoot === "setup-mode-off"
            type: Kirigami.MessageType.Information
            text: qsTr("Secure Boot is off. Glassfort works without it. To turn it on later, choose \"Reset to Setup Mode\" or \"Clear Secure Boot keys\" in the firmware settings, start Glassfort and run \"sudo glassfort-secureboot-enable\" in a terminal.")
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.tpm === "pending"
            type: Kirigami.MessageType.Positive
            text: qsTr("At the first start you type the disk password once more; after that the security chip (TPM) unlocks the disk.")
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.tpm === "no-secure-boot"
            type: Kirigami.MessageType.Information
            text: qsTr("Automatic unlocking with the TPM was not set up, because it needs Secure Boot. You can set it up later with \"sudo glassfort-tpm-enable\".")
        }

        Item {
            Layout.fillHeight: true
        }
        QQC2.Button {
            Layout.alignment: Qt.AlignHCenter
            highlighted: true
            icon.name: "system-reboot"
            text: qsTr("Restart now")
            enabled: page.recoveryKey === "" || saved.checked
            onClicked: installer.reboot()
        }
        QQC2.Label {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Remove the USB stick when the computer turns off.")
            opacity: 0.7
        }
    }
}
