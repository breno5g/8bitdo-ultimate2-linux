# Design brief: u2gui

## Product

`u2gui` configures an 8BitDo Ultimate 2 Wireless (and its siblings) on Linux. Its users already know the official
**8BitDo Ultimate Software V2** for Windows: the interface follows that app's look and flow, so nothing has to be
relearned.

## Reference

The official app (WPF, 1080×780 window). Values below were read from its XAML resources (BAML) and screenshots of a
locally installed copy; nothing from it ships in this repository.

## Tokens

| Token | Value | Use |
|---|---|---|
| `BG` | `#171717` | window and pages |
| `TILE` | `#262626` | raised surfaces: tabs hover, chips, value boxes |
| `TILE_HI` | `#333333` | buttons, hover of raised surfaces |
| `LINE` | `#4C4C4C` | slider tracks, separators, callout leaders |
| `FG` | `#FFFFFF` | primary text |
| `SUBTLE` | `#BBBBBB` | titles of the official app (device name, tab labels) |
| `MUTED` | `#989898` | setting labels, hints |
| `ACCENT` | `#80D5FF` | selection: active tab, slider fill, focused part |
| `ACCENT_DEEP` | `#296785` | filled controls: switch on, primary button, selected callout |
| `WARN` | `#DB9B34` | notices (the official app's orange tip text) |
| `DANGER` | `#E94141` | errors, disconnection |

Type: MiSans when installed (the official app's font), else Inter / Cantarell / Noto Sans. Device name 16 pt, tab
labels 10 pt, setting labels 11 pt, hints 9 pt.

## Structure

* **Home**: device name, battery and link, the controller picture, two large buttons (Customise, Profile) and a
  status line.
* **Settings**: a fixed header (back square, current profile, profile slots) with a tab bar of icon + label items
  (selected: accent icon, label and underline); below it the page: the controller picture on the left, the
  settings column on the right. The Buttons page shows the picture centred with a callout per button.

## Controller pictures

When the official app is installed (any Wine prefix, or `U2_OFFICIAL_APP`), its own renders are read from the user's
copy at run time, cached under `~/.cache/ultimate2/` and drawn under the interactive overlays. Without it (or without
Pillow) the traced vector drawing is used. The renders are never copied into the repository.

## Decisions log

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Follow the official app's palette, header + tab bar and two-column pages | The user asked for an interface similar to the original |
| 2026-12-04 | Native window title bar instead of the official custom one | Client-side title bars in Tk break moving/resizing on Wayland |
| 2026-12-04 | Photos loaded from the user's own installed copy, vector drawing otherwise | Same look without redistributing 8BitDo's artwork |
| 2026-12-04 | Buttons page: callout leaders only for the selected or pressed button | 22 leaders at once crossed over the picture and could not be followed |
| 2026-12-04 | Settings columns and the lower half of the Buttons page scroll when the window is short | A wrapped banner or a small screen pushed the last settings out of reach |
| 2026-12-04 | Backup / Restore on the Profile page, language selector and Reload in the status line | The official app keeps the home page to the controller and its two actions |

## Open questions

* Edition colours (`_lt`, `_mm`, `_xt` renders) are not used yet: only the white render is drawn.
