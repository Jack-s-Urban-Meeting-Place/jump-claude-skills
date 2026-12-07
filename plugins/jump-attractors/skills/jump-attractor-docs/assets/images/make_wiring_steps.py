"""
make_wiring_steps.py
-----------------------------------------------------------------------------
Makes the step-by-step WIRING page for a build WITHOUT a breadboard (a screw-
terminal board, perfboard, relay modules, panel jacks...), and the 3D wires to
match, from ONE list of wires. Like the breadboard walkthrough, but for any box.

It writes two files:
  images/wiring-steps.svg    the box seen from above (or from the front), every part
                             and wire tagged with its build step. The 3D viewer's
                             "Wiring steps" page shows it with ◀ Back / Next ▶ buttons.
  assembly/wiring-data.js    the same wires as 3D paths; models.js draws them.
Then it runs assembly/update_docs.py so the viewer gets the new drawing, and prints a
WIRE CUT LIST (how long to cut each wire) to paste into the README.

The drawing: the box with its lid off, and (when parts sit in the lid) below it the LID,
flipped forward so you see its inside, as you do when you wire it. Wires run in square
routes along their own lanes so they don't sit on top of each other. Press Next on the
page: the current step glows and finished steps fade. Each step's text says how long
to cut its wires.

Where the parts are comes from assembly/part-layout.js (the same file the 3D viewer
and check_fit.py use), plus the terminal spots below (TERMINALS, in each part model's
own millimetres). So the drawing, the 3D wires and the parts always agree: move a part
in part-layout.js, run this again, and the wires follow.

Run it after changing a wire or moving a part:
    python images/make_wiring_steps.py
Needs only Python (and part-models-data.js from pack_for_viewer.py).

To change the wiring, edit STEPS. Each wire names its ends as "<part label>/<terminal>",
e.g. "terminal board/D7" or "DC jack J1/+". Mark terminal spots you haven't checked
on the real part with GUESS.

(Template from the jump-attractor-docs skill, first made for Forced Perspective's
control box; lid panel, lanes and cut list from it too, 1.8.0. The example wires the template's example solenoid to a lever connector:
replace TITLE, ENCLOSURE, JUNCTION, TERMINALS and STEPS with the project's own.)
-----------------------------------------------------------------------------
"""

import html
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..")
ASSEMBLY = os.path.join(PROJECT, "assembly")
MM = 1 / 25.4

# ----- Settings ------------------------------------------------------------------------
TITLE = "{{PROJECT_NAME}} control box: wiring, step by step"
SUBTITLE = "Seen from the front with the lid off. Made by images/make_wiring_steps.py."
STEP0 = "start with the empty box (lid off) and all the parts beside it."

# Which way the drawing looks. "top": looking down (x across, z down the page), for a box on a
# table. "front": looking at the wall (x across, y up the page), for a box on a wall.
VIEW = "front"

# The box the parts go in: a part label from part-layout.js (when the box is a real model),
# or its corners in inches (when models.js draws it from simple shapes).
ENCLOSURE = {"label": None, "from": (-2.95, -7.575, 0.3), "to": (2.95, -4.425, 2.27)}

# Which way a wire leaves a terminal, by the part's explode group:
#   "out"  toward the person looking at the drawing (parts on the box floor)
#   "in"   away from them (parts on the lid, which sits above everything else)
#   "wall" toward the middle of the box (jacks and switches in the box walls)
GROUP_LEAVES = {"boxContents": "out", "box": "wall", "lid": "in"}
LIFT = 0.3                         # inches: how far a wire rises from its terminal before it turns

COLOURS = {"5V": "#d32f2f", "12V": "#8e24aa", "signal": "#1e63d6", "GND": "#222222"}
THICK = ("5V", "12V")              # these colours carry current: drawn thicker in 3D

# A junction that isn't a part model: a lever connector (Wago) where all the grounds land,
# or None. Its openings sit 0.14 in apart along x; wires name them "lever/1", "lever/2"...
JUNCTION = {"name": "lever", "label": "Lever connector (H1): all GND", "at": (2.3, -6.9, 0.45),
            "ports": 3, "group": "boxContents"}

# Terminal spots, in each model's own STL millimetres (the axes its make_<part>.py describes).
TERMINALS = {
    # The example solenoid's two wires end 8 mm past where they leave its +X side (GUESS: they're floppy).
    "solenoid-rob-11015": {"red": (6.1, 6.2, 5.45), "black": (6.1, 6.2, 6.55)},
}

