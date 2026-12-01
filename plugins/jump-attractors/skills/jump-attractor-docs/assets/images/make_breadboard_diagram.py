"""make_breadboard_diagram.py
---------------------------------------------------------------------------
Draws images/breadboard-layout.svg: a top-down picture of the BB400
breadboard showing exactly which hole every Nano pin, resistor leg, jumper
and outside wire goes into, plus a numbered build list.

Why a script: the board has 400 holes, so drawing them by hand would be
slow and easy to get wrong. To move a part, change its row/column in the
LAYOUT section below and run:
    python images/make_breadboard_diagram.py
The SVG it makes is plain text and opens in any browser.

Breadboard words used here:
  row     1-30, along the long side. The 5 holes a-e in one row are joined
          inside the board, and so are f-j. The middle channel separates them.
  column  a-e (top half) and f-j (bottom half).
  rails   the long strips along each edge, for + and - (ground).
---------------------------------------------------------------------------
"""
import os
import subprocess
import sys
from html import escape

# ----- Project name (shown in the drawing's title) -----
PROJECT_NAME = "My Project"   # <-- this project's name

# ----- Drawing size -------------------------------------------------------------
PITCH = 26                      # pixels between holes (real board: 0.1")
FIRST_ROW_X = 140               # x of row 1
COLUMN_Y = {"a": 220, "b": 246, "c": 272, "d": 298, "e": 324,
            "f": 402, "g": 428, "h": 454, "i": 480, "j": 506}
TOP_PLUS, TOP_MINUS = 150, 176          # top rails: + on the outside, - inside
BOTTOM_MINUS, BOTTOM_PLUS = 584, 610    # bottom rails: - inside, + on the outside
RAIL_Y = {"top+": TOP_PLUS, "top-": TOP_MINUS, "bottom-": BOTTOM_MINUS, "bottom+": BOTTOM_PLUS}

RED, BLACK, BLUE, ORANGE = "#d32f2f", "#222", "#1e63d6", "#e08a00"


def x(row):
    return FIRST_ROW_X + (row - 1) * PITCH


def hole(spot):
    """'c12' -> (x, y) of row 12 column c. 'bottom-:21' -> the bottom - rail beside row 21."""
    if ":" in spot:
        rail, row = spot.split(":")
        return x(int(row)), RAIL_Y[rail]
    return x(int(spot[1:])), COLUMN_Y[spot[0]]


# ----- LAYOUT: where everything goes ---------------------------------------------
NANO_ROWS = range(1, 16)       # Nano pins in rows 1-15, USB end hanging off past row 1
NANO_TOP_COLUMN, NANO_BOTTOM_COLUMN = "c", "g"
NANO_TOP_PINS = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]
NANO_BOTTOM_PINS = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]

# The Nano pins this project uses (settings.h): touch D8 + D4, magnet D2, LEDs D3.
# They were picked because they sit at the end of the Nano next to the free
# rows, so every part plugs in right beside its pin with no long jumpers.
USED_PINS = ("5V", "GND", "D2", "D3", "D4", "D8")

# Every part below has a build step (matching BUILD_STEPS) and a name. The SVG
# tags each part with them, so the 3D viewer's Breadboard page can show a
# tooltip on hover and add the parts one step at a time.

# Jumper wires on the board: (step, name, from, to, color, how far the wire bows out)
JUMPERS = [
    (2, "Red jumper: Nano 5V (a12) → top + rail", "a12", "top+:12", RED, 14),
    (2, "Black jumper: Nano GND (j12) → bottom − rail", "j12", "bottom-:12", BLACK, 0),
    (3, "Red jumper across row 21: top + rail ↔ bottom + rail", "top+:21", "bottom+:21", RED, 0),
    (8, "Black jumper: MOSFET source (j19) → bottom − rail", "j19", "bottom-:19", BLACK, 0),
]

# Resistors: (step, name, from, to, color bands, BOM number, label)
RESISTORS = [
    (4, "1 MΩ resistor (#4): D8 (i5) ↔ D4 (i9), the touch sensor", "i5", "i9",
     ["#6d3b1f", "#111", "#2e8b3a"], "4", "1 MΩ"),
    (6, "220 Ω resistor (#7): D2 (h11) → magnet MOSFET gate row (h17)", "h11", "h17",
     ["#c62828", "#c62828", "#6d3b1f"], "7", "220 Ω"),
    (8, "10 kΩ pull-down (#8): gate row (j17) → bottom − rail", "j17", "bottom-:17",
     ["#6d3b1f", "#111", "#ef6c00"], "8", "10 kΩ"),
]

