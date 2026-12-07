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
# A true top view of the BB400 with row 1 on the LEFT has column J at the top and A at the bottom
# (the board's printed legend then reads upside down). BusBoard datasheet, pages 1-2.
COLUMN_Y = {"j": 220, "i": 246, "h": 272, "g": 298, "f": 324,
            "e": 402, "d": 428, "c": 454, "b": 480, "a": 506}
TOP_MINUS, TOP_PLUS = 150, 176          # rails beside column J: - (black line) outside, + (red line) inside
BOTTOM_MINUS, BOTTOM_PLUS = 584, 610    # rails beside column A: - (black line) inside, + (red line) outside
RAIL_Y = {"top+": TOP_PLUS, "top-": TOP_MINUS, "bottom-": BOTTOM_MINUS, "bottom+": BOTTOM_PLUS}
# Rail holes: 25 per rail in 5 groups of 5, half a row along from the main holes, so a rail
# spot is written with a half row ("top-:11.5"). There are none beside rows 6, 12, 18, 24 and 30.
RAIL_ROWS = [g * 6 + h + 1.5 for g in range(5) for h in range(5)]

RED, BLACK, BLUE, ORANGE = "#d32f2f", "#222", "#1e63d6", "#e08a00"


def x(row):
    return FIRST_ROW_X + (row - 1) * PITCH


def hole(spot):
    """'c12' -> (x, y) of row 12 column c. 'bottom-:21' -> the bottom - rail beside row 21."""
    if ":" in spot:
        rail, row = spot.split(":")
        assert float(row) in RAIL_ROWS, f"{spot}: there's no rail hole there (see RAIL_ROWS)"
        return x(float(row)), RAIL_Y[rail]
    return x(int(spot[1:])), COLUMN_Y[spot[0]]


# ----- LAYOUT: where everything goes ---------------------------------------------
# Seen from above with the USB end on the left (row 1), the real Nano's D12...TX1 row is on
# TOP (column g, the F-J half) and its D13/A0-A7/5V row on the BOTTOM (column c): Arduino's
# datasheet, page 9. (Until 2026-12-07 the BOARD was drawn mirrored, which made this confusing.)
NANO_ROWS = range(1, 16)       # Nano pins in rows 1-15, USB end hanging off past row 1
NANO_TOP_COLUMN, NANO_BOTTOM_COLUMN = "g", "c"
NANO_TOP_PINS = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]
NANO_BOTTOM_PINS = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]

# The Nano pins this project uses (settings.h): touch D8 + D4, magnet D2, LEDs D3.
# They were picked because they sit at the end of the Nano next to the free
# rows, so every part plugs in right beside its pin with no long jumpers.
USED_PINS = ("5V", "GND", "D2", "D3", "D4", "D8")

# Every part below has a build step (matching BUILD_STEPS) and a name. The SVG
# tags each part with them, so the 3D viewer's Breadboard page can show a
# tooltip on hover and add the parts one step at a time.

# Jumper wires on the board: (step, name, from, to, color, how far the wire bows out)
JUMPERS = [
    (2, "Red jumper: Nano 5V (a12) → bottom + rail (the outer one)", "a12", "bottom+:11.5", RED, 14),
    (2, "Black jumper: Nano GND (j12) → top − rail (the outer one)", "j12", "top-:11.5", BLACK, 14),
    (3, "Red jumper across row 21: top + rail ↔ bottom + rail", "top+:21.5", "bottom+:21.5", RED, 0),
    (8, "Black jumper: MOSFET source (j20) → top − rail", "j20", "top-:20.5", BLACK, 10),
]

