/*
    SPDX-License-Identifier: GPL-3.0-or-later

    The shortcut list. Only shortcuts that work on a fresh Glassfort
    install are listed (Plasma's defaults; docs/03 "Default shortcuts").
    Keys are shown with Windows-style names ("Super" for the Windows key).
*/

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras

PlasmaExtras.Representation {
    id: popup

    // Key names as printed on a keyboard; translators use their local
    // names (German: Strg, Umschalt).
    readonly property string keySuper: i18nc("@label keyboard key, the Windows key", "Super")
    readonly property string keyAlt: i18nc("@label keyboard key", "Alt")
    readonly property string keyTab: i18nc("@label keyboard key", "Tab")
    readonly property string keyCtrl: i18nc("@label keyboard key", "Ctrl")
    readonly property string keyEsc: i18nc("@label keyboard key", "Esc")
    readonly property string keyShift: i18nc("@label keyboard key", "Shift")

    // Each section: a title and rows of [keys, action]. Keys are joined
    // with "+" and drawn as key caps.
    readonly property var sections: [
        {
            title: i18n("Start and search"),
            rows: [
                [[popup.keySuper], i18n("Open the start menu and search")],
                [[popup.keySuper, "K"], i18n("Show these shortcuts")],
                [[popup.keySuper, "L"], i18n("Lock the screen")]
            ]
        },
        {
            title: i18n("Windows"),
            rows: [
                [[popup.keyAlt, popup.keyTab], i18n("Switch between windows")],
                [[popup.keySuper, "←"], i18n("Snap the window to the left half")],
                [[popup.keySuper, "→"], i18n("Snap the window to the right half")],
                [[popup.keySuper, "↑"], i18n("Maximise the window")],
                [[popup.keySuper, "D"], i18n("Show the desktop")],
                [[popup.keySuper, "W"], i18n("Overview of all windows")]
            ]
        },
        {
            title: i18n("Apps and tools"),
            rows: [
                [[popup.keySuper, "E"], i18n("Open the file manager")],
                [[popup.keySuper, "V"], i18n("Clipboard history")],
                [[popup.keySuper, popup.keyShift, "S"], i18n("Screenshot of a region")],
                [[popup.keySuper, "."], i18n("Emoji picker")],
                [[popup.keyCtrl, popup.keyAlt, "T"], i18n("Open a terminal")],
                [[popup.keyCtrl, popup.keyShift, popup.keyEsc], i18n("System monitor")]
            ]
        }
    ]

    Layout.minimumWidth: Kirigami.Units.gridUnit * 26
    Layout.preferredWidth: Layout.minimumWidth
    Layout.minimumHeight: column.implicitHeight + Kirigami.Units.largeSpacing * 2
    Layout.preferredHeight: Layout.minimumHeight
    collapseMarginsHint: true

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // In the column (not a header) so the popup's height includes it.
        Kirigami.Heading {
            level: 1
            text: i18n("Keyboard Shortcuts")
        }

        Repeater {
            model: popup.sections

            delegate: ColumnLayout {
                id: section
                required property var modelData
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Heading {
                    level: 4
                    text: section.modelData.title
                    opacity: 0.7
                }

                Repeater {
                    model: section.modelData.rows

                    delegate: RowLayout {
                        id: row
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing

                        // Key caps, fixed width so the actions line up.
                        Row {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                            spacing: Kirigami.Units.smallSpacing / 2

                            Repeater {
                                model: row.modelData[0]

                                delegate: Row {
                                    id: keyCap
                                    required property string modelData
                                    required property int index
                                    spacing: Kirigami.Units.smallSpacing / 2

                                    PlasmaComponents.Label {
                                        visible: keyCap.index > 0
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: "+"
                                        opacity: 0.6
                                    }
                                    Rectangle {
                                        width: Math.max(height, keyLabel.implicitWidth + Kirigami.Units.smallSpacing * 3)
                                        height: keyLabel.implicitHeight + Kirigami.Units.smallSpacing
                                        radius: Kirigami.Units.cornerRadius
                                        color: Qt.alpha(Kirigami.Theme.textColor, 0.08)
                                        border.color: Qt.alpha(Kirigami.Theme.textColor, 0.25)

                                        PlasmaComponents.Label {
                                            id: keyLabel
                                            anchors.centerIn: parent
                                            text: keyCap.modelData
                                            font.weight: Font.DemiBold
                                        }
                                    }
                                }
                            }
                        }

                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: row.modelData[1]
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }
}