NANO_STEP = 1
MOSFET_STEP = 7
MOSFET_ROWS = (17, 18, 19)     # gate, drain, source, legs in column f
DIODE_STEP = 9
DIODE = ("j18", "bottom+:18")  # plain end in the drain row, stripe end in the outer + rail
DIODE_BADGE_ROW = 20

# Wires that leave the board: (step, name, hole, color, label, label height)
OFF_BOARD = [
    (4, "Foil wire (orange): D4 → the copper foil triangle", "j9", ORANGE,
     "To the copper foil triangle (orange, keep it short)", 676),
    (5, "LED gate wire (blue): D3 → the LED MOSFET on the dish", "j10", BLUE,
     "To the LED MOSFET's gate, on the dish (#2)", 702),
    (10, "Electromagnet − wire → the MOSFET's drain row (h18)", "h18", BLACK,
     "To the electromagnet's − wire (#1)", 728),
    (10, "Electromagnet + wire → bottom + rail", "bottom+:22", RED,
     "To the electromagnet's + wire (#1)", 754),
    (11, "Ground link: bottom − rail → LED wiring hub −", "bottom-:24", BLACK,
     "To the LED wiring hub −  (ground link)", 780),
    (12, "Converter +5 V out (#9) → bottom + rail", "bottom+:26", RED,
     "From the converter's +5 V out (#9)", 806),
    (12, "Converter − out, 0 V (#9) → bottom − rail", "bottom-:27", BLACK,
     "From the converter's − out, 0 V (#9)", 832),
]

# The build list. Lines starting with spaces belong to the step above them.
BUILD_STEPS = [
    "Nano (N): pins in columns c and g, rows 1–15, USB end hanging off past row 1.",
    "   Check: row 10 column g must be D3, and row 12 column c must be 5V.",
    "Red jumper a12 → top + rail. Black jumper j12 → bottom − rail.",
    "Red jumper straight across row 21: top + rail ↔ bottom + rail.",
    "1 MΩ (#4) from i5 (D8) to i9 (D4). Foil wire into j9.",
    "LED gate wire (to the LED MOSFET on the dish) into j10 (D3).",
    "220 Ω (#7) from h11 (D2) to h17.",
    "Magnet MOSFET (#2): legs in f17 (G), f18 (D), f19 (S),",
    "   metal tab toward the middle channel, printed side facing the j side.",
    "10 kΩ (#8) from j17 → bottom − rail. Black jumper j19 → bottom − rail.",
    "Diode (#3): plain end in j18, striped end in the outer bottom + rail.",
    "Electromagnet − wire → h18. Electromagnet + wire → bottom + rail.",
    "Ground link wire: bottom − rail → LED wiring hub −.",
    "Converter +5 V → bottom + rail, converter − → bottom − rail.",
    "   Rows 22–30 stay free for future additions.",
]

# ----- Drawing helpers -------------------------------------------------------------
parts = []


def add(svg):
    parts.append(svg)


def begin_part(step, name):
    """Start a group for one part, tagged with its build step and name (the <title> is a
    plain hover label when the SVG is opened on its own)."""
    add(f'<g class="bb-part" data-step="{step}" data-name="{escape(name)}"><title>{escape(name)}</title>')


def end_part():
    add('</g>')


def dot(px, py, color):
    add(f'<circle cx="{px}" cy="{py}" r="4.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>')


def badge(px, py, text, color="#222"):
    size = 11 if len(text) < 2 else 12
    add(f'<g><circle cx="{px}" cy="{py}" r="{size}" fill="{color}" stroke="#fff" stroke-width="2"/>'
        f'<text x="{px}" y="{py + 4}" text-anchor="middle" fill="#fff" font-size="11" font-weight="bold">{text}</text></g>')


