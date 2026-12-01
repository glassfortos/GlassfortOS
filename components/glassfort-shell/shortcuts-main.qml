/*
    SPDX-License-Identifier: GPL-3.0-or-later

    Keyboard shortcut overlay (docs/03-desktop-design.md): a keyboard icon
    in the top bar whose popup lists the most important shortcuts. The
    default layout (layout.js) gives it the global shortcut Super+K (a letter,
    so it works on every keyboard layout); Esc or Super+K closes it again.

    docs/03 asks for "hold Super" as the trigger. On Wayland only KWin sees
    a held modifier, so that needs a KWin plugin and is left for later.
*/

import QtQuick
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    Plasmoid.icon: "input-keyboard"
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: i18n("Keyboard Shortcuts")
    toolTipSubText: i18n("Show the most important shortcuts (Super+K)")

    preferredRepresentation: compactRepresentation
    fullRepresentation: ShortcutsPopup {}
}
