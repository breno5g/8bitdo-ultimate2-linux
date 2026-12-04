# Design brief: u2gui

## Product

`u2gui` configures an 8BitDo Ultimate 2 Wireless (and its siblings) on Linux. Its users already know the official
**8BitDo Ultimate Software V2** for Windows: the interface follows that app's look and flow, so nothing has to be
relearned.

## Reference

The official app (WPF, 1080×780 window), version 1.16, with an Ultimate 2 Wireless connected. Values below were
measured on screenshots of a locally installed copy and read from its XAML resources (BAML); nothing from it ships in
this repository.

## Tokens

| Token | Value | Use |
|---|---|---|
| `BG` | `#171717` | window and pages |
| `TILE` | `#262626` | chips, hover of the picker glyphs |
| `TILE_HI` | `#333333` | home squares, hover of the back link |
| `LINE` | `#4C4C4C` | hover of the home squares |
| `FG` | `#FFFFFF` | primary text, current profile, slider thumbs |
| `SUBTLE` | `#BBBBBB` | device name, back links |
| `TAB_FG` | `#B7B7B7` | tab labels |
| `MUTED` | `#989898` | setting labels, home square labels, hints |
| `ROW_FG` / `ROW_LINE` / `ROW_HOVER` / `DIM` | `#A2A2A2` / `#282828` / `#454545` / `#727272` | Profiles page |
| `GLYPH` / `LEADER` | `#8B8B8B` / `#4A4A4A` | Mapping page function labels and their lines |
| `PANEL` | `#232323` | RGB and Motion panels, Settings dialog |
| `TRACK` / `SWITCH_OFF` / `KNOB_OFF` | `#2E2E2E` / `#2B2B2B` / `#AAAAAA` | slider track, switch off |
| `ACCENT` | `#80D5FF` | selection: active tab and its underline, slider fill, remapped function |
| `ACCENT_DEEP` | `#296785` | filled controls: switch on, Front/Back, active profile |
| `WARN` | `#DB9B34` | notices (the official app's orange tip text) |
| `DANGER` | `#E94141` | errors, disconnection |

Type: MiSans when installed (the official app's font), else Inter / Cantarell / Noto Sans. Device name 16 pt, tab
labels 10 pt, setting labels 11 pt, hints 9 pt.

## Structure

* **Home**: device name, the controller picture, the link icon, two grey squares (Profiles, Firmware), help (?).
* **Profiles**: back link, the three slots as rows (slot icon, name, ••• menu), backup.
* **Settings of a profile**: back link to Profiles, a tab bar of icon + label items (selected: accent icon, label and
  underline), the current profile under it; the page has the settings column on the left and the controller on the
  right. Mapping shows the picture centred with the function glyph of each button beside it (front and back
  views); clicking one opens the function picker, a page of glyphs. Sticks and Triggers use two-thumb ranges,
  Vibration a numbered stepped slider, RGB and Motion a rounded panel.
* **Firmware**: device card and version. **Settings** (gear): a dialog with General and About.

## Controller pictures

When the official app is installed (any Wine prefix, or `U2_OFFICIAL_APP`), its own renders are read from the user's
copy at run time, cached under `~/.cache/ultimate2/` and drawn under the interactive overlays. Without it (or without
Pillow) the traced vector drawing is used. The renders are never copied into the repository.

## Decisions log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Follow the official app's palette, header + tab bar and two-column pages | The user asked for an interface similar to the original |
| 2026-12-04 | Rebuilt from screenshots of the running official app: home → Profiles → settings, settings column on the left, glyph labels with leaders, picker page, gear dialog | The first pass was inferred from resources only and differed in flow and layout |
| 2026-12-04 | No Macros tab, no "Create a new profile", no firmware update | Not supported by the protocol work of this project |
| 2026-12-04 | Native window title bar instead of the official custom one | Client-side title bars in Tk break moving/resizing on Wayland |
| 2026-12-04 | Photos loaded from the user's own installed copy, vector drawing otherwise | Same look without redistributing 8BitDo's artwork |
| 2026-12-04 | Mapping page: the official app's labels (face buttons on the front view, shoulders and paddles on the back view); Home and Star clickable on the render only | Same reading as the original; Home and Star labels crossed the face buttons' leaders |
| 2026-12-04 | The settings column scrolls when the window is short | A wrapped banner or a small screen pushed the last settings out of reach |
| 2026-12-04 | Backup / Restore on the Profiles page, language in the gear's dialog, Reload in the status line | Where the official app keeps profile files and its settings |

## Open questions

* Edition colours (`_lt`, `_mm`, `_xt` renders) are not used yet: only the white render is drawn.