def wire(a, b, color, bow=0):
    (x1, y1), (x2, y2) = hole(a), hole(b)
    if x1 == x2:          # straight up/down, bowing sideways to hop over a rail
        d = f"M{x1} {y1} C{x1 + bow} {y1 + (y2 - y1) * 0.3}, {x2 + bow} {y1 + (y2 - y1) * 0.7}, {x2} {y2}"
    else:                 # along the board, dipping toward the bottom edge
        d = f"M{x1} {y1} C{x1} {y1 + bow}, {x2} {y2 + bow}, {x2} {y2}"
    add(f'<path d="{d}" stroke="transparent" stroke-width="14" fill="none"/>')   # easy to point at
    add(f'<path d="{d}" stroke="{color}" stroke-width="4" fill="none" stroke-linecap="round"/>')
    dot(x1, y1, color)
    dot(x2, y2, color)


def resistor(a, b, bands, bom, label):
    (x1, y1), (x2, y2) = hole(a), hole(b)
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="transparent" stroke-width="14"/>')
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#999" stroke-width="2.5"/>')
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    horizontal = y1 == y2
    w, h = (26, 11) if horizontal else (11, 26)
    add(f'<rect x="{cx - w / 2}" y="{cy - h / 2}" width="{w}" height="{h}" rx="4" fill="#e3cf9f" stroke="#8a7650"/>')
    for i, color in enumerate(bands):
        offset = -6 + i * 5
        if horizontal:
            add(f'<rect x="{cx + offset - 1.5}" y="{cy - h / 2}" width="3" height="{h}" fill="{color}"/>')
        else:
            add(f'<rect x="{cx - w / 2}" y="{cy + offset - 1.5}" width="{w}" height="3" fill="{color}"/>')
    dot(x1, y1, "#999")
    dot(x2, y2, "#999")
    if horizontal:
        add(f'<text x="{cx}" y="{cy + 20}" text-anchor="middle" font-size="10" font-weight="bold">{label}</text>')
        badge(cx + 34, cy + 14, bom)
    else:                 # standing to a rail: just the badge, on the left where there's room
        badge(cx - 19, cy + 2, bom)


# ----- Draw ------------------------------------------------------------------------
right_edge = x(30) + 35
add(f'<rect x="105" y="120" width="{right_edge - 105}" height="520" rx="10" fill="#f7f7f4" stroke="#bbb" stroke-width="2"/>')
add(f'<rect x="105" y="342" width="{right_edge - 105}" height="44" fill="#ebebe6"/>')
add(f'<text x="{x(29) + 6}" y="362" text-anchor="middle" font-size="10" fill="#999">middle channel:</text>')
add(f'<text x="{x(29) + 6}" y="375" text-anchor="middle" font-size="10" fill="#999">halves not joined</text>')
# rail stripes and labels
for y_line, color in [(TOP_PLUS - 12, RED), (TOP_MINUS + 12, BLUE), (BOTTOM_MINUS - 12, BLUE), (BOTTOM_PLUS + 12, RED)]:
    add(f'<line x1="120" y1="{y_line}" x2="{right_edge - 15}" y2="{y_line}" stroke="{color}" stroke-width="2"/>')
for name, y_rail in RAIL_Y.items():
    sign = "+" if name.endswith("+") else "−"
    color = RED if sign == "+" else BLUE
    add(f'<text x="114" y="{y_rail + 5}" text-anchor="middle" font-size="14" font-weight="bold" fill="{color}">{sign}</text>')
# holes
for row in range(1, 31):
    for y_hole in list(COLUMN_Y.values()) + list(RAIL_Y.values()):
        add(f'<rect x="{x(row) - 3.5}" y="{y_hole - 3.5}" width="7" height="7" rx="1" fill="#6a6a66"/>')
    if row == 1 or row % 5 == 0:
        add(f'<text x="{x(row)}" y="205" text-anchor="middle" font-size="10" fill="#777">{row}</text>')
for column, y_col in COLUMN_Y.items():
    add(f'<text x="{right_edge - 14}" y="{y_col + 4}" text-anchor="middle" font-size="11" fill="#777">{column}</text>')
badge(x(19), 108, "12")
add(f'<text x="{x(19) + 16}" y="112" font-size="12" fill="#555">BB400 breadboard (top view)</text>')

