# 03 – Desktop, UX and design

**Look like macOS, work like Windows.** KDE Plasma 6 is the base; Glassfort must not look like "another KDE distro". Consistency matters more than effects.

## Layout

- **Top bar** (slim): clock, control center, notifications, system tray. No global menu (Windows switchers expect menus inside the window).
- **Bottom taskbar/dock** (floating panel): pinned apps centred, running indicators, hover previews; click focuses or minimises like Windows.
- Implemented as the default layout of the Glassfort global themes (`components/glassfort-shell/layout.js`).
- Windows **float by default**. Tiling is opt-in via KWin quick tiling and custom tile layouts (`Meta+T`).

## Glassfort widgets (`glassfort-shell`)

| Widget | Requirements |
|---|---|
| Start menu | Opens with `Super`. Search field on top (apps, files, settings, assistant prompt). Grid of pinned apps. Recent files. Power menu. |
| Taskbar/dock | Pinned + running apps, previews, jump lists where available |
| Control center | Tiles for Wi-Fi, Bluetooth, volume, brightness, night light, dark mode, Do Not Disturb, screen recording |
| Snap layouts (later) | KWin script/effect: hovering the maximise button shows layout choices like Windows 11 |
| Shortcut overlay | `Super+K` or the keyboard icon in the top bar shows the important shortcuts (D-48). Later: holding `Super` shows it too (needs a KWin plugin) |

## Default shortcuts

| Shortcut | Action |
|---|---|
| `Super` | Start menu |
| `Super+E` | File manager (Dolphin) |
| `Super+K` | Shortcut overlay |
| `Super+L` | Lock screen |
| `Super+V` | Clipboard history |
| `Super+Shift+S` | Screenshot of a region (Spectacle) |
| `Super+.` | Emoji picker |
| `Super+Arrow` | Snap window |
| `Ctrl+Shift+Esc` | System monitor (Plasma's `Meta+Esc` works too; glassfort-shell ships a hidden `.desktop` file with this shortcut) |
| `Ctrl+Alt+T` | Terminal (kitty; glassfort-shell ships a hidden `.desktop` file with this shortcut, since Plasma's default comes from Konsole) |
| `Alt+Tab` | Window switcher with previews |
| Copilot key / `Super+A` | Assistant (Phase 3; `Super+A` is Plasma's "next activity" today and must be freed then) |

The Copilot key sends `Meta+Shift+F23`; KDE's shortcut recorder cannot capture F23. `glassfort-settings` ships a **keyd** config that maps it to the assistant.

## System Settings curation

- Glassfort modules: Restore Points, Updates, Assistant, Windows Apps, Appearance.
- Rarely needed modules are hidden; critical options are locked with KDE's Kiosk framework where changing them would break promises (e.g. disabling snapshots without a warning).
- Every visible option must be understandable by a Windows switcher.

## Visual language

| Element | Rule |
|---|---|
| Windows | Own decoration with round, coloured buttons (own artwork, never Apple's) |
| Effects | Blur behind panels/menus, "magic lamp" minimise, smooth animations, rounded corners |
| Accent | One accent colour drives GTK (theme `Glassfort` = adw-gtk3 with the Glassfort palette), Qt (Kvantum), kitty, KWin borders and all widgets. All of them are generated from the Plasma colour schemes. libadwaita apps take the accent from the desktop portal |
| Light/Dark | Switches automatically by time of day; manual override. Implemented with Plasma's automatic global theme switch between Glassfort and Glassfort Dark (`glassfort-theme`) |
| Fonts | UI: **Inter**; monospace: **JetBrains Mono** (both in the official Arch repositories, D-23). SF Pro is not allowed (licence). |
| Icons/cursor | One consistent icon set, our own over time |

## Default applications

| Category | Default | Offered at first boot |
|---|---|---|
| Browser | Firefox | Chromium, Brave, Chrome (Flathub) |
| Office | LibreOffice with the "Tabbed" UI | OnlyOffice; MS Office via Windows Apps |
| Mail | Thunderbird | Outlook via Windows Apps |
| Files | Dolphin (Explorer-like preset) | – |
| Others | Okular, Gwenview, Kate, Spectacle, Haruna, KeePassXC | Gaming pack (Steam), etc. |

Note: Thunderbird supports Exchange natively via EWS since version 145, but Microsoft is turning EWS off for Exchange Online. Microsoft 365 accounts need Thunderbird's Graph support; check its status before each release. Until then, Outlook via Windows Apps is the fallback.

## Corporate identity

### Name and slogan

- **Glassfort** – *Beautiful as glass. Strong as a fortress.*
- Product language: English. The name is always written `Glassfort` (capital G, one word).

### Colour palette

| Role | Name | Hex |
|---|---|---|
| Accent 1 (gradient start) | Glacier Teal | `#3DD6C6` |
| Accent 2 (gradient end) | Fort Indigo | `#4C4FE0` |
| Dark (text, dark mode background) | Midnight | `#0E1222` |
| Light (background) | Frost | `#F5F7FA` |
| Neutral | Steel | `#8B93A7` |

Teal/indigo is deliberate: it stays clearly distinct from Arch blue and KDE blue.

### Logo

- Symbol: an abstract fortress tower with **three rounded crenellations**, built from overlapping translucent frosted-glass panes, gradient teal → indigo.
- Decided (D-24): the maintainer's draft is the logo. It is redrawn as our own vector artwork (`components/glassfort-branding`) with fewer overlapping panes: crown, tower body and one front glass pane. 16–32 px use the flat monochrome variant. The raster drafts are reference only and are not shipped.
- Required variants: full-colour symbol (light and dark backgrounds), app icon (squircle, symbol ≈ 60 % of the area), flat monochrome (dark and white) for 16–32 px, horizontal and stacked lockup with the wordmark set in Inter Semibold.
- Must never resemble Arch's logo, Apple's or Microsoft's marks, or KDE's logo.

### Wallpapers

- Default: abstract frosted-glass shapes in the palette on Midnight (dark) and Frost (light), empty calm centre.
- Variants **with** centred logo: installer, website, GitHub social preview.
- Login screen (SDDM theme `glassfort`, Breeze's QML) and lock screen use the dark resp. light/dark wallpaper **without** logo, because the user picture and password field sit in the centre; the login screen shows the Glassfort lockup at the bottom while idle.
- Variants **without** logo: desktop.
- Deliver at least 3840×2160. Current state: the desktop wallpaper (light + dark, no logo) is a vector recreation of the maintainer's draft, generated in `components/glassfort-theme` and rendered to PNG at build time.

### Where the CI appears

Boot splash (Plymouth), Limine boot menu (title "Glassfort", palette colours, dark wallpaper behind a translucent Midnight menu box; `glassfort-boot-theme`), login screen, lock screen, installer, first boot, About dialog, website, docs, social previews.