# Resistors: (step, name, from, to, color bands, BOM number, label[, badge side[, label x row]])
RESISTORS = [
    (4, "1 MΩ resistor (#4): D8 (i5) ↔ D4 (i9), the touch sensor", "i5", "i9",
     ["#6d3b1f", "#111", "#2e8b3a"], "4", "1 MΩ"),
    (6, "220 Ω resistor (#7): D2 (h11) → magnet MOSFET gate row (h18)", "h11", "h18",
     ["#c62828", "#c62828", "#6d3b1f"], "7", "220 Ω", "left", 16.2),
    (8, "10 kΩ pull-down (#8): gate row (j18) → top − rail", "j18", "top-:17.5",
     ["#6d3b1f", "#111", "#ef6c00"], "8", "10 kΩ", "right"),
    # The LED MOSFET's gate parts (the MOSFET itself is screwed to the box floor past row 30).
    (5, "220 Ω resistor (#7): D3 (i10) → LED MOSFET gate row (i17)", "i10", "i17",
     ["#c62828", "#c62828", "#6d3b1f"], "7", "220 Ω"),
    # Its pull-down sits on the D3 row (a10): through the 220 Ω it still holds the gate low while the
    # Nano starts, and it keeps row 17's a hole free for the gate wire to leave the board.
    (5, "10 kΩ pull-down (#8): D3 row (j10) → top − rail, keeps the LEDs off at startup", "j10", "top-:10.5",
     ["#6d3b1f", "#111", "#ef6c00"], "8", "10 kΩ", "right"),
]

NANO_STEP = 1
MOSFET_STEP = 7
MOSFET_COLUMN = "f"
MOSFET_ROWS = (18, 19, 20)     # gate, drain, source, legs in column f (row 18, not 17: the MOSFET is 4 rows wide and must clear the Nano's end at row 16.5)
DIODE_STEP = 9
DIODE = ("j19", "top+:19.5")   # plain end in the drain row, stripe end in the + rail (the inner one beside column j)

# Wires that leave the board: (step, name, hole, color, label, label height). They leave
# upward, past the top rails; the labels sit above the board (negative = above its top edge).
OFF_BOARD = [
    (4, "Foil wire (orange): D4 → the copper foil triangle", "j9", ORANGE,
     "To the copper foil triangle (orange, keep it short)", 104),
    (5, "LED gate wire (blue): row 17 → the LED MOSFET in the box", "j17", BLUE,
     "To the LED MOSFET's gate, in the box (#2)", 78),
    (10, "Electromagnet − wire → the MOSFET's drain row (h19)", "h19", BLACK,
     "To the electromagnet's − wire (#1)", 52),
    (10, "Electromagnet + wire → top + rail", "top+:22.5", RED,
     "To the electromagnet's + wire (#1)", 26),
    (11, "Ground wire: top − rail → the LED MOSFET's source, in the box", "top-:23.5", BLACK,
     "To the LED MOSFET's source, in the box (ground link)", 0),
    (12, "Converter +5 V out (#9) → top + rail", "top+:26.5", RED,
     "From the converter's +5 V out (#9)", -26),
    (12, "Converter − out, 0 V (#9) → top − rail", "top-:27.5", BLACK,
     "From the converter's − out, 0 V (#9)", -52),
]

# The build list. Lines starting with spaces belong to the step above them.
BUILD_STEPS = [
    "Nano (N): pins in columns g and c, rows 1–15, USB end hanging off past row 1.",
    "   Check: row 10 column g must be D3, and row 12 column c must be 5V.",
    "Red jumper a12 → bottom + rail (outer). Black jumper j12 → top − rail (outer).",
    "Red jumper straight across row 21: top + rail ↔ bottom + rail.",
    "1 MΩ (#4) from i5 (D8) to i9 (D4). Foil wire into j9.",
    "220 Ω (#7) from i10 (D3) to i17. 10 kΩ (#8) from j10 → top − rail.",
    "   Blue LED gate wire from j17 to the LED MOSFET's gate (left leg), in the box.",
    "220 Ω (#7) from h11 (D2) to h18.",
    "Magnet MOSFET (#2): legs in f18 (G), f19 (D), f20 (S),",
    "   printed side facing the middle channel, metal tab toward the j side.",
    "10 kΩ (#8) from j18 → top − rail (outer). Black jumper j20 → top − rail.",
    "Diode (#3): plain end in j19, striped end in the top + rail (the inner one).",
    "Electromagnet − wire → h19. Electromagnet + wire → top + rail.",
    "Black ground wire: top − rail → the LED MOSFET's source (right leg), in the box.",
    "Converter +5 V → top + rail, converter − → top − rail.",
    "   Rows 22–30 stay free for future additions.",
]