# Nano
nx1, nx2 = x(NANO_ROWS[0]) - 15, x(NANO_ROWS[-1]) + 15
begin_part(NANO_STEP, "Arduino Nano (N): columns c and g, rows 1–15")
add(f'<rect x="{nx1 - 36}" y="330" width="36" height="40" rx="3" fill="#cfd3d6" stroke="#888"/>')
add(f'<text x="{nx1 - 18}" y="354" text-anchor="middle" font-size="10" font-weight="bold">USB</text>')
add(f'<rect x="{nx1}" y="256" width="{nx2 - nx1}" height="188" rx="7" fill="#1565c0" opacity="0.93"/>')
add(f'<rect x="{x(9) - 16}" y="334" width="32" height="32" fill="#111"/>')
add(f'<text x="{x(5)}" y="347" text-anchor="middle" fill="#fff" font-size="15" font-weight="bold">Arduino Nano</text>')
add(f'<text x="{x(5)}" y="364" text-anchor="middle" fill="#cde" font-size="11">USB end past row 1</text>')
badge(nx2 - 16, 304, "N", "#0b6aa2")
for i, row in enumerate(NANO_ROWS):
    for column, pins, label_dy in [(NANO_TOP_COLUMN, NANO_TOP_PINS, 18), (NANO_BOTTOM_COLUMN, NANO_BOTTOM_PINS, -12)]:
        px, py = hole(f"{column}{row}")
        used = pins[i] in USED_PINS
        add(f'<circle cx="{px}" cy="{py}" r="5" fill="{"#ffd54a" if used else "#d4af37"}" stroke="#7a5c00"/>')
        add(f'<text x="{px}" y="{py + label_dy}" text-anchor="middle" font-size="9" '
            f'fill="{"#ffe082" if used else "#fff"}" font-weight="{"bold" if used else "normal"}">{pins[i]}</text>')
end_part()

# Magnet MOSFET (legs in column f, body over the channel)
gx, dx, sx = (x(r) for r in MOSFET_ROWS)
begin_part(MOSFET_STEP, "Magnet MOSFET (#2): G f17, D f18, S f19, tab toward the channel")
add(f'<rect x="{gx - 12}" y="342" width="{sx - gx + 24}" height="10" fill="#c9ccd0" stroke="#888"/>')
add(f'<rect x="{gx - 12}" y="352" width="{sx - gx + 24}" height="38" rx="2" fill="#1b1b1b"/>')
for leg_x, letter in [(gx, "G"), (dx, "D"), (sx, "S")]:
    add(f'<line x1="{leg_x}" y1="390" x2="{leg_x}" y2="{COLUMN_Y["f"]}" stroke="#aaa" stroke-width="3"/>')
    add(f'<text x="{leg_x}" y="384" text-anchor="middle" fill="#fff" font-size="10" font-weight="bold">{letter}</text>')
    dot(leg_x, COLUMN_Y["f"], "#aaa")
add(f'<text x="{sx + 2 * PITCH + 14}" y="364" font-size="11" font-weight="bold">MOSFET for the magnet</text>')
add(f'<text x="{sx + 2 * PITCH + 14}" y="378" font-size="10" fill="#555">tab toward the channel</text>')
badge(sx + 2 * PITCH + 152, 368, "2")
end_part()

for step, name, a, b, color, bow in JUMPERS:
    begin_part(step, name)
    wire(a, b, color, bow)
    end_part()
for step, name, *details in RESISTORS:
    begin_part(step, name)
    resistor(*details)
    end_part()

# Diode: plain end in the drain row, striped end in the outer + rail (crossing over the - rail)
(x1, y1), (x2, y2) = hole(DIODE[0]), hole(DIODE[1])
begin_part(DIODE_STEP, "Diode (#3): plain end j18, striped end in the outer bottom + rail")
path = f"M{x1} {y1} C{x1 + 16} {y1 + 20}, {x2 + 16} {y2 - 20}, {x2} {y2}"
add(f'<path d="{path}" stroke="transparent" stroke-width="14" fill="none"/>')
add(f'<path d="{path}" stroke="#999" stroke-width="2.5" fill="none"/>')
add(f'<rect x="{x1 + 6}" y="{y1 + 18}" width="11" height="24" rx="3" fill="#151515"/>')
add(f'<rect x="{x1 + 6}" y="{y1 + 36}" width="11" height="5" fill="#d7d9db"/>')
dot(x1, y1, "#999")
dot(x2, y2, "#999")
add(f'<line x1="{x1 + 18}" y1="{y1 + 36}" x2="{x(DIODE_BADGE_ROW) - 10}" y2="{y1 + 50}" stroke="#777" stroke-width="1.5"/>')
badge(x(DIODE_BADGE_ROW), y1 + 54, "3")
end_part()

