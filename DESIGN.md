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
| `SUBTLE` | `#BBBBBB` | device name, back links, tab labels, current profile, vibration numbers |
| `MUTED` | `#989898` | setting labels, home square labels, hints |
| `ROW_FG` / `ROW_LINE` / `ROW_HOVER` / `DIM` / `DOTS` | `#A2A2A2` / `#282828` / `#454545` / `#727272` / `#515151` | Profiles page (rows drawn at 60 %) |
| `GLYPH` / `LEADER` | `#8B8B8B` / `#4A4A4A` | Mapping page function labels and their lines |
| `PANEL` | `#232323` | RGB and Motion panels |
| `DIALOG_BG` / `DIALOG_FG` / `DIALOG_LINE` | `#212121` / `#D3D3D3` / `#707070` | Settings dialog (over the window dimmed to 40 %) |
| `CARD_LINE` | `#5C5C5C` | Firmware page: border of a device card that is not selected |
| `TRACK` / `SWITCH_OFF` / `KNOB_OFF` | `#2E2E2E` / `#2B2B2B` / `#AAAAAA` | slider track, switch off |
| `ACCENT` | `#80D5FF` | selection: active tab and its underline, slider fill, remapped function |
| `ACCENT_DEEP` | `#296785` | filled controls: switch on, Front/Back, active profile |
| `WARN` | `#DB9B34` | notices (the official app's orange tip text) |
| `DANGER` | `#E94141` | errors, disconnection |
| `MACRO_DOTS` / `MENU_FG` | `#5D5D5D` / `#ADADAD` | Macros tab: ••• of a library macro; labels and icons of the popup menus |
| `NAME_BTN` / `NAME_HINT` | `#2E2E2E` / `#BFBFBF` | macro name page: buttons and field line; placeholder |
| `MACRO_BTN` / `MACRO_INK` | `#313131` / `#A8A8A8` | macro dialogs' buttons, drawn Start; mode dropdown, empty-row hint |
| `BTN_OFF` / `BTN_OFF_FG` / `DIALOG_OK` / `CHECK_RING` | `#2B2B2B` / `#545454` / `#B1B1B1` / `#1B1B1B` | Cancel; Clear and Save with nothing to do; OK / Yes labels; ring inside the checkbox |
| `FIELD_LINE` / `FIELD_UNIT` | `#9B9B9B`+`#8E8E8E` / `#E5E5E5` | macro editor time fields: 2 px line, "ms" (read-only digits in `MUTED`) |
| `RECORD` / `DELETE` | dicts | Start / Stop and Delete drawn when the official pictures (English words) do not fit the language |
| `RGB_FG` / `RGB_LABEL` / `RGB_HINT` | `#A7A7A7` / `#D2D2D2` / `#747474` | RGB tab: panel labels, inactive tab, effect list; # / R / G / B labels and the speed; "Hold Ctrl" hint |
| `RGB_OFF` / `RGB_KNOB` | `#000000` / `#50B3E3` | RGB tab: the rings with the LEDs off; the speed slider's round thumb |

Type: Arial, which is what the official app draws with under Wine (Liberation Sans or Arimo on Linux, same metrics),
in pixel sizes read from its BAML: device name 22 px, current profile 20 px, setting labels 19 px, back labels 16 px,
range numbers 16 px, tab labels 14 px.

Shapes: rounded corners are true arcs; pills, switches, slider thumbs, the stick disks, trigger arcs, the Front /
Back buttons and the RGB tab's LED rings, wheel and bar are drawn antialiased with Pillow (Tk canvases draw jagged
shapes), plain canvas shapes without it.

## Structure

