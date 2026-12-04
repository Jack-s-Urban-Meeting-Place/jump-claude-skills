"""
make_photo_mat.py
-----------------------------------------------------------------------------
Makes the printable "photo mats" that the camera sits on while we photograph it
from every side, so the photos can be turned into a 3D model (photogrammetry).

Why a mat looks the way it does:
  * 1-inch grid: gives the photos a known size, so the 3D model comes out at
    real size (and lets a person check sizes by eye).
  * Lots of random little shapes and letters: photogrammetry software finds the
    SAME speck in different photos to work out where the phone was. A plain grid
    repeats, so one square looks like any other. Random marks never repeat.
  * A name in every square (A1, B1 ...): so anyone can say "the button is over
    square G5", and each square is different from every other one.
  * Numbered round targets at exact spots: used later to scale and line up the
    model (set_real_size.py). Their exact positions are saved in a targets file.
  * A ruler strip: to check the printer didn't shrink the page.

There are two mats (see MATS below):
  big    two 11 x 17 sheets taped side by side, 20 x 15 squares. The biggest, best
         choice: more of the mat shows around the camera in every photo.
  small  one 11 x 17 sheet, 16 x 9 squares. Quicker, if you only need a small scan.

Run it with:   python make_photo_mat.py
For each mat it writes, next to this file: the PDF to print, a picture of the
mat (.svg, for testing and the 3D viewer), and its targets file (.json).
It needs Python 3 and Microsoft Edge (to turn the drawing into a PDF). No other
installs. The random marks always come out the same (RANDOM_SEED), so a mat
printed next year matches this one.
-----------------------------------------------------------------------------
"""

import json
import math
import os
import random
import string
import subprocess

# ----- Settings: change these if you need to ---------------------------------
RANDOM_SEED = 2026          # same number = same random marks every time
MARGIN = 0.5                # inches of blank paper around the edge (printers can't print to the edge)
INFO_STRIP = 1.0            # inches at the bottom for the rulers and instructions
SHAPES_PER_SQUARE = 6       # how busy the random marks are
TARGET_RADIUS = 0.22        # inches
EDGE_PATHS = [              # where Microsoft Edge might be installed
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# The mats. Targets are (number, column, row) at grid line crossings, counted in
# inches from the grid's top-left corner. They're spread out so several show from
# any side with the camera in the middle, and placed so the pattern has NO twin:
# turned half a circle or flipped, it never lands on itself (otherwise the scan
# can't tell which way round the mat is; this happened in the first test, and the
# model came out turned 180°). check_targets_have_no_twin() stops the script if a
# change breaks this. Keep targets off the seam between sheets.
MATS = [
    {
        "name": "big",
        "about": "two 11 x 17 sheets taped side by side",
        "columns": 20, "rows": 15,
        "sheets": 2,                 # split down the middle, one portrait 11 x 17 sheet each
        "pdf": "photo-mat-big-2-sheets-11x17.pdf",
        "svg": "photo-mat-big.svg",
        "targets_file": "targets-big.json",
        "targets": [
            (1, 1, 1), (2, 7, 1), (3, 19, 1),
            (4, 1, 14), (5, 11, 14), (6, 19, 14),
            (7, 4, 7), (8, 16, 9), (9, 8, 4), (10, 13, 11),
        ],
    },
    {
        "name": "small",
        "about": "one 11 x 17 sheet",
        "columns": 16, "rows": 9,
        "sheets": 1,                 # one landscape 17 x 11 sheet
        "pdf": "photo-mat-11x17.pdf",
        "svg": "photo-mat.svg",
        "targets_file": "targets.json",
        "targets": [
            (1, 1, 1), (2, 6, 1), (3, 15, 1),
            (4, 1, 8), (5, 8, 8), (6, 15, 8),
            (7, 4, 4), (8, 11, 6),
        ],
    },
]

# Drawing units: thousandths of an inch, so every number is a whole number.
UNIT = 1000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "mats")   # the mats and their target lists live here
COLUMN_LETTERS = string.ascii_uppercase