BOARD_SHIFT = 150   # the board is drawn this far down, so the off-board wires' labels fit above it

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


def resistor(a, b, bands, bom, label, badge_side="left", label_row=None):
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
    if horizontal:   # label beside the resistor, on the side away from the Nano
        lx = x(label_row) if label_row else cx
        ly = cy - 12 if cy < 364 else cy + 20
        add(f'<text x="{lx}" y="{ly}" text-anchor="middle" font-size="10" font-weight="bold">{label}</text>')
        badge(lx + 34, ly - 4, bom)
    else:                 # standing to a rail: just the badge, on whichever side has room
        badge(cx + (19 if badge_side == "right" else -19), cy + 2, bom)


# ----- Draw ------------------------------------------------------------------------
right_edge = x(30) + 35
add(f'<g transform="translate(0 {BOARD_SHIFT})">')
add(f'<rect x="105" y="120" width="{right_edge - 105}" height="520" rx="10" fill="#f7f7f4" stroke="#bbb" stroke-width="2"/>')
add(f'<rect x="105" y="342" width="{right_edge - 105}" height="44" fill="#ebebe6"/>')
add(f'<text x="{x(29) + 6}" y="362" text-anchor="middle" font-size="10" fill="#999">middle channel:</text>')
add(f'<text x="{x(29) + 6}" y="375" text-anchor="middle" font-size="10" fill="#999">halves not joined</text>')
# rail stripes and labels
for y_line, color in [(TOP_MINUS - 12, BLACK), (TOP_PLUS + 12, RED), (BOTTOM_MINUS - 12, BLACK), (BOTTOM_PLUS + 12, RED)]:
    add(f'<line x1="120" y1="{y_line}" x2="{right_edge - 15}" y2="{y_line}" stroke="{color}" stroke-width="2"/>')
for name, y_rail in RAIL_Y.items():
    sign = "+" if name.endswith("+") else "−"
    color = RED if sign == "+" else BLACK
    add(f'<text x="114" y="{y_rail + 5}" text-anchor="middle" font-size="14" font-weight="bold" fill="{color}">{sign}</text>')
# holes
for row in range(1, 31):
    for y_hole in COLUMN_Y.values():
        add(f'<rect x="{x(row) - 3.5}" y="{y_hole - 3.5}" width="7" height="7" rx="1" fill="#6a6a66"/>')
    if row == 1 or row % 5 == 0:
        add(f'<text x="{x(row)}" y="205" text-anchor="middle" font-size="10" fill="#777">{row}</text>')
for rail_row in RAIL_ROWS:
    for y_hole in RAIL_Y.values():
        add(f'<rect x="{x(rail_row) - 3.5}" y="{y_hole - 3.5}" width="7" height="7" rx="1" fill="#6a6a66"/>')
for column, y_col in COLUMN_Y.items():
    add(f'<text x="{right_edge - 14}" y="{y_col + 4}" text-anchor="middle" font-size="11" fill="#777">{column}</text>')
badge(x(1), 662, "12")
add(f'<text x="{x(1) + 16}" y="666" font-size="12" fill="#555">BB400 breadboard, seen from above with row 1 on the left. Column J is at the top, so the board’s own printing reads upside down.</text>')