# How far each explode group moves in the viewer's "Pull apart" view: a copy of EXPLODE in
# models.js (inches). Cut lengths are long enough for the pulled-apart view, and, for lid
# wires, for the lid lying flipped forward beside the box (as the drawing shows it).
EXPLODE = {"frame": (0, 0, 0), "box": (0, 0, 4), "boxContents": (0, 0, 7)}
BEND_ALLOWANCE = 1.10       # a real wire curves instead of running straight: 10% more
STRIP_ALLOWANCE = 1.0       # inches added for stripping both ends (about 1/2 in each)
ROUND_TO = 1.0              # round each cut length UP to this many inches

# Wire lanes in the drawing: the first lane sits this far in from a wall (inches), and
# each next wire's lane this many pixels further in.
LANE_START = 0.5
LANE_GAP = 7

# Long names for the drawing's labels (otherwise the part label is used).
NAMES = {"solenoid": "Solenoid (#1)"}

# The build, in order. Each step: (what to say, [parts it mounts], [wires]).
# A wire is (colour, [end, end, ...]): two ends for a plain wire, more for a chain
# that joins several lugs in a row.
STEPS = [
    ("Fit the solenoid (#1) in the box with its two M2 screws, wires toward the right.", ["solenoid"], []),
    ("Stick the lever connector (H1) to the floor beside it with double-sided tape.", ["lever"], []),
    ("Red: the solenoid's red wire into the lever connector's first opening.", [], [("5V", ["solenoid/red", "lever/1"])]),
    ("Black: the solenoid's black wire into the second opening. Close the levers.", [], [("GND", ["solenoid/black", "lever/2"])]),
]


# ----- Reading the layout and placing terminals ---------------------------------------------

def read_js_object(path, name):
    text = open(path, encoding="utf-8").read()
    start = text.index("{", text.index("const " + name))
    return json.loads(text[start:text.rindex("}") + 1])


def turn_rows(spec):
    rows = []
    for s in spec.split(","):
        s = s.strip()
        row = [0, 0, 0]
        row["XYZ".index(s.replace("-", "").upper())] = -1 if s.startswith("-") else 1
        rows.append(row)
    return rows


def to_world(part, p_mm):
    rows = turn_rows(part["turn"])
    return [part["at"][i] + sum(rows[i][k] * p_mm[k] for k in range(3)) * MM for i in range(3)]


def world_box(part, model):
    """The part's 3D outline in inches: (low corner, high corner)."""
    lo, hi = model["min"], model["max"]
    corners = [to_world(part, (a, b, c)) for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])]
    return [min(c[i] for c in corners) for i in range(3)], [max(c[i] for c in corners) for i in range(3)]


# The drawing's two axes, and the one pointing at the viewer.
ACROSS, DOWN, TOWARD = (0, 2, 1) if VIEW == "top" else (0, 1, 2)
DOWN_SIGN = 1 if VIEW == "top" else -1          # page y grows downward; in "front" view, up is +y


def on_lid(group):
    return GROUP_LEAVES.get(group) == "in"


# ----- Cut lengths ------------------------------------------------------------------------

BOX = {}    # filled in by main(): the box's corners, in inches


def polyline_length(pts):
    return sum(sum((b - a) ** 2 for a, b in zip(p, q)) ** 0.5 for p, q in zip(pts, pts[1:]))


def lid_open_run(path):
    """For a wire with one end on the lid: its run with the lid flipped forward beside the box,
    inside up (as the drawing shows it): out of the box, over the edge nearest the lid, and
    across the lid to the part. 0 for other wires."""
    ends = [path[0], path[-1]]
    lid = [e[1:] for e in ends if on_lid(e[0])]
    box = [e[1:] for e in ends if not on_lid(e[0])]
    if len(lid) != 1 or len(box) != 1:
        return 0
    a, b = box[0], lid[0]
    lo, hi = BOX["lo"], BOX["hi"]
    edge = hi[DOWN] if DOWN_SIGN > 0 else lo[DOWN]          # the box edge the lid flips over
    out = list(a)
    out[TOWARD] = hi[TOWARD] + 0.5                          # up out of the box
    over = list(out)
    over[DOWN] = edge + DOWN_SIGN * 0.3                     # over the edge
    flipped = list(b)
    flipped[DOWN] = 2 * edge - b[DOWN]                      # the lid part, mirrored over the edge,
    flipped[TOWARD] = lo[TOWARD] + 0.3                      # lying inside up beside the box
    return polyline_length([a, out, over, flipped])