def u(inches):
    """Inches -> drawing units (whole thousandths of an inch)."""
    return round(inches * UNIT)


# ----- The random marks -------------------------------------------------------

def too_close_to_a_target(mat, x, y, size):
    """True if a mark at (x, y) would cover a numbered target or its number."""
    for _, column, row in mat["targets"]:
        if math.hypot(x - column, y - row) < TARGET_RADIUS + 0.2 + size:
            return True
    return False


def random_marks(mat, rng):
    """Returns a list of SVG pieces: random shapes and letters, square by square."""
    pieces = []
    for row in range(mat["rows"]):
        for column in range(mat["columns"]):
            placed = []
            tries = 0
            while len(placed) < SHAPES_PER_SQUARE and tries < 200:
                tries += 1
                size = rng.uniform(0.07, 0.30)          # inches across
                x = column + rng.uniform(0.08, 0.92)
                y = row + rng.uniform(0.08, 0.92)
                # Keep the square's name (top-left corner) readable.
                if x - column < 0.42 and y - row < 0.22:
                    continue
                if too_close_to_a_target(mat, x, y, size / 2):
                    continue
                # Don't pile marks on top of each other: overlaps make blobs.
                if any(math.hypot(x - px, y - py) < (size + ps) / 2 + 0.03 for px, py, ps in placed):
                    continue
                placed.append((x, y, size))
                pieces.append(one_mark(rng, x, y, size))
    return pieces