# Nano
nx1, nx2 = x(NANO_ROWS[0]) - 15, x(NANO_ROWS[-1]) + 15
begin_part(NANO_STEP, "Arduino Nano (N): columns g and c, rows 1–15")
add(f'<rect x="{nx1 - 36}" y="356" width="36" height="40" rx="3" fill="#cfd3d6" stroke="#888"/>')
add(f'<text x="{nx1 - 18}" y="380" text-anchor="middle" font-size="10" font-weight="bold">USB</text>')
add(f'<rect x="{nx1}" y="282" width="{nx2 - nx1}" height="188" rx="7" fill="#1565c0" opacity="0.93"/>')
add(f'<rect x="{x(9) - 16}" y="360" width="32" height="32" fill="#111"/>')
add(f'<text x="{x(5)}" y="373" text-anchor="middle" fill="#fff" font-size="15" font-weight="bold">Arduino Nano</text>')
add(f'<text x="{x(5)}" y="390" text-anchor="middle" fill="#cde" font-size="11">USB end past row 1</text>')
badge(nx2 - 16, 410, "N", "#0b6aa2")
for i, row in enumerate(NANO_ROWS):
    for column, pins, label_dy in [(NANO_TOP_COLUMN, NANO_TOP_PINS, 18), (NANO_BOTTOM_COLUMN, NANO_BOTTOM_PINS, -12)]:
        px, py = hole(f"{column}{row}")
        used = pins[i] in USED_PINS
        add(f'<circle cx="{px}" cy="{py}" r="5" fill="{"#ffd54a" if used else "#d4af37"}" stroke="#7a5c00"/>')
        add(f'<text x="{px}" y="{py + label_dy}" text-anchor="middle" font-size="9" '
            f'fill="{"#ffe082" if used else "#fff"}" font-weight="{"bold" if used else "normal"}">{pins[i]}</text>')
end_part()

# Magnet MOSFET (legs in column f; seen from above: tab on the j side, body toward the channel)
gx, dx, sx = (x(r) for r in MOSFET_ROWS)
ly = COLUMN_Y[MOSFET_COLUMN]
begin_part(MOSFET_STEP, "Magnet MOSFET (#2): G f18, D f19, S f20, printed side toward the channel")
add(f'<rect x="{gx - 12}" y="{ly + 14}" width="{sx - gx + 24}" height="10" fill="#c9ccd0" stroke="#888"/>')
add(f'<rect x="{gx - 12}" y="{ly + 24}" width="{sx - gx + 24}" height="38" rx="2" fill="#1b1b1b"/>')
for leg_x, letter in [(gx, "G"), (dx, "D"), (sx, "S")]:
    add(f'<line x1="{leg_x}" y1="{ly + 14}" x2="{leg_x}" y2="{ly}" stroke="#aaa" stroke-width="3"/>')
    add(f'<text x="{leg_x}" y="{ly + 50}" text-anchor="middle" fill="#fff" font-size="10" font-weight="bold">{letter}</text>')
    dot(leg_x, ly, "#aaa")
# Badge and a short label just past row 21's red jumper, clear of the "middle channel" note at row 29.
badge(sx + 2 * PITCH + 4, 368, "2")
add(f'<text x="{sx + 2 * PITCH + 18}" y="364" font-size="11" font-weight="bold">Magnet MOSFET</text>')
add(f'<text x="{sx + 2 * PITCH + 18}" y="378" font-size="10" fill="#555">printed side to the channel</text>')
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
begin_part(DIODE_STEP, "Diode (#3): plain end j19, striped end in the top + rail")
path = f"M{x1} {y1} C{x1 + 16} {y1 - 20}, {x2 + 16} {y2 + 20}, {x2} {y2}"
add(f'<path d="{path}" stroke="transparent" stroke-width="14" fill="none"/>')
add(f'<path d="{path}" stroke="#999" stroke-width="2.5" fill="none"/>')
add(f'<rect x="{x1 + 6}" y="{y1 - 42}" width="11" height="24" rx="3" fill="#151515"/>')
add(f'<rect x="{x1 + 6}" y="{y1 - 41}" width="11" height="5" fill="#d7d9db"/>')   # the stripe, at the + end
dot(x1, y1, "#999")
dot(x2, y2, "#999")
badge(x1 + 30, y1 - 24, "3")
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

add('</g>')

# Build list, two columns. Each step (with its extra lines) is one group, tagged
# with its number and full text, so the viewer can highlight the current step.
list_top = BOARD_SHIFT + 690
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
