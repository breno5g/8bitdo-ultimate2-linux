"""Colours, fonts, timings and controller skins of the interface.

Values that other modules read at call time (``FAMILY``, ``AUTOSAVE_MS``, ``POLL_MS``, ``FRAME_MS``, ``RETRY_MS``) are
always accessed as ``theme.NAME`` so they can be changed in one place (and patched in tests).
"""
import tkinter.font as tkfont

# palette of the official 8BitDo Ultimate Software V2 (see DESIGN.md)
BG, TILE, TILE_HI, LINE, FG, MUTED, ACCENT, DANGER, WARN = (
    "#171717", "#262626", "#333333", "#4c4c4c", "#ffffff", "#989898", "#80d5ff", "#e94141", "#db9b34")
SUBTLE = "#bbbbbb"               # the official app's titles: device name
ACCENT_DEEP = "#296785"          # filled controls: switch on, selected Front/Back, active profile
GLYPH, LEADER = "#8b8b8b", "#4a4a4a"   # Buttons page function glyphs and leaders
ROW_FG, ROW_LINE, ROW_HOVER, DIM, DOTS = "#a2a2a2", "#282828", "#454545", "#727272", "#515151"   # Profiles page
CARD_LINE = "#5c5c5c"            # Firmware page: the border of a device card that is not selected
DIALOG_BG, DIALOG_FG, DIALOG_LINE = "#212121", "#d3d3d3", "#707070"   # the Settings dialog
PANEL, TRACK, SWITCH_OFF, KNOB_OFF = "#232323", "#2e2e2e", "#2b2b2b", "#aaaaaa"
LINK = "#a1a1a1"                 # the home page's link icon
BODY_FILL, SEL_FILL = "#212121", "#1f3a48"
DISABLED_FILL = "#1c1c1c"
CALLOUT_FILL, CALLOUT_LINE, CALLOUT_DOT = TILE, LINE, ACCENT

# timings (ms) and the ripple duration (s)
AUTOSAVE_MS, POLL_MS, FRAME_MS = 400, 2500, 33
RETRY_MS = 3000                  # next read attempt while the controller does not answer
TOOLTIP_MS = 500
PULSE = 0.35

FAMILY = "Sans"          # replaced at startup by pick_family()
# the official app as it runs under Wine draws its text in Arial (Liberation Sans / Arimo on Linux)
PREFERRED_FAMILIES = ("Liberation Sans", "Arimo", "Arial", "Noto Sans", "DejaVu Sans")


def pick_family(root):
    """Nicest installed UI font (fallback: Tk's generic "Sans")."""
    return next((f for f in PREFERRED_FAMILIES if f in tkfont.families(root)), "Sans")


def font(size, weight="normal"):
    return (FAMILY, size, weight)


SCALE = 1.0              # UI scale, set at startup (App.s): the official app's pixels are multiplied by it


def px(n, weight="normal"):
    """Font ``n`` pixels tall in the official app (its sizes are in pixels), at the UI scale."""
    return (FAMILY, -max(1, round(n * SCALE)), weight)


# LED theme names shown in the UI (protocol values: see ultimate2.protocol.THEMES)
THEME_NAMES = {2: "Dinâmico", 3: "Roda", 4: "Personalizado", 5: "Desligado"}

# controller skins: body gradient (top, middle, bottom) and (fill, outline, label) per button role
LINE_FG = "#e8e8e8"
SKINS = {
    # outline drawing in the style of the controller diagrams: light strokes on the background, no fills
    "line": dict(name="Linhas", line_art=True, glow=None, body=(BG, BG, BG), line=LINE_FG, detail="#6b6b6b",
                 well=BG, led_off="#4a4a4a", btn=(BG, LINE_FG, LINE_FG), face=(BG, LINE_FG, LINE_FG),
                 dpad=(BG, BG, LINE_FG), stick=(BG, LINE_FG, LINE_FG), shoulder=(BG, LINE_FG, LINE_FG),
                 trigger=(BG, LINE_FG, LINE_FG), home=(BG, LINE_FG, LINE_FG)),
    "dark": dict(name="Preto", glow="#4b2f9a", body=("#2c2c2c", "#232323", "#1a1a1a"), line="#6a6a6a", well="#161616",
                 led_off="#3a3a3a", btn=("#2e2e2e", "#808080", FG), face=("#2e2e2e", "#808080", FG),
                 dpad=("#2e2e2e", "#2e2e2e", FG), stick=("#1e1e1e", "#5a5a5a", FG), shoulder=("#2e2e2e", "#808080", FG),
                 trigger=("#262626", "#6a6a6a", FG), home=("#2e2e2e", "#808080", FG)),
    # colours sampled from a photo of the edition: pale mauve-pink fading to dark mauve, white shoulders and
    # ABXY with red letters, black d-pad and sticks, a pink heart on Home
    "lilac": dict(name="Rosa", glow="#6a3a5e", body=("#e2d0de", "#ab97ab", "#6f5a73"), line="#5e4a62", well="#241b26",
                  led_off="#4a3a4e", btn=("#e6d9e2", "#9a8597", "#4a3550"), face=("#fdf9fb", "#c4afbd", "#a3122a"),
                  dpad=("#2c2c30", "#2c2c30", FG), stick=("#2a2a2e", "#46464c", FG),
                  shoulder=("#f7f2f5", "#c3b1bd", "#4a3550"), trigger=("#ece3e9", "#b6a2b1", "#4a3550"),
                  home=("#e9a8c6", "#c27a9e", "#ffffff")),
}
# controller edition (the app's m_ControllerColor) -> skin; 3 is the lilac edition with red stick rings
EDITION_SKINS = {3: "lilac"}
DEFAULT_SKIN = "line"            # editions without a skin of their own