# Wires leaving the board
for step, name, spot, color, label, label_y in OFF_BOARD:
    px, py = hole(spot)
    begin_part(step, name)
    add(f'<line x1="{px}" y1="{py}" x2="{px}" y2="{label_y - 4}" stroke="transparent" stroke-width="14"/>')
    add(f'<line x1="{px}" y1="{py}" x2="{px}" y2="{label_y - 4}" stroke="{color}" stroke-width="4" stroke-linecap="round"/>')
    dot(px, py, color)
    add(f'<circle cx="{px}" cy="{label_y - 4}" r="4" fill="#fff" stroke="{color}" stroke-width="2"/>')
    add(f'<text x="{px - 10}" y="{label_y}" text-anchor="end" font-size="12" font-weight="bold" fill="{color if color != ORANGE else "#b26a00"}">{label}</text>')
    end_part()

# Build list, two columns. Each step (with its extra lines) is one group, tagged
# with its number and full text, so the viewer can highlight the current step.
list_top = max(item[5] for item in OFF_BOARD) + 44
add(f'<text x="30" y="{list_top}" font-size="16" font-weight="bold">Build it in this order</text>')
half = (len(BUILD_STEPS) + 1) // 2
while half < len(BUILD_STEPS) and BUILD_STEPS[half].startswith("   "):
    half += 1                      # don't split a step from its extra line
steps = []                         # [(first line index, [lines])]
for i, line in enumerate(BUILD_STEPS):
    if line.startswith("   ") and steps:
        steps[-1][1].append(line.strip())
    else:
        steps.append((i, [line]))
for number, (first, lines) in enumerate(steps, start=1):
    add(f'<g class="bb-step" data-step="{number}" data-text="{escape(" ".join(lines))}">')
    for k, text in enumerate(lines):
        i = first + k
        column_x = 30 if i < half else 600
        line_y = list_top + 26 + (i if i < half else i - half) * 20
        if k == 0:
            add(f'<text x="{column_x}" y="{line_y}" font-size="12" font-weight="bold">{number}.</text>')
            add(f'<text x="{column_x + 22}" y="{line_y}" font-size="12">{escape(text)}</text>')
        else:
            add(f'<text x="{column_x + 22}" y="{line_y}" font-size="12" fill="#555">{escape(text)}</text>')
    add('</g>')
bottom = list_top + 26 + half * 20 + 20
add(f'<text x="30" y="{bottom}" font-size="11" fill="#777">Black circles = # in BOM.md. Wires: 22 AWG solid (#14). '
    'The LED current never comes onto this board: only the LED MOSFET\'s thin gate wire does.</text>')

height = bottom + 20
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 {height}" '
       'font-family="Segoe UI, Arial, sans-serif" font-size="13">\n'
       '<!-- breadboard-layout.svg: made by make_breadboard_diagram.py. Edit the LAYOUT there and re-run. -->\n'
       f'<rect width="1160" height="{height}" fill="#fff"/>\n'
       f'<text x="30" y="40" font-size="22" font-weight="bold">{escape(PROJECT_NAME)}: breadboard layout</text>\n'
       '<text x="30" y="58" font-size="12" fill="#555">Exactly which hole everything goes into. '
       'Matches the wiring diagram; badges are the # in BOM.md.</text>\n'
       + "\n".join(parts) + "\n</svg>\n")

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "breadboard-layout.svg")
with open(out, "w", encoding="utf-8") as f:
    f.write(svg)
print("Wrote", out)

# Keep the 3D viewer's copy in step (a page opened from disk can't read this file itself).
updater = os.path.join(os.path.dirname(here), "assembly", "update_docs.py")
if os.path.exists(updater):
    subprocess.run([sys.executable, updater], check=False)