* **Home**: device name, the controller picture, the link icon, two grey squares (Profiles, Firmware), help (?).
* **Profiles**: back link, the three slots as rows (slot icon, name, ••• menu), backup.
* **Settings of a profile**: back link to Profiles, a tab bar of icon + label items (selected: accent icon, label and
  underline), the current profile under it; the page has the settings column on the left and the controller on the
  right. Mapping shows the picture centred with the function glyph of each button beside it (front and back
  views); clicking one opens the function picker, a page of glyphs. On an Ultimate 2, L4 / R4 / PL / PR also get
  a "Press several at once" switch there: the marked functions in `ACCENT`, the combination under the grid, OK /
  Cancel; their labels show up to three functions and a `+N` chip. Sticks and Triggers use two-thumb ranges,
  Vibration a numbered stepped slider, RGB and Motion a rounded panel.
* **Macros** (second tab, Ultimate 2 only): the Mapping picture 128 px to the right; a click on a button lists the
  macro library beside it ("Create a new macro", the macros with a ••• popup: Activate/Deactivate, Rename, Copy,
  Delete). Buttons that play a macro show M1…M4. A name page asks for names; the editor has the mode dropdown, the
  interval fields, the uniform time, Start/Stop recording from the controller, the row of press/release chips with
  their times, Clear and Save. Dialogs over the dimmed window confirm deletion and report the four-macro limit and
  failed saves; a ring turns while a macro is written.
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
| 2026-12-04 | No Macros tab, no "Create a new profile", no firmware update (Macros: see 2026-12-06) | Not supported by the protocol work of this project |
| 2026-12-04 | Native window title bar instead of the official custom one | Client-side title bars in Tk break moving/resizing on Wayland |
| 2026-12-04 | Photos loaded from the user's own installed copy, vector drawing otherwise | Same look without redistributing 8BitDo's artwork |
| 2026-12-04 | Mapping page: the official app's labels (face buttons on the front view, shoulders and paddles on the back view); Home and Star clickable on the render only | Same reading as the original; Home and Star labels crossed the face buttons' leaders |
| 2026-12-04 | The settings column scrolls when the window is short | A wrapped banner or a small screen pushed the last settings out of reach |
| 2026-12-04 | Backup / Restore on the Profiles page, language in the gear's dialog, Reload in the status line | Where the official app keeps profile files and its settings |
| 2026-12-04 | Pixel parity pass: every page measured against screenshots and a recording of the official app reacting to a real controller, then checked by a blind reviewer (see `docs/PARIDADE.md`) | "Not 1:1": the user compared both side by side |
| 2026-12-04 | Arial instead of MiSans | The official app shows Arial under Wine, which is what users compare with |
| 2026-12-04 | Live overlays copied from the recording: fixed-size stick disks with the value beside the cursor, trigger arcs with the cursor climbing them, vibration rings; no press highlights on the settings pages | Same behaviour as the official app |
| 2026-12-04 | The picker shows the official 18 functions; the others this app offers sit behind "More functions" (opened by itself when the button already has one) | Same page as the official app without losing functions |
| 2026-12-04 | Device details (path, mode, edition) moved from the Firmware page to the About tab | The official Firmware page shows only the cards and the version |
| 2026-12-06 | Macros tab, copied from the official one (supersedes "No Macros tab") | The macro protocol is now known (`docs/PROTOCOL.md`) |
| 2026-12-06 | Macro library kept on this computer (`$XDG_DATA_HOME/ultimate2/macros/*.json`); macros on the controller that it lacks are added on read | Same model as the official `Config/MacroData`, whose macros live outside the controller too |
| 2026-12-06 | "Macro name", "A macro with this name already exists" and "controller" instead of the official "Profile name", "Profile already exists" and "keyboard" | The official words are copied from other pages and mislead |
| 2026-12-06 | Activating a macro on an empty profile makes it a custom profile | A macro needs an enabled slot, as with any other change |
| 2026-12-06 | The ••• and mode menus drawn as panels (`widgets.Popup`) | Tk menus cannot have the official 42–44 px rows with icons on the right |
| 2026-12-06 | Editor number fields grow with their digits; the next label follows | Measured rule of the official fields (line = digits + 26 px) |
| 2026-12-06 | Start lit on an empty macro or under the pointer, Stop under the pointer; recording stops at 200 steps | Measured on the official editor; the official app keeps 200 steps |
| 2026-12-06 | The editor shows the last step's time as a last field when it lasts; "uniform time" is checked when all times are equal; an edited macro's Save goes straight back to the tab (a new one shows Save in blue first); OK without a name says so | Measured on the official editor (a library macro stores only its steps) |
| 2026-12-06 | List titles use the official key names (R, L, R2, L2, SELECT, START, PR, PL); M1…M4 in a condensed face when one is installed | Same reading as the official tab |
| 2026-12-06 | RGB tab copied from the official one: Default / Custom tabs, effect list, Sync left/right, LED rings picked by click and Ctrl, the official colour editor (presets, wheel, hex / R / G / B, Dark–Light bar) | The user asked for the official tab ("igual ao oficial") |
| 2026-12-06 | The effects keep a Background row beside Color | The user asked to keep the background colours, which the official tab cannot edit |
| 2026-12-06 | Custom rings show each LED's colour, the picked ones with an `ACCENT` rim, instead of the official two blues | The user wants to see the colour change on the preview while dragging; a white rim vanished on the white render |
| 2026-12-06 | A drag on the wheel or the bar previews, the release writes; the panel changes in place during a drag | The user asked for it; rebuilding the panel on every motion made it blink and lost the drag |
| 2026-12-06 | LED rings drawn as Pillow pictures under invisible Tk arcs (the arcs keep the clicks) | Tk draws thick arcs jagged; the user found them ugly |
| 2026-12-06 | "Off" / "Desligado" instead of the official "Close" in the effect list | "Close" is a wrong translation in the official app |
| 2026-12-06 | Profiles ••• menu in the official panel (`widgets.Popup`, its icons); "Move to Profile N" moves (the original is emptied) and "Copy to Profile N" duplicates, macros included; Delete empties the slot after a yes; replacing a custom profile asks first; "Restore defaults" dropped | The user asked for a real move and copy; the official "Move" copies and its "Copy" saves to a PC list this app does not have |
| 2026-12-06 | App icon (`packaging/ultimate2.svg` and its AppImage / Flatpak copies): a white front-view controller on a `BG` tile, `ACCENT` LED rings around the sticks, original drawing (no 8BitDo artwork); picked over a "controller + sliders badge" and an "LED rings only" option, rings made a bit smaller after the pick | The old lilac / green / red icon used no colour of the app and blurred at 16–32 px; the user picked this direction |
| 2026-12-06 | Button combos (upstream PR #24) on L4 / R4 / PL / PR of an Ultimate 2: a "Press several at once" switch on the picker, adapted from the official HitBox 2 multiple mapping (switch, OK / Cancel); with it on, a click marks or unmarks (accent glyph and dot), Home, Null and "More functions" are dimmed or hidden, the combination shows under the grid in the protocol's order, OK writes it (blue only with one or more), Cancel or Back drop it; turning the switch off drops the marks; a stored combo opens with the switch on | The PR worked on hardware; the user approved the proposal (mockups over our own pages) |
| 2026-12-06 | Combo labels: up to three glyphs joined by "+" and a `TILE` chip "+N", growing away from the leader; the Mapping canvases got room for them (`MAP_ROOM`); the Macros tab shows the first glyph and the chip (`CALLOUT_ROOM` 140, short of its list) | A bare "+3" read as a button name; the Macros tab's right labels sit near the window's edge |
| 2026-12-06 | OK left of Cancel on the combo picker (the mockup had them the other way) | The app's other dialogs (macro name, confirmations) put the confirming button first |
| 2026-12-06 | A button with a macro keeps showing M1… even when its mapping is a combo | Tested on hardware: the macro replaces the button's mapping, a combo included (`docs/PROTOCOL.md`) |

## Open questions

* Edition colours (`_lt`, `_mm`, `_xt` renders) are not used yet: only the white render is drawn.