def cut_length(path):
    """How long to cut a wire (inches): the longer of its path in the pulled-apart 3D view and,
    for lid wires, with the lid flipped forward; plus bends and stripping, rounded UP."""
    pts = [[c + EXPLODE.get(g, (0, 0, 0))[i] for i, c in enumerate(xyz)] for g, *xyz in path]
    run = max(polyline_length(pts), lid_open_run(path))
    return math.ceil((run * BEND_ALLOWANCE + STRIP_ALLOWANCE) / ROUND_TO) * ROUND_TO


def print_cut_list(wires):
    """The cut list as a Markdown table (to paste into the README), and the total per colour."""
    print("\nWire cut list (paste into the README):")
    print("\n| Step | Wire | From → to | Cut (in) |\n| --- | --- | --- | --- |")
    totals = {}
    for w in wires:
        ends = " → ".join(e.replace("/", " ") for e in w["ends"])
        print(f"| {w['step']} | {w['colour']} | {ends} | {w['cut_in']:g} |")
        totals[w["colour"]] = totals.get(w["colour"], 0) + w["cut_in"]
    print("\nTotal per colour (in): " + ", ".join(f"{k} {v:g}" for k, v in totals.items()) + "\n")


# ----- Putting it together ------------------------------------------------------------------

def main():
    layout = read_js_object(os.path.join(ASSEMBLY, "part-layout.js"), "PART_LAYOUT")
    models = read_js_object(os.path.join(ASSEMBLY, "part-models-data.js"), "PART_MODELS")
    parts = {p["label"]: p for p in layout["parts"]}
    if ENCLOSURE.get("label"):
        box_lo, box_hi = world_box(parts[ENCLOSURE["label"]], models[parts[ENCLOSURE["label"]]["model"]])
    else:
        box_lo, box_hi = list(ENCLOSURE["from"]), list(ENCLOSURE["to"])
    BOX.update(lo=box_lo, hi=box_hi)
    middle = [(a + b) / 2 for a, b in zip(box_lo, box_hi)]

    def end(name):
        """'DC jack J1/+' -> (point in inches, explode group, which way the wire leaves)."""
        label, terminal = name.split("/", 1)
        if JUNCTION and label == JUNCTION["name"]:
            p = list(JUNCTION["at"])
            p[ACROSS] += (int(terminal) - (JUNCTION["ports"] + 1) / 2) * 0.14
            return p, JUNCTION["group"], "out"
        part = parts[label]
        return to_world(part, TERMINALS[part["model"]][terminal]), part["group"], GROUP_LEAVES.get(part["group"], "out")

    def lifted(point, leaves):
        """A second point a little way from the terminal, so the wire leaves it cleanly."""
        p = list(point)
        if leaves in ("out", "in"):
            p[TOWARD] += LIFT if leaves == "out" else -LIFT
        else:      # a wall part: step toward the middle of the box, across whichever wall it's in
            k = max((ACROSS, DOWN), key=lambda a: abs(p[a] - middle[a]) / max(box_hi[a] - box_lo[a], 1e-9))
            p[k] += LIFT if p[k] < middle[k] else -LIFT
        return p

    wires3d, step_items = [], []
    for n, (text, mounts, wires) in enumerate(STEPS, start=1):
        step_items.append((n, text, mounts, [(c, [end(e) for e in ends], ends) for c, ends in wires]))
        for colour, ends in wires:
            pts = [end(e) for e in ends]
            path = []
            for i, (p, g, leaves) in enumerate(pts):
                lift = lifted(p, leaves)
                if i == 0:
                    path += [[g] + p, [g] + lift]
                elif i == len(pts) - 1:
                    path += [[g] + lift, [g] + p]
                else:                        # a lug in the middle of a chain
                    path += [[g] + lift, [g] + p, [g] + lift]
            wires3d.append({"step": n, "name": text, "color": COLOURS[colour],
                            "radius": 0.05 if colour in THICK else 0.035, "points": path,
                            "ends": ends, "colour": colour, "cut_in": cut_length(path)})

    with open(os.path.join(ASSEMBLY, "wiring-data.js"), "w", encoding="utf-8") as f:
        f.write("// wiring-data.js: MADE BY images/make_wiring_steps.py, don't edit by hand.\n")
        f.write("// Every wire as a 3D path (inches; each point is [explode group, x, y, z]), numbered by its\n")
        f.write("// build step on the Wiring steps page, its cut length, and where the junction sits.\n")
        f.write("const WIRING_DATA = " + json.dumps({"junction": JUNCTION, "wires": wires3d}) + ";\n")

    cuts = {}
    for wire in wires3d:
        cuts.setdefault(wire["step"], []).append(wire)
    write_svg(models, parts, step_items, box_lo, box_hi, cuts)
    print_cut_list(wires3d)
    print(f"Saved images/wiring-steps.svg and assembly/wiring-data.js ({len(STEPS)} steps, {len(wires3d)} wires)")
    sys.stdout.flush()                   # so this prints before update_docs.py's own lines
    subprocess.run([sys.executable, os.path.join(ASSEMBLY, "update_docs.py")], check=False)