def one_mark(rng, x, y, size):
    """One random shape, turned to a random angle. Black or dark grey."""
    angle = rng.uniform(0, 360)
    colour = rng.choice(["#000", "#000", "#000", "#444"])
    r = u(size / 2)
    kind = rng.choice(["dot", "ring", "triangle", "square", "cross", "bar", "letter", "letter", "corner"])
    where = f'transform="translate({u(x)} {u(y)}) rotate({angle:.0f})"'
    if kind == "dot":
        return f'<circle {where} r="{r}" fill="{colour}"/>'
    if kind == "ring":
        return f'<circle {where} r="{r}" fill="none" stroke="{colour}" stroke-width="{max(12, r // 4)}"/>'
    if kind == "triangle":
        points = " ".join(f"{round(r * math.cos(a))},{round(r * math.sin(a))}"
                          for a in (math.radians(d) for d in (-90, 30, 150)))
        return f'<polygon {where} points="{points}" fill="{colour}"/>'
    if kind == "square":
        return f'<rect {where} x="{-r}" y="{-r}" width="{2 * r}" height="{2 * r}" fill="{colour}"/>'
    if kind == "cross":
        w = max(14, r // 3)
        return (f'<g {where} fill="{colour}"><rect x="{-r}" y="{-w // 2}" width="{2 * r}" height="{w}"/>'
                f'<rect x="{-w // 2}" y="{-r}" width="{w}" height="{2 * r}"/></g>')
    if kind == "bar":
        return f'<rect {where} x="{-r}" y="{-r // 4}" width="{2 * r}" height="{max(14, r // 2)}" fill="{colour}"/>'
    if kind == "corner":   # an L shape: tells left from right, unlike a dot
        w = max(14, r // 3)
        return (f'<g {where} fill="{colour}"><rect x="{-r}" y="{-r}" width="{w}" height="{2 * r}"/>'
                f'<rect x="{-r}" y="{r - w}" width="{2 * r}" height="{w}"/></g>')
    # A letter or number. Skip ones that look alike when turned (O/0, I/1, etc.).
    character = rng.choice("ABCDEFGHJKLMNPQRTUVWXYZ2345789&?#")
    if character == "&":
        character = "&amp;"   # "&" must be written this way inside an SVG file
    return (f'<text {where} font-family="Arial, Helvetica, sans-serif" font-weight="bold" '
            f'font-size="{round(r * 2.2)}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{colour}">{character}</text>')


# ----- Grid, names, targets, rulers --------------------------------------------

def grid_lines(mat):
    columns, rows = mat["columns"], mat["rows"]
    pieces = [f'<line x1="{u(c)}" y1="0" x2="{u(c)}" y2="{u(rows)}"/>' for c in range(columns + 1)]
    pieces += [f'<line x1="0" y1="{u(r)}" x2="{u(columns)}" y2="{u(r)}"/>' for r in range(rows + 1)]
    return f'<g stroke="#000" stroke-width="10">{"".join(pieces)}</g>'


def square_names(mat):
    pieces = []
    for row in range(mat["rows"]):
        for column in range(mat["columns"]):
            name = f"{COLUMN_LETTERS[column]}{row + 1}"
            pieces.append(f'<text x="{u(column + 0.05)}" y="{u(row + 0.16)}">{name}</text>')
    return ('<g font-family="Arial, Helvetica, sans-serif" font-size="120" fill="#777">'
            + "".join(pieces) + "</g>")


def targets(mat):
    """Bullseye targets: black ring, white gap, black centre dot, number beside it."""
    pieces = []
    r = u(TARGET_RADIUS)
    for number, column, row in mat["targets"]:
        x, y = u(column), u(row)
        pieces.append(
            f'<circle cx="{x}" cy="{y}" r="{r + 40}" fill="#fff"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="#000"/>'
            f'<circle cx="{x}" cy="{y}" r="{round(r * 0.62)}" fill="#fff"/>'
            f'<circle cx="{x}" cy="{y}" r="{round(r * 0.28)}" fill="#000"/>'
            f'<text x="{x + r + 50}" y="{y - r + 20}" font-family="Arial, Helvetica, sans-serif" '
            f'font-weight="bold" font-size="190" fill="#c00000" stroke="#fff" stroke-width="30" '
            f'paint-order="stroke">{number}</text>')
    return "".join(pieces)


def ruler(x0, y0, length_in, ticks_per_in, label):
    """A straight ruler bar with ticks, for checking the print size."""
    pieces = [f'<rect x="{u(x0)}" y="{u(y0)}" width="{u(length_in)}" height="20" fill="#000"/>']
    for i in range(int(length_in * ticks_per_in) + 1):
        x = u(x0 + i / ticks_per_in)
        tall = 160 if i % ticks_per_in == 0 else (100 if (ticks_per_in % 2 == 0 and i % (ticks_per_in // 2) == 0) else 60)
        pieces.append(f'<rect x="{x - 5}" y="{u(y0) + 20}" width="10" height="{tall}" fill="#000"/>')
    pieces.append(f'<text x="{u(x0)}" y="{u(y0) - 50}" font-family="Arial, Helvetica, sans-serif" '
                  f'font-size="120" fill="#000">{label}</text>')
    return "".join(pieces)


def ruler_mm(x0, y0, length_mm, label):
    """Like ruler() but in millimetres."""
    mm = 1 / 25.4
    pieces = [f'<rect x="{u(x0)}" y="{u(y0)}" width="{u(length_mm * mm)}" height="20" fill="#000"/>']
    for i in range(length_mm + 1):
        x = u(x0 + i * mm)
        tall = 160 if i % 10 == 0 else (100 if i % 5 == 0 else 60)
        pieces.append(f'<rect x="{x - 4}" y="{u(y0) + 20}" width="8" height="{tall}" fill="#000"/>')
    pieces.append(f'<text x="{u(x0)}" y="{u(y0) - 50}" font-family="Arial, Helvetica, sans-serif" '
                  f'font-size="120" fill="#000">{label}</text>')
    return "".join(pieces)


def info_strip(mat):
    """Bottom strip: two rulers on the left, instructions on the right half.
    The rulers sit in columns A-F, so they stay whole on the left sheet of a
    two-sheet mat."""
    top = mat["rows"]
    text_x = mat["columns"] / 2 + 0.7
    tape = (" Trim the right sheet on its dashed line and tape it to the left one." if mat["sheets"] == 2 else "")
    text_lines = [
        f"FORCED PERSPECTIVE: {mat['name']} photo mat for scanning the camera ({mat['about']}).",
        "Print at 100% / \"Actual size\" (never \"Fit to page\"). Check: every grid",
        "square is exactly 1 inch, and the rulers measure 6 in and 100 mm.",
        "Tape the camera to the mat and turn the whole mat, not the camera on it.",
    ]
    text = "".join(
        f'<text x="{u(text_x)}" y="{u(top + 0.28 + i * 0.16)}">{line}</text>' for i, line in enumerate(text_lines))
    return (ruler(0.0, top + 0.3, 6, 8, "6 inches (1/8 in ticks)")
            + ruler_mm(0.0, top + 0.72, 100, "100 mm")
            + f'<g font-family="Arial, Helvetica, sans-serif" font-size="110" fill="#000">{text}</g>'
            + f'<text x="{u(text_x)}" y="{u(top + 0.95)}" '
              f'font-family="Arial, Helvetica, sans-serif" font-size="85" fill="#777">'
              f'{tape.strip()} Made by make_photo_mat.py (seed {RANDOM_SEED}). JUMP, MIT License.</text>')


# ----- Putting it on pages ----------------------------------------------------

def mat_drawing(mat):
    """Everything on the mat, with (0, 0) at the grid's top-left corner."""
    rng = random.Random(RANDOM_SEED)
    return (square_names(mat) + "".join(random_marks(mat, rng)) + grid_lines(mat)
            + targets(mat) + info_strip(mat))


def sheet_layout(mat):
    """Where the mat goes on each sheet: (sheet width, sheet height, x shift, y shift,
    clip box or None), all in inches. A two-sheet mat is split at the middle grid
    line; each sheet keeps a margin on its outer side and gets cut on the seam."""
    content_height = mat["rows"] + INFO_STRIP
    if mat["sheets"] == 1:
        return [(mat["columns"] + 2 * MARGIN, content_height + 2 * MARGIN, MARGIN, MARGIN, None)]
    half = mat["columns"] / 2
    width, height = half + 2 * MARGIN, content_height + 2 * MARGIN     # 11 x 17 for 20 x 15 squares
    full_height = (-MARGIN, content_height + 2 * MARGIN)
    return [
        (width, height, MARGIN, MARGIN, (-MARGIN, full_height[0], half + MARGIN, full_height[1])),
        (width, height, MARGIN - half, MARGIN, (half, full_height[0], half + MARGIN, full_height[1])),
    ]


def page_html(mat):
    drawing = mat_drawing(mat)
    sheets = []
    for sheet_number, (width, height, shift_x, shift_y, clip) in enumerate(sheet_layout(mat)):
        clip_def, clip_use, cut_line = "", "", ""
        if clip:
            # Each sheet needs its own clip name, or every sheet uses the first one.
            cx, cy, cw, ch = clip
            clip_def = (f'<defs><clipPath id="clip{sheet_number}"><rect x="{u(cx)}" y="{u(cy)}" '
                        f'width="{u(cw)}" height="{u(ch)}"/></clipPath></defs>')
            clip_use = f'clip-path="url(#clip{sheet_number})"'
            # Dashed line along the seam, so it's easy to trim.
            cut_x = cx if cx > 0 else cx + cw
            cut_line = (f'<line x1="{u(cut_x)}" y1="{u(-MARGIN)}" x2="{u(cut_x)}" '
                        f'y2="{u(mat["rows"] + INFO_STRIP + MARGIN)}" '
                        f'stroke="#999" stroke-width="8" stroke-dasharray="60 40"/>')
        sheets.append(
            f'<div class="page" style="width:{width}in;height:{height}in">'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}in" height="{height}in" '
            f'viewBox="0 0 {u(width)} {u(height)}">{clip_def}'
            f'<g transform="translate({u(shift_x)} {u(shift_y)})"><g {clip_use}>{drawing}</g>{cut_line}</g>'
            f'</svg></div>')
    first_w, first_h = sheet_layout(mat)[0][:2]
    return ("<!doctype html><html><head><meta charset='utf-8'><title>Photo mat</title><style>"
            f"@page {{ size: {first_w}in {first_h}in; margin: 0 }}"
            "html, body { margin: 0; padding: 0; background: #fff }"
            ".page { page-break-after: always; overflow: hidden }"
            "</style></head><body>" + "".join(sheets) + "</body></html>")


def make_pdf(html, pdf_name):
    """Has Edge print the drawing to a new PDF, then swaps it in for the old one.
    Stops with a clear message if the old PDF is open somewhere and can't be replaced
    (Edge itself fails without saying so)."""
    html_path = os.path.join(OUT, "_print_" + pdf_name.replace(".pdf", ".html"))
    new_pdf = os.path.join(OUT, "_new_" + pdf_name)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    edge = next((p for p in EDGE_PATHS if os.path.exists(p)), None)
    if not edge:
        raise SystemExit(f"Microsoft Edge not found. Open {html_path} in a browser and print it at 100%.")
    if os.path.exists(new_pdf):
        os.remove(new_pdf)
    subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={new_pdf}", "file:///" + html_path.replace("\\", "/")],
                   check=True, capture_output=True)
    os.remove(html_path)
    if not os.path.exists(new_pdf):
        raise SystemExit(f"Edge didn't make {pdf_name}. Try running this again.")
    try:
        os.replace(new_pdf, os.path.join(OUT, pdf_name))
    except PermissionError:
        raise SystemExit(f"Couldn't replace {pdf_name}: it's probably open in a PDF viewer. "
                         f"Close it and run this again. (The new one is saved as _new_{pdf_name}.)")
    print("Wrote", pdf_name)


def check_targets_have_no_twin(mat):
    """Stops if the target pattern looks almost the same turned half a circle or
    flipped left-right or top-bottom (about the middle of the targets)."""
    spots = {(c, r) for _, c, r in mat["targets"]}
    mid_c = min(c for c, _ in spots) + max(c for c, _ in spots)
    mid_r = min(r for _, r in spots) + max(r for _, r in spots)
    twins = {
        "turned half a circle": {(mid_c - c, mid_r - r) for c, r in spots},
        "flipped left-right": {(mid_c - c, r) for c, r in spots},
        "flipped top-bottom": {(c, mid_r - r) for c, r in spots},
    }
    for name, twin in twins.items():
        # At least 3 targets must land somewhere new, so the right way round clearly wins.
        if len(twin & spots) > len(spots) - 3:
            raise SystemExit(f"The {mat['name']} mat's targets look almost the same {name}. Move a target.")
    if mat["sheets"] == 2 and any(c == mat["columns"] / 2 for _, c, _ in mat["targets"]):
        raise SystemExit(f"A target on the {mat['name']} mat sits on the seam between sheets. Move it.")


def main():
    for mat in MATS:
        check_targets_have_no_twin(mat)
        make_pdf(page_html(mat), mat["pdf"])

        # The mat as a picture file, for the 3D viewer and for testing the scan.
        width = mat["columns"] + 2 * MARGIN
        height = mat["rows"] + INFO_STRIP + 2 * MARGIN
        with open(os.path.join(OUT, mat["svg"]), "w", encoding="utf-8") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}in" height="{height}in" '
                    f'viewBox="0 0 {u(width)} {u(height)}"><rect width="100%" height="100%" fill="#fff"/>'
                    f'<g transform="translate({u(MARGIN)} {u(MARGIN)})">{mat_drawing(mat)}</g></svg>')
        print("Wrote", mat["svg"])

        # Exact target positions, for scaling and lining up the 3D model (set_real_size.py).
        with open(os.path.join(OUT, mat["targets_file"]), "w", encoding="utf-8") as f:
            json.dump({
                "about": "Centre of each numbered target, in inches from the top-left corner of the grid "
                         "(x to the right, y down the page). Grid squares are 1 inch.",
                "mat": mat["name"], "pdf": mat["pdf"], "seed": RANDOM_SEED,
                "targets": [{"number": n, "x_in": c, "y_in": r,
                             "square_corner": f"top-left of {COLUMN_LETTERS[c]}{r + 1}"}
                            for n, c, r in mat["targets"]],
            }, f, indent=2)
        print("Wrote", mat["targets_file"])


if __name__ == "__main__":
    main()
