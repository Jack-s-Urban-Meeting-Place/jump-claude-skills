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
Then it runs assembly/update_docs.py so the viewer gets the new drawing.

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
control box. The example wires the template's example solenoid to a lever connector:
replace TITLE, ENCLOSURE, JUNCTION, TERMINALS and STEPS with the project's own.)
-----------------------------------------------------------------------------
"""

import html
import json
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


def main():
    layout = read_js_object(os.path.join(ASSEMBLY, "part-layout.js"), "PART_LAYOUT")
    models = read_js_object(os.path.join(ASSEMBLY, "part-models-data.js"), "PART_MODELS")
    parts = {p["label"]: p for p in layout["parts"]}
    if ENCLOSURE.get("label"):
        box_lo, box_hi = world_box(parts[ENCLOSURE["label"]], models[parts[ENCLOSURE["label"]]["model"]])
    else:
        box_lo, box_hi = list(ENCLOSURE["from"]), list(ENCLOSURE["to"])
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
                            "radius": 0.05 if colour in THICK else 0.035, "points": path})

    with open(os.path.join(ASSEMBLY, "wiring-data.js"), "w", encoding="utf-8") as f:
        f.write("// wiring-data.js: MADE BY images/make_wiring_steps.py, don't edit by hand.\n")
        f.write("// Every wire as a 3D path (inches; each point is [explode group, x, y, z]), numbered by its\n")
        f.write("// build step on the Wiring steps page, and where the junction (lever connector) sits.\n")
        f.write("const WIRING_DATA = " + json.dumps({"junction": JUNCTION, "wires": wires3d}) + ";\n")

    write_svg(models, parts, step_items, box_lo, box_hi)
    print(f"Saved images/wiring-steps.svg and assembly/wiring-data.js ({len(STEPS)} steps, {len(wires3d)} wires)")
    subprocess.run([sys.executable, os.path.join(ASSEMBLY, "update_docs.py")], check=False)


# ----- The drawing ----------------------------------------------------------------------

def write_svg(models, parts, step_items, box_lo, box_hi):
    S = 104                                    # pixels per inch
    left, top = 150, 130
    u0, u1 = box_lo[ACROSS], box_hi[ACROSS]
    v0, v1 = sorted((DOWN_SIGN * box_lo[DOWN], DOWN_SIGN * box_hi[DOWN]))
    pu = lambda p: left + (p[ACROSS] - u0) * S
    pv = lambda p: top + (DOWN_SIGN * p[DOWN] - v0) * S
    width = int(left + (u1 - u0) * S + 170)
    list_top = int(top + (v1 - v0) * S + 70)
    height = list_top + 28 * len(step_items) + 40
    out = []
    w = out.append
    w(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
      f'data-title="Wiring steps" data-step0="{html.escape(STEP0, quote=True)}" font-family="Segoe UI, Arial, sans-serif">')
    w('<style>.lbl{font-size:12px;fill:#333}.term{font-size:10px;fill:#111;font-weight:600}'
      '.lidpart{fill:#e8f5e9;fill-opacity:.55;stroke:#2e7d32;stroke-dasharray:5 3}'
      '.part{fill:#f4f6f8;stroke:#455a64}.wire{fill:none;stroke-linecap:round;stroke-linejoin:round}'
      '.halo{fill:none;stroke:#fff;stroke-linecap:round;stroke-linejoin:round}</style>')
    w(f'<rect width="{width}" height="{height}" fill="#fff"/>')
    w(f'<text x="20" y="32" font-size="22" font-weight="700" fill="#1f8a4c">{html.escape(TITLE)}</text>')
    w(f'<text x="20" y="56" class="lbl">{html.escape(SUBTITLE)} Dashed green: parts in the lid.</text>')
    w(f'<rect x="{left}" y="{top}" width="{(u1 - u0) * S:.1f}" height="{(v1 - v0) * S:.1f}" '
      'fill="#fafafa" stroke="#1c1c1c" stroke-width="6" rx="10"/>')

    def outline(label):
        part = parts[label]
        lo, hi = world_box(part, models[part["model"]])
        x0, x1 = pu(lo), pu(hi)
        y0, y1 = sorted((pv(lo), pv(hi)))
        lid = GROUP_LEAVES.get(part["group"]) == "in"
        name = html.escape(NAMES.get(label, label))
        if lid:
            shape = f'<circle class="lidpart" cx="{(x0 + x1) / 2:.1f}" cy="{(y0 + y1) / 2:.1f}" r="{(x1 - x0) / 2:.1f}"/>'
        else:
            shape = f'<rect class="part" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="3"/>'
        return shape + f'<text x="{(x0 + x1) / 2:.1f}" y="{y1 + 14:.1f}" text-anchor="middle" class="lbl">{name}</text>'

    def junction_shape():
        p = list(JUNCTION["at"])
        half = 0.14 * JUNCTION["ports"] / 2 + 0.08
        x, y = pu(p), pv(p)
        slots = "".join(f'<rect x="{x + (i - (JUNCTION["ports"] - 1) / 2) * 0.14 * S - 3:.1f}" y="{y - 0.2 * S:.1f}" '
                        f'width="6" height="{0.4 * S:.1f}" fill="#ff8f00"/>' for i in range(JUNCTION["ports"]))
        return (f'<rect class="part" x="{x - half * S:.1f}" y="{y - 0.25 * S:.1f}" width="{2 * half * S:.1f}" '
                f'height="{0.5 * S:.1f}" rx="3"/>' + slots +
                f'<text x="{x:.1f}" y="{y + 0.25 * S + 14:.1f}" text-anchor="middle" class="lbl">{html.escape(JUNCTION["label"])}</text>')

    for n, text, mounts, wires in step_items:
        esc = html.escape(text, quote=True)
        for label in mounts:
            body = junction_shape() if JUNCTION and label == JUNCTION["name"] else outline(label)
            w(f'<g class="bb-part" data-step="{n}" data-name="{esc}">{body}</g>')
        if wires:
            g = [f'<g class="bb-part" data-step="{n}" data-name="{esc}">']
            for colour, pts, ends in wires:
                d = " ".join(f'{pu(p):.1f},{pv(p):.1f}' for p, _, _ in pts)
                dashed = ' stroke-dasharray="7 4"' if any(GROUP_LEAVES.get(gr) == "in" for _, gr, _ in pts) else ""
                g.append(f'<polyline class="halo" stroke-width="7" points="{d}"/>')
                g.append(f'<polyline class="wire" stroke="{COLOURS[colour]}" stroke-width="3.5"{dashed} points="{d}"/>')
                for (p, gr, _), name in zip(pts, ends):
                    g.append(f'<circle cx="{pu(p):.1f}" cy="{pv(p):.1f}" r="4" fill="{COLOURS[colour]}" stroke="#fff"/>')
                    if len(ends) == 2 and not (JUNCTION and name.startswith(JUNCTION["name"] + "/")):
                        g.append(f'<text x="{pu(p) + 6:.1f}" y="{pv(p) - 5:.1f}" class="term">'
                                 f'{html.escape(name.split("/", 1)[1])}</text>')
            g.append("</g>")
            w("".join(g))

    # The numbered build list under the drawing (the page reads data-text from it).
    w(f'<text x="20" y="{list_top - 18}" font-size="16" font-weight="700">Build it in this order</text>')
    for i, (n, text, _, _) in enumerate(step_items):
        y = list_top + 6 + i * 28
        w(f'<g class="bb-step" data-step="{n}" data-text="{html.escape(text, quote=True)}">'
          f'<circle cx="34" cy="{y - 5}" r="11" fill="#1c1c1c"/>'
          f'<text x="34" y="{y - 1}" text-anchor="middle" font-size="11" fill="#fff" font-weight="700">{n}</text>'
          f'<text x="54" y="{y}" font-size="13">{html.escape(text)}</text></g>')
    w(f'<text x="20" y="{height - 14}" class="lbl">Terminal spots marked GUESS in make_wiring_steps.py must be '
      'checked against the real parts\' printing.</text>')
    w("</svg>")
    with open(os.path.join(HERE, "wiring-steps.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
