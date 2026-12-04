"""
check_fit.py
-----------------------------------------------------------------------------
Checks that the real part models don't hit each other where the 3D viewer puts
them. It reads the shapes (assembly/part-models-data.js) and the positions
(assembly/part-layout.js, the same file the viewer uses), then prints the
smallest gap between every pair of parts that come close, and warns about any
that touch or overlap.

In the Forced Perspective project it caught a 52 mm button switch going
through the Arduino, and both boards hitting the box's lid-screw posts.

Copy this script into the project's models/ folder and run it after moving
anything in part-layout.js (and after pack_for_viewer.py):
    python models/check_fit.py
It ends with "Nothing touches" or a list of problems (and exit code 1).

How it works: it scatters points over every part's surface (one every ~0.4 mm),
puts them where part-layout.js says, and measures from each part's points to
every other part's points near where their outlines meet, with OpenCV's fast
nearest-point search. Parts that overlap always have surfaces crossing, so they
show up as a gap of 0.

Needs:  python -m pip install numpy opencv-python
-----------------------------------------------------------------------------
"""

import base64
import json
import os
import sys

import cv2            # only for its fast nearest-point search
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ----- Settings -----------------------------------------------------------------
ASSEMBLY = os.path.join(HERE, "..", "assembly")
TOUCHING_MM = 0.5     # closer than this counts as touching
CLOSE_MM = 5.0        # report pairs closer than this
POINT_SPACING_MM = 0.4


def read_js_object(path, name):
    """The {...} after 'const <name> =' in a .js file, read as JSON."""
    text = open(path, encoding="utf-8").read()
    start = text.index("{", text.index("const " + name))
    return json.loads(text[start:text.rindex("}") + 1])


def turn_matrix(spec):
    rows = []
    for s in spec.split(","):
        s = s.strip().upper()
        row = [0, 0, 0]
        row["XYZ".index(s.replace("-", ""))] = -1 if s.startswith("-") else 1
        rows.append(row)
    return np.array(rows, dtype=float)


def surface_points(model):
    """Points scattered over the model's triangles, in mm (STL axes)."""
    points = np.frombuffer(base64.b64decode(model["positions"]), dtype=np.float32).reshape(-1, 3)
    index = np.frombuffer(base64.b64decode(model["indices"]), dtype=np.uint32).reshape(-1, 3)
    tri = points[index].astype(float)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    counts = np.maximum(1, (area / POINT_SPACING_MM ** 2).astype(int))
    rng = np.random.default_rng(1)          # the same points every run
    which = np.repeat(np.arange(len(tri)), counts)
    u, v = rng.random(len(which)), rng.random(len(which))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    return np.vstack([a[which] + u[:, None] * (b - a)[which] + v[:, None] * (c - a)[which], points])


def matches(label, pattern):
    return label.startswith(pattern[:-1]) if pattern.endswith("*") else label == pattern


def allowed(a, b, layout):
    """True if this pair is meant to touch, or one goes through a hole in the other."""
    for x, y in layout.get("meantToTouch", []) + layout.get("mountedThrough", []):
        if (matches(a, x) and matches(b, y)) or (matches(b, x) and matches(a, y)):
            return True
    return False


def smallest_gap(pa, pb, reach):
    """Smallest distance between two point clouds (mm), or None if they're further apart than reach."""
    lo, hi = np.maximum(pa.min(0), pb.min(0)) - reach, np.minimum(pa.max(0), pb.max(0)) + reach
    if (lo > hi).any():
        return None
    pa = pa[((pa >= lo) & (pa <= hi)).all(1)]
    pb = pb[((pb >= lo) & (pb <= hi)).all(1)]
    if len(pa) == 0 or len(pb) == 0:
        return None
    search = cv2.flann_Index(pb.astype(np.float32), dict(algorithm=1, trees=4))
    _, squared = search.knnSearch(pa.astype(np.float32), 1, params=dict(checks=64))
    best = float(np.sqrt(squared.min()))
    return best if best < reach else None


def main():
    models = read_js_object(os.path.join(ASSEMBLY, "part-models-data.js"), "PART_MODELS")
    layout = read_js_object(os.path.join(ASSEMBLY, "part-layout.js"), "PART_LAYOUT")
    to_mm = 25.4 if layout.get("units", "inches") == "inches" else 1.0

    clouds = {}
    for p in layout["parts"]:
        if p["model"] not in models:
            print(f"part-layout.js: no model called '{p['model']}' ({p['label']}). Run pack_for_viewer.py?")
            continue
        clouds[p["label"]] = surface_points(models[p["model"]]) @ turn_matrix(p["turn"]).T + np.array(p["at"]) * to_mm

    labels = list(clouds)
    problems, close = [], []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            if allowed(a, b, layout):
                continue
            gap = smallest_gap(clouds[a], clouds[b], CLOSE_MM)
            if gap is None:
                continue
            (problems if gap < TOUCHING_MM else close).append((gap, a, b))

    print(f"Checked {len(labels)} placed parts.")
    if close:
        print("Closest pairs:")
        for gap, a, b in sorted(close):
            print(f"  {gap:5.1f} mm  ({gap / 25.4:.2f} in)   {a}  ~  {b}")
    if problems:
        print("\nTOUCHING OR OVERLAPPING:")
        for gap, a, b in sorted(problems):
            print(f"  {a}  x  {b}  (gap {gap:.1f} mm)")
        print("\nMove them in part-layout.js (or list the pair in meantToTouch if that's on purpose).")
        sys.exit(1)
    print("\nNothing touches." + (" The first pair above is the tightest spot." if close else ""))


main()