# ----- The drawing ----------------------------------------------------------------------
# The box with its lid off and, when parts sit in the lid, below it the LID flipped forward
# over the box's bottom edge (so you see its inside). Wires run in square routes: out of
# the terminal, along a lane, then in to the other end. Each wall has its own lanes, so wires
# don't sit on top of each other. Wires going to the lid cross the gap between the two.

def write_svg(models, parts, step_items, box_lo, box_hi, cuts):
    S = 100                                    # pixels per inch
    left, top = 170, 150
    gap = 150                                  # pixels between the box and the flipped lid
    u0, u1 = box_lo[ACROSS], box_hi[ACROSS]
    v0, v1 = sorted((DOWN_SIGN * box_lo[DOWN], DOWN_SIGN * box_hi[DOWN]))
    box_w, box_h = (u1 - u0) * S, (v1 - v0) * S
    box_left, box_right, box_top, box_bottom = left, left + box_w, top, top + box_h
    has_lid = any(label in parts and on_lid(parts[label]["group"]) for _, _, mounts, _ in step_items for label in mounts)
    lid_top = box_bottom + gap
    width = int(box_right + 190)
    list_top = int((lid_top + box_h if has_lid else box_bottom) + 80)
    height = list_top + 30 * len(step_items) + 50

    def page(p, group):
        """A 3D point -> (x, y) on the page. Lid parts: flipped forward over the box's bottom edge."""
        x = left + (p[ACROSS] - u0) * S
        if has_lid and on_lid(group):
            return x, lid_top + (v1 - DOWN_SIGN * p[DOWN]) * S
        return x, top + (DOWN_SIGN * p[DOWN] - v0) * S

    lanes = {}

    def lane(kind):
        lanes[kind] = lanes.get(kind, -1) + 1
        return lanes[kind]

    def where(group, xy):
        """'inside' for parts on the floor or lid; for a wall part, which wall on the page."""
        if GROUP_LEAVES.get(group) != "wall":
            return "inside"
        x, y = xy
        return min((abs(y - box_top), "top"), (abs(y - box_bottom), "bottom"),
                   (abs(x - box_left), "left"), (abs(x - box_right), "right"))[1]

    def route(a, b):
        """A square route between two ends, each ((x, y), group, where it is)."""
        (ax, ay), ga, wa = a
        (bx, by), gb, wb = b
        inset = LANE_START * S
        if has_lid and on_lid(ga) != on_lid(gb):           # box <-> lid: cross the gap between them
            flip = on_lid(ga)
            if flip:
                (ax, ay), (bx, by) = (bx, by), (ax, ay)
            y = box_bottom + 24 + lane("gap") * LANE_GAP
            pts = [(ax, ay), (ax, y), (bx, y), (bx, by)]
            return pts[::-1] if flip else pts
        wall = wa if wa != "inside" else wb
        if wall == "top":
            y = box_top + inset + lane("top") * LANE_GAP
            return [(ax, ay), (ax, y), (bx, y), (bx, by)]
        if wall == "bottom":
            y = box_bottom - inset - lane("bottom") * LANE_GAP
            return [(ax, ay), (ax, y), (bx, y), (bx, by)]
        if wall == "left":
            x = box_left + inset + lane("left") * LANE_GAP
            return [(ax, ay), (x, ay), (x, by), (bx, by)]
        if wall == "right":
            x = box_right - inset - lane("right") * LANE_GAP
            return [(ax, ay), (x, ay), (x, by), (bx, by)]
        x = (ax + bx) / 2 + (lane("mid") % 5 - 2) * LANE_GAP   # board to board, or to the junction
        return [(ax, ay), (x, ay), (x, by), (bx, by)]

    out = []
    w = out.append
    w(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
      f'data-title="Wiring steps" data-step0="{html.escape(STEP0, quote=True)}" font-family="Segoe UI, Arial, sans-serif">')
    w('<style>.lbl{font-size:12px;fill:#333}'
      '.term{font-size:10px;fill:#111;font-weight:600;paint-order:stroke;stroke:#fff;stroke-width:3px}'
      '.panel{font-size:14px;font-weight:700;fill:#1f8a4c}'
      '.part{fill:#eef2f5;stroke:#78909c}.lidpart{fill:#e8f5e9;stroke:#2e7d32}'
      '.wire{fill:none;stroke-linecap:round;stroke-linejoin:round}'
      '.halo{fill:none;stroke:#fff;stroke-linecap:round;stroke-linejoin:round}'
      '.bb-part.done{opacity:.25}.cut{font-size:12px;fill:#1f8a4c;font-weight:700}</style>')
    w(f'<rect width="{width}" height="{height}" fill="#fff"/>')
    w(f'<text x="20" y="32" font-size="22" font-weight="700" fill="#1f8a4c">{html.escape(TITLE)}</text>')
    w(f'<text x="20" y="56" class="lbl">{html.escape(SUBTITLE)}</text>')
    if has_lid:
        w('<text x="20" y="74" class="lbl">Below it: the lid, flipped forward so you see its inside. '
          "Wires to the lid cross the gap between them.</text>")
    w(f'<text x="20" y="{92 if has_lid else 74}" class="lbl">Step through with Next: the current step glows, finished steps fade. '
      'Green numbers: how long to cut each wire.</text>')
    w(f'<text x="{box_left}" y="{box_top - 14}" class="panel">THE BOX, LID OFF</text>')
    w(f'<rect x="{box_left}" y="{box_top}" width="{box_w:.1f}" height="{box_h:.1f}" '
      'fill="#fafafa" stroke="#1c1c1c" stroke-width="6" rx="10"/>')
    if has_lid:
        w(f'<text x="{box_left}" y="{lid_top - 12}" class="panel">THE LID, FLIPPED FORWARD (inside up)</text>')
        w(f'<rect x="{box_left}" y="{lid_top}" width="{box_w:.1f}" height="{box_h:.1f}" '
          'fill="#f7faf7" stroke="#1c1c1c" stroke-width="3" stroke-dasharray="10 5" rx="10"/>')
        w(f'<text x="{box_right + 12:.0f}" y="{box_bottom - 4:.0f}" class="lbl">hinge edge</text>')
        w(f'<text x="{box_right + 12:.0f}" y="{lid_top + 14:.0f}" class="lbl">lid\'s hinge edge</text>')

    def outline(label):
        part = parts[label]
        lo, hi = world_box(part, models[part["model"]])
        (x0, y0), (x1, y1) = page(lo, part["group"]), page(hi, part["group"])
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        name = html.escape(NAMES.get(label, label))
        if has_lid and on_lid(part["group"]):
            if 0.8 < (x1 - x0) / max(y1 - y0, 1e-9) < 1.25:    # round-ish (a button, a light): a circle
                shape = f'<circle class="lidpart" cx="{(x0 + x1) / 2:.1f}" cy="{(y0 + y1) / 2:.1f}" r="{(x1 - x0) / 2:.1f}"/>'
            else:
                shape = f'<rect class="lidpart" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="3"/>'
            return shape + f'<text x="{(x0 + x1) / 2:.1f}" y="{y1 + 14:.1f}" text-anchor="middle" class="lbl">{name}</text>'
        shape = f'<rect class="part" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="3"/>'
        wall = where(part["group"], ((x0 + x1) / 2, (y0 + y1) / 2))
        if wall == "top":       # wall parts: a short label outside the box, so it isn't in the wires' way
            return shape + f'<text x="{(x0 + x1) / 2:.1f}" y="{y0 - 6:.1f}" text-anchor="middle" class="term">{name}</text>'
        if wall == "bottom":
            return shape + f'<text x="{(x0 + x1) / 2:.1f}" y="{y1 + 14:.1f}" text-anchor="middle" class="term">{name}</text>'
        if wall == "left":
            return shape + f'<text x="{x0 - 6:.1f}" y="{(y0 + y1) / 2 + 4:.1f}" text-anchor="end" class="term">{name}</text>'
        if wall == "right":
            return shape + f'<text x="{x1 + 6:.1f}" y="{(y0 + y1) / 2 + 4:.1f}" class="term">{name}</text>'
        return shape + f'<text x="{(x0 + x1) / 2:.1f}" y="{y1 - 6:.1f}" text-anchor="middle" class="lbl">{name}</text>'

    def junction_shape():
        x, y = page(JUNCTION["at"], JUNCTION["group"])
        half = 0.14 * JUNCTION["ports"] / 2 + 0.08
        slots = "".join(f'<rect x="{x + (i - (JUNCTION["ports"] - 1) / 2) * 0.14 * S - 3:.1f}" y="{y - 0.2 * S:.1f}" '
                        f'width="6" height="{0.4 * S:.1f}" fill="#ff8f00"/>' for i in range(JUNCTION["ports"]))
        return (f'<rect class="part" x="{x - half * S:.1f}" y="{y - 0.25 * S:.1f}" width="{2 * half * S:.1f}" '
                f'height="{0.5 * S:.1f}" rx="3" fill="#fff"/>' + slots +
                f'<text x="{x:.1f}" y="{y + 0.25 * S + 14:.1f}" text-anchor="middle" class="lbl">'
                f'{html.escape(JUNCTION["label"])}</text>')

    for n, text, mounts, wires in step_items:
        esc = html.escape(text, quote=True)
        for label in mounts:
            body = junction_shape() if JUNCTION and label == JUNCTION["name"] else outline(label)
            w(f'<g class="bb-part" data-step="{n}" data-name="{esc}">{body}</g>')
        if not wires:
            continue
        g = [f'<g class="bb-part" data-step="{n}" data-name="{esc}">']
        for colour, pts, ends in wires:
            spots = [(page(p, gr), gr, where(gr, page(p, gr))) for p, gr, _ in pts]
            path = []
            for a, b in zip(spots, spots[1:]):
                seg = route(a, b)
                path += seg if not path else seg[1:]
            d = " ".join(f"{x:.1f},{y:.1f}" for x, y in path)
            g.append(f'<polyline class="halo" stroke-width="7" points="{d}"/>')
            g.append(f'<polyline class="wire" stroke="{COLOURS[colour]}" stroke-width="3.2" points="{d}"/>')
            for ((x, y), gr, wh), name in zip(spots, ends):
                g.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{COLOURS[colour]}" stroke="#fff" stroke-width="1.5"/>')
                if JUNCTION and name.startswith(JUNCTION["name"] + "/"):
                    continue
                term = html.escape(name.split("/", 1)[1])
                if wh == "top":
                    g.append(f'<text x="{x:.1f}" y="{y + 16:.1f}" text-anchor="middle" class="term">{term}</text>')
                else:
                    g.append(f'<text x="{x + 7:.1f}" y="{y - 6:.1f}" class="term">{term}</text>')
        g.append("</g>")
        w("".join(g))

    # The numbered build list (the page reads data-text from it), with cut lengths.
    w(f'<text x="20" y="{list_top - 18}" font-size="16" font-weight="700">Build it in this order</text>')
    for i, (n, text, _, _) in enumerate(step_items):
        y = list_top + 8 + i * 30
        lengths = [f'{c["cut_in"]:g}' for c in cuts.get(n, [])]
        cut = (" · cut " + ", ".join(lengths) + " in") if lengths else ""
        w(f'<g class="bb-step" data-step="{n}" data-text="{html.escape(text + cut, quote=True)}">'
          f'<circle cx="34" cy="{y - 5}" r="11" fill="#1c1c1c"/>'
          f'<text x="34" y="{y - 1}" text-anchor="middle" font-size="11" fill="#fff" font-weight="700">{n}</text>'
          f'<text x="54" y="{y}" font-size="13">{html.escape(text)}'
          f'<tspan class="cut">{html.escape(cut)}</tspan></text></g>')
    allowance = f"+{(BEND_ALLOWANCE - 1) * 100:.0f}% for bends, +{STRIP_ALLOWANCE:g} in for stripping, rounded up"
    w(f'<text x="20" y="{height - 16}" class="lbl">Terminal spots marked GUESS in make_wiring_steps.py must be '
      f"checked against the real parts' printing. Cut lengths: the wire's path in the pulled-apart 3D view "
      f"(lid wires: with the lid flipped forward), {allowance}.</text>")
    w("</svg>")
    with open(os.path.join(HERE, "wiring-steps.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
