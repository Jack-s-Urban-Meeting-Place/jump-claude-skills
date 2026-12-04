"""
fit_primitives.py
-----------------------------------------------------------------------------
Step 6 of the photo scan: rebuilds the scanned object out of simple shapes
(boxes and cylinders) with truly flat faces, straight edges and rounded edges
(fillets), the way a person would model it in CAD. The scan is lumpy; this
model is clean, and every size in it is a number you can read and change.

How it works, in plain words:
  1. Squares it up: turns the scan so its main walls face along x and z.
  2. Finds flat faces: groups of triangles that face the same way at the same
     height. Each becomes an exactly flat wall at the measured position.
  3. Finds cylinders: curved areas whose facing directions all point away from
     one line (a lens, a knob, a post).
  4. Fills the shape with boxes: it cuts space ONLY along the flat faces it
     found, keeps the pieces that are inside the scan, and merges them into as
     few boxes as it can. So every box face lies on a measured wall.
  5. Guesses fillets: on each outside edge it measures how far the scan's
     surface sits back from the sharp corner. A rounded edge of radius r sits
     back 0.414 r, so r = 2.414 x that gap.
  6. Writes everything as a Blender script in the part-model-from-datasheet style
     (every size tagged SCAN), plus a report and a JSON file. Run that script to
     get the STL; edit it to fix sizes from a datasheet (tag DRAWING) or calipers.

Run it with:
    python fit_primitives.py scan/model/my-object.ply --name my-object
Makes, in the same folder (or --output):
    my-object-primitives.json       what it found (planes, cylinders, boxes, fillets)
    make_my-object-primitives.py    the Blender script (needs blender_helpers.py beside it)
    my-object-primitives-report.txt the same in plain words
Then:
    blender -b --python make_my-object-primitives.py     -> my-object-primitives-mm.stl + views
    python compare_to_scan.py my-object.ply my-object-primitives-mm.stl   -> how close it is

Units: the scan is in inches (y up); the Blender script and STL are in millimetres,
Z up, the object's bottom on Z = 0 and centred on X = Y = 0 (like the part models).
Needs: numpy, opencv-python.
-----------------------------------------------------------------------------
"""

import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mesh_tools import nearest_distance, read_mesh, sample_surface, triangle_normals

# ----- Settings (inches) ---------------------------------------------------------
FACE_ANGLE = 15            # a triangle within this many degrees of an axis counts as facing it
PLANE_BIN = 0.01           # flat faces are found to this step
MIN_PLANE_AREA = 0.04      # square inches: smaller flat patches are ignored (scan noise)
MIN_FEATURE = 0.06         # walls closer together than this are treated as one; thinner boxes are dropped
CYLINDER_TOLERANCE = 0.03  # a curved triangle is "on" a cylinder if it's this close to it
MIN_CYLINDER_ARC = 150     # degrees of the circle the scan must show before it counts as a cylinder
HOLE_SIZE = (0.08, 0.6)    # inches across: round holes this size are looked for (screw holes, cheese plates)
STEP_SLICE = 0.08          # a cylinder's diameter is measured in slices this long, to find steps (a lens's rings)
MIN_STEP = 0.04            # a change in radius bigger than this starts a new step
MIN_STEP_LENGTH = 0.12     # steps shorter than this join their neighbour
MIN_BOX_VOLUME = 0.004     # cubic inches (65 cubic mm): smaller boxes are scan noise
FILL_SHARE = 0.5           # a cell between cut lines is solid if this share of it is inside the scan
SHARP_GAP = 0.012          # an edge whose surface sits back less than this is sharp (no fillet)
MM = 25.4


# ----- 1. Squaring it up ----------------------------------------------------------

def best_turn(normals, areas):
    """The turn (degrees, around the up axis) that lines the walls up with x and z."""
    walls = np.abs(normals[:, 1]) < 0.3
    angle = np.degrees(np.arctan2(normals[walls, 2], normals[walls, 0])) % 90
    histogram, _ = np.histogram(angle, bins=180, range=(0, 90), weights=areas[walls])
    smooth = sum(np.roll(histogram, k) * w for k, w in zip(range(-3, 4), (1, 2, 4, 6, 4, 2, 1)))
    peak = (np.argmax(smooth) + 0.5) * 0.5
    return peak if peak < 45 else peak - 90


def turn_y(points, degrees):
    """Turns points around the up (y) axis so a wall at `degrees` faces +x."""
    a = math.radians(-degrees)
    c, s = math.cos(a), math.sin(a)
    out = points.copy()
    out[:, 0] = c * points[:, 0] - s * points[:, 2]
    out[:, 2] = s * points[:, 0] + c * points[:, 2]
    return out


# ----- 2. Flat faces ----------------------------------------------------------------

def find_planes(normals, areas, middles):
    """Flat faces facing +x, -x, +y, -y, +z, -z. Returns a list of dicts."""
    planes = []
    limit = math.cos(math.radians(FACE_ANGLE))
    for axis in range(3):
        for sign in (1, -1):
            facing = normals[:, axis] * sign > limit
            if not facing.any():
                continue
            where = middles[facing, axis]
            lo, hi = where.min() - 0.05, where.max() + 0.05
            bins = max(3, int((hi - lo) / PLANE_BIN))
            histogram, edges = np.histogram(where, bins=bins, range=(lo, hi), weights=areas[facing])
            smooth = np.convolve(histogram, [1, 2, 3, 2, 1], "same") / 3
            for i in np.argsort(smooth)[::-1]:
                if smooth[i] < MIN_PLANE_AREA:
                    break
                centre = (edges[i] + edges[i + 1]) / 2
                if any(p["axis"] == axis and p["sign"] == sign and abs(p["at"] - centre) < MIN_FEATURE for p in planes):
                    continue
                near = facing & (np.abs(middles[:, axis] - centre) < 0.03)
                at = float(np.average(middles[near, axis], weights=areas[near]))
                others = [k for k in range(3) if k != axis]
                spread = middles[near][:, others]
                planes.append({"axis": axis, "sign": sign, "at": round(at, 4), "area": round(float(areas[near].sum()), 3),
                               "from": spread.min(0).round(3).tolist(), "to": spread.max(0).round(3).tolist()})
    return planes


# ----- 3. Cylinders --------------------------------------------------------------------

def find_cylinders(normals, areas, middles, rng):
    """Cylinders along x, y or z, from triangles whose facing turns around one line."""
    found = []
    limit = math.cos(math.radians(FACE_ANGLE))
    for axis in range(3):
        a, b = [k for k in range(3) if k != axis]
        curved = (np.abs(normals[:, axis]) < 0.25) & (np.abs(normals[:, a]) < limit) & (np.abs(normals[:, b]) < limit)
        index = np.nonzero(curved)[0]
        for _ in range(4):                               # up to 4 cylinders per direction
            if len(index) < 30:
                break
            p, n = middles[index][:, [a, b]], normals[index][:, [a, b]]
            n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            best = None
            for _ in range(400):                         # RANSAC: two triangles fix a circle
                i, j = rng.choice(len(index), 2, replace=False)
                # Their facing lines p - t n meet at the circle's middle.
                m = np.array([n[i], -n[j]]).T
                if abs(np.linalg.det(m)) < 0.2:
                    continue
                t = np.linalg.solve(m, p[i] - p[j])
                if t[0] <= 0.02 or t[1] <= 0.02 or abs(t[0] - t[1]) > 0.05 * max(t):
                    continue
                centre, radius = p[i] - t[0] * n[i], (t[0] + t[1]) / 2
                offset = p - centre
                dist = np.linalg.norm(offset, axis=1)
                ok = (np.abs(dist - radius) < CYLINDER_TOLERANCE) & ((offset * n).sum(1) > 0.85 * dist)
                score = areas[index][ok].sum()
                if best is None or score > best[0]:
                    best = (score, centre, radius, ok)
            if best is None or best[0] < MIN_PLANE_AREA * 3:
                break
            score, centre, radius, ok = best
            members = index[ok]
            # Refine the circle with all its triangles (least squares), and check how much of it shows.
            pts = middles[members][:, [a, b]]
            A = np.c_[2 * pts, np.ones(len(pts))]
            sol, *_ = np.linalg.lstsq(A, (pts ** 2).sum(1), rcond=None)
            centre = sol[:2]
            radius = math.sqrt(max(sol[2] + centre @ centre, 1e-9))
            angles = np.degrees(np.arctan2(pts[:, 1] - centre[1], pts[:, 0] - centre[0]))
            covered = np.count_nonzero(np.histogram(angles, bins=36, range=(-180, 180))[0]) * 10
            if covered >= MIN_CYLINDER_ARC:
                found.append({"axis": axis, "centre": centre, "members": members})
            index = index[~ok]
    return stepped(join_same_cylinders(found), middles, areas)


def join_same_cylinders(found):
    """Two finds around the same line (a lens found twice, at two of its diameters) become one."""
    joined = []
    for c in sorted(found, key=lambda c: -len(c["members"])):
        twin = next((j for j in joined if j["axis"] == c["axis"] and np.hypot(*(j["centre"] - c["centre"])) < 0.15), None)
        if twin is None:
            joined.append(dict(c))
        else:
            twin["members"] = np.union1d(twin["members"], c["members"])
    return joined


def stepped(cylinders, middles, areas):
    """Measures each cylinder's radius slice by slice along its length, and splits it into steps
    wherever the radius changes (a lens has rings of different sizes)."""
    steps = []
    for c in cylinders:
        axis, centre, members = c["axis"], c["centre"], c["members"]
        a, b = [k for k in range(3) if k != axis]
        along = middles[members, axis]
        radius = np.hypot(middles[members, a] - centre[0], middles[members, b] - centre[1])
        start, end = np.percentile(along, 1), np.percentile(along, 99)
        slices = []
        for s in np.arange(start, end, STEP_SLICE):
            here = (along >= s) & (along < s + STEP_SLICE)
            if np.count_nonzero(here) >= 3:
                # The outside of the slice: the scan's surface, not anything inside it.
                slices.append([s, min(s + STEP_SLICE, end), float(np.percentile(radius[here], 75))])
        if not slices:
            continue
        groups = [slices[0][:]]
        for s0, s1, r in slices[1:]:
            g = groups[-1]
            if abs(r - g[2]) <= MIN_STEP and s0 - g[1] < 2 * STEP_SLICE:
                length_before = g[1] - g[0]
                g[2] = (g[2] * length_before + r * (s1 - s0)) / (length_before + s1 - s0)
                g[1] = s1
            else:
                groups.append([s0, s1, r])
        # Short steps join whichever neighbour is closest in size.
        changed = True
        while changed and len(groups) > 1:
            changed = False
            for i, g in enumerate(groups):
                if g[1] - g[0] < MIN_STEP_LENGTH:
                    j = i - 1 if i == len(groups) - 1 or (i > 0 and abs(groups[i - 1][2] - g[2]) < abs(groups[i + 1][2] - g[2])) else i + 1
                    n = groups[j]
                    total = (n[1] - n[0]) + (g[1] - g[0])
                    n[2] = (n[2] * (n[1] - n[0]) + g[2] * (g[1] - g[0])) / total
                    n[0], n[1] = min(n[0], g[0]), max(n[1], g[1])
                    groups.pop(i)
                    changed = True
                    break
        angles = np.degrees(np.arctan2(middles[members, b] - centre[1], middles[members, a] - centre[0]))
        covered = int(np.count_nonzero(np.histogram(angles, bins=36, range=(-180, 180))[0]) * 10)
        for s0, s1, r in groups:
            steps.append({"axis": axis, "centre": [round(float(v), 4) for v in centre], "radius": round(float(r), 4),
                          "from": round(float(s0), 4), "to": round(float(s1), 4), "arc": covered,
                          "area": round(float(areas[members][(along >= s0) & (along <= s1)].sum()), 3)})
    return steps


def inside_cylinder(points, cyl, grow=0.0):
    a, b = [k for k in range(3) if k != cyl["axis"]]
    d = np.hypot(points[:, a] - cyl["centre"][0], points[:, b] - cyl["centre"][1])
    along = points[:, cyl["axis"]]
    return (d < cyl["radius"] + grow) & (along > cyl["from"] - grow) & (along < cyl["to"] + grow)


def find_holes(normals, areas, middles, rng):
    """Round holes along x, y or z: curved surface that faces IN toward one line.
    Only holes between HOLE_SIZE[0] and HOLE_SIZE[1] across are looked for."""
    holes = []
    limit = math.cos(math.radians(FACE_ANGLE))
    for axis in range(3):
        a, b = [k for k in range(3) if k != axis]
        curved = (np.abs(normals[:, axis]) < 0.35) & (np.abs(normals[:, a]) < limit) & (np.abs(normals[:, b]) < limit)
        index = np.nonzero(curved)[0]
        for _ in range(40):
            if len(index) < 6:
                break
            p, n = middles[index][:, [a, b]], normals[index][:, [a, b]]
            n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            best = None
            for _ in range(600):
                i = rng.integers(len(index))
                # Pair it with a nearby triangle, so both are likely on the same small hole.
                near = np.nonzero(np.linalg.norm(p - p[i], axis=1) < HOLE_SIZE[1])[0]
                if len(near) < 3:
                    continue
                j = rng.choice(near)
                m = np.array([n[i], -n[j]]).T
                if abs(np.linalg.det(m)) < 0.3:
                    continue
                t_ = np.linalg.solve(m, p[i] - p[j])
                # Facing IN: the middle is in FRONT of the surface (positive t along the normal).
                if t_[0] >= 0 or t_[1] >= 0:
                    continue
                radius = -(t_[0] + t_[1]) / 2
                if not (HOLE_SIZE[0] / 2 <= radius <= HOLE_SIZE[1] / 2) or abs(t_[0] - t_[1]) > 0.15 * radius:
                    continue
                centre = p[i] - t_[0] * n[i]
                offset = p - centre
                dist = np.linalg.norm(offset, axis=1)
                ok = (np.abs(dist - radius) < max(0.02, 0.15 * radius)) & ((offset * n).sum(1) < -0.8 * dist)
                score = np.count_nonzero(ok)
                if best is None or score > best[0]:
                    best = (score, centre, radius, ok)
            if best is None or best[0] < 6:
                break
            _, centre, radius, ok = best
            members = index[ok]
            angles = np.degrees(np.arctan2(middles[members, b] - centre[1], middles[members, a] - centre[0]))
            covered = np.count_nonzero(np.histogram(angles, bins=12, range=(-180, 180))[0]) * 30
            along = middles[members, axis]
            if covered >= 210:
                holes.append({"axis": axis, "centre": [round(float(v), 4) for v in centre], "radius": round(float(radius), 4),
                              "from": round(float(along.min()), 4), "to": round(float(along.max()), 4), "arc": int(covered)})
            index = index[~ok]
    return holes


def real_hole(hole, xyz, tri):
    """A real hole is empty along its middle line and has material all the way round it.
    (The inside curve of a corner or a recess looks like part of a hole, but fails this.)"""
    axis = hole["axis"]
    a, b = [k for k in range(3) if k != axis]
    along = np.linspace(hole["from"], hole["to"], 5)[1:-1]
    middle = np.zeros((len(along), 3))
    middle[:, axis], middle[:, a], middle[:, b] = along, hole["centre"][0], hole["centre"][1]
    angles = np.radians(np.arange(0, 360, 30))
    ring = np.zeros((len(along) * len(angles), 3))
    ring[:, axis] = np.repeat(along, len(angles))
    r = hole["radius"] * 1.6
    ring[:, a] = hole["centre"][0] + r * np.tile(np.cos(angles), len(along))
    ring[:, b] = hole["centre"][1] + r * np.tile(np.sin(angles), len(along))
    inside = inside_scan(np.vstack([middle, ring]), xyz, tri)
    return (not inside[:len(along)].any()) and inside[len(along):].mean() >= 0.85


# ----- 4. Inside or outside the scan -------------------------------------------------

def inside_scan(points, xyz, tri):
    """True for points inside the scanned surface: straight lines in 3 directions,
    count how often each crosses the surface (odd = inside), and take the majority.
    Three directions make it forgiving of small holes in the scan."""
    votes = np.zeros(len(points), int)
    for axis in range(3):
        a, b = [k for k in range(3) if k != axis]
        A, B, C = xyz[tri[:, 0]], xyz[tri[:, 1]], xyz[tri[:, 2]]
        lo = np.minimum(np.minimum(A, B), C)
        hi = np.maximum(np.maximum(A, B), C)
        # Group the queries by a coarse grid, so each one only tests the triangles near its line.
        cell = 0.25
        keys = np.floor(points[:, [a, b]] / cell).astype(int)
        crossings = np.zeros(len(points), int)
        for key in np.unique(keys, axis=0):
            q = np.nonzero((keys == key).all(1))[0]
            box_lo, box_hi = key * cell, (key + 1) * cell
            near = np.nonzero((lo[:, a] <= box_hi[0]) & (hi[:, a] >= box_lo[0]) &
                              (lo[:, b] <= box_hi[1]) & (hi[:, b] >= box_lo[1]))[0]
            if not len(near):
                continue
            # 2D point-in-triangle test in the (a, b) plane, then the crossing height along the axis.
            pa, pb = points[q, a][:, None], points[q, b][:, None]
            ax, ay = A[near, a], A[near, b]
            bx, by = B[near, a], B[near, b]
            cx, cy = C[near, a], C[near, b]
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            d = np.where(np.abs(d) < 1e-12, 1e-12, d)
            w1 = ((by - cy) * (pa - cx) + (cx - bx) * (pb - cy)) / d
            w2 = ((cy - ay) * (pa - cx) + (ax - cx) * (pb - cy)) / d
            w3 = 1 - w1 - w2
            hit = (w1 >= 0) & (w2 >= 0) & (w3 >= 0)
            height = w1 * A[near, axis] + w2 * B[near, axis] + w3 * C[near, axis]
            above = hit & (height > points[q, axis][:, None])
            crossings[q] = above.sum(1)
        votes += crossings % 2
    return votes >= 2


# ----- 5. Boxes from the cut lines ---------------------------------------------------

def cut_lines(planes, cylinders, low, high):
    """Where space may be cut, along each axis: at every flat face, cylinder end, and the outside.
    Positions closer than MIN_FEATURE are one cut, placed at the most trustworthy of them:
    a big flat face first, then a cylinder end, then the scan's outermost point (which is
    noisy: a lone bump sticks out past the real wall)."""
    lines = []
    for axis in range(3):
        candidates = [(low[axis], 0.0), (high[axis], 0.0)]
        candidates += [(p["at"], 10 + p["area"]) for p in planes if p["axis"] == axis]
        candidates += [(v, 5.0) for c in cylinders if c["axis"] == axis for v in (c["from"], c["to"])]
        candidates = sorted(c for c in candidates if low[axis] - 1e-6 <= c[0] <= high[axis] + 1e-6)
        chosen, group = [], [candidates[0]]
        for c in candidates[1:]:
            if c[0] - group[0][0] < MIN_FEATURE:
                group.append(c)
            else:
                chosen.append(max(group, key=lambda g: g[1])[0])
                group = [c]
        chosen.append(max(group, key=lambda g: g[1])[0])
        lines.append(np.array(chosen))
    return lines


def reach_into_neighbours(cylinders, xyz, tri):
    """A cylinder standing on something (a boss on a block, a lens on a body) should touch it.
    The scan puts the end a little short, which would leave a thin gap: if the scan is solid
    just past an end, push that end 0.04 in (1 mm) into it, so the two join."""
    out = []
    for c in cylinders:
        c = dict(c)
        a, b = [k for k in range(3) if k != c["axis"]]
        for end, step in (("from", -1), ("to", 1)):
            probe = np.zeros((1, 3))
            probe[0, c["axis"]] = c[end] + step * MIN_FEATURE
            probe[0, a], probe[0, b] = c["centre"]
            if inside_scan(probe, xyz, tri)[0]:
                c[end] = round(c[end] + step * 0.04, 4)
        out.append(c)
    return out


def tangent_to_cylinder(plane, cylinders):
    """A flat patch along the side of a cylinder (its flattest strip) isn't a real wall."""
    for c in cylinders:
        if c["axis"] == plane["axis"]:
            continue
        others = [k for k in range(3) if k != c["axis"]]
        slot = others.index(plane["axis"])
        # Either side: a hole's wall faces inward, a cylinder's outward.
        if abs(abs(plane["at"] - c["centre"][slot]) - c["radius"]) < 2 * CYLINDER_TOLERANCE:
            return True
    return False


def drop_needless_cuts(filled, lines):
    """A cut with the same pattern of solid cells on both sides changes nothing: remove it.
    Fewer cuts means fewer, bigger boxes."""
    lines = [l.copy() for l in lines]
    changed = True
    while changed:
        changed = False
        for axis in range(3):
            for i in range(1, filled.shape[axis]):
                if np.array_equal(filled.take(i - 1, axis=axis), filled.take(i, axis=axis)):
                    filled = np.delete(filled, i, axis=axis)
                    lines[axis] = np.delete(lines[axis], i)
                    changed = True
                    break
    return filled, lines


def filled_cells(lines, xyz, tri, cylinders, holes=()):
    """For every cell between cut lines: is it (mostly) inside the scan and not part of a cylinder?
    A hole's space counts as solid here: the holes are cut out afterwards, so the boxes stay whole."""
    nx, ny, nz = (len(l) - 1 for l in lines)
    # 27 test points per cell (a 3x3x3 pattern); filled if FILL_SHARE of them are inside.
    fractions = np.array([1 / 6, 0.5, 5 / 6])
    grids = [l[:-1, None] + np.diff(l)[:, None] * fractions for l in lines]
    gx, gy, gz = np.meshgrid(grids[0].ravel(), grids[1].ravel(), grids[2].ravel(), indexing="ij")
    points = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], 1)
    inside = inside_scan(points, xyz, tri)
    for h in holes:
        inside |= inside_cylinder(points, h)
    for c in cylinders:                     # space a cylinder already fills isn't box material
        inside &= ~inside_cylinder(points, c, grow=CYLINDER_TOLERANCE)
    return inside.reshape(nx, 3, ny, 3, nz, 3).mean((1, 3, 5)) >= FILL_SHARE


def merge_into_boxes(filled, lines):
    """Greedy: from each unused filled cell, grow the biggest box of filled cells (tries 3 growth orders)."""
    used = np.zeros_like(filled)
    sizes = [np.diff(l) for l in lines]
    boxes = []
    for start in zip(*np.nonzero(filled)):
        if used[start]:
            continue
        best = None
        for order in ((0, 2, 1), (2, 0, 1), (1, 0, 2)):
            lo, hi = list(start), [s + 1 for s in start]
            for axis in order:
                while hi[axis] < filled.shape[axis]:
                    grow = [slice(lo[k], hi[k]) if k != axis else slice(hi[axis], hi[axis] + 1) for k in range(3)]
                    if filled[tuple(grow)].all() and not used[tuple(grow)].any():
                        hi[axis] += 1
                    else:
                        break
            volume = np.prod([sizes[k][lo[k]:hi[k]].sum() for k in range(3)])
            if best is None or volume > best[0]:
                best = (volume, lo[:], hi[:])
        _, lo, hi = best
        used[tuple(slice(lo[k], hi[k]) for k in range(3))] = True
        boxes.append([[float(lines[k][lo[k]]), float(lines[k][hi[k]])] for k in range(3)])
    return boxes


def join_touching_boxes(boxes):
    """Two boxes that share a whole face are really one box: join them, until none are left."""
    boxes = [list(map(list, b)) for b in boxes]
    joined = True
    while joined:
        joined = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                A, B = boxes[i], boxes[j]
                for k in range(3):
                    others = [m for m in range(3) if m != k]
                    if all(abs(A[m][0] - B[m][0]) < 1e-6 and abs(A[m][1] - B[m][1]) < 1e-6 for m in others) and \
                            (abs(A[k][1] - B[k][0]) < 1e-6 or abs(B[k][1] - A[k][0]) < 1e-6):
                        A[k] = [min(A[k][0], B[k][0]), max(A[k][1], B[k][1])]
                        boxes.pop(j)
                        joined = True
                        break
                if joined:
                    break
            if joined:
                break
    return boxes


# ----- 6. Fillets -----------------------------------------------------------------------

EDGES = [(a, sa, b, sb) for a in range(3) for b in range(a + 1, 3) for sa in (-1, 1) for sb in (-1, 1)]


def edge_name(a, sa, b, sb):
    return ("+" if sa > 0 else "-") + "xyz"[a] + ("+" if sb > 0 else "-") + "xyz"[b]


def fillets(box, cloud, finder_inside):
    """Fillet radius (inches) for each of the box's 12 edges that is on the outside."""
    result = {}
    size = [box[k][1] - box[k][0] for k in range(3)]
    for a, sa, b, sb in EDGES:
        along = 3 - a - b
        ca = box[a][1] if sa > 0 else box[a][0]
        cb = box[b][1] if sb > 0 else box[b][0]
        mid = (box[along][0] + box[along][1]) / 2
        # Is the edge on the outside? Just past both faces, near the corner, must be empty.
        probe = np.zeros((1, 3))
        probe[0, a], probe[0, b], probe[0, along] = ca + sa * 0.03, cb + sb * 0.03, mid
        if finder_inside(probe)[0]:
            continue
        # Scan points near the corner line, in the middle 60% of the edge.
        u = (cloud[:, a] - ca) * sa          # 0 at the face, negative inside
        v = (cloud[:, b] - cb) * sb
        w = cloud[:, along]
        reach = 0.45 * min(size[a], size[b])
        near = ((w > box[along][0] + 0.2 * size[along]) & (w < box[along][1] - 0.2 * size[along]) &
                (u < 0.03) & (v < 0.03) & (u > -reach) & (v > -reach) & (np.abs(u - v) < 0.02))
        if np.count_nonzero(near) < 5:
            continue
        gap = float(np.median(-(u[near] + v[near]) / math.sqrt(2)))
        if gap > SHARP_GAP:
            radius = min(gap / (math.sqrt(2) - 1), reach)
            result[edge_name(a, sa, b, sb)] = round(radius, 3)
    return result


# ----- Writing the Blender script --------------------------------------------------------

def to_blender_mm(x, y, z, centre_x, centre_z, bottom):
    """Scan inches (y up) -> Blender millimetres (Z up), bottom on Z = 0, centred on X = Y = 0."""
    return (x - centre_x) * MM, -(z - centre_z) * MM, (y - bottom) * MM


def rod_line(c, cx, cz, bottom, through=0.0):
    """One CYLINDERS/HOLES line: diameter, from, to, axis, where (Blender millimetres).
    through = extra length at each end (inches), so a hole cuts cleanly through its wall."""
    axis = "XZY"[c["axis"]]                       # scan x, y, z -> Blender X, Z, Y
    ends = sorted([c["from"] - through, c["to"] + through])
    if c["axis"] == 0:
        start, end = (ends[0] - cx) * MM, (ends[1] - cx) * MM
        at = (-(c["centre"][1] - cz) * MM, (c["centre"][0] - bottom) * MM)      # (Y, Z)
    elif c["axis"] == 1:
        start, end = (ends[0] - bottom) * MM, (ends[1] - bottom) * MM
        at = ((c["centre"][0] - cx) * MM, -(c["centre"][1] - cz) * MM)          # (X, Y)
    else:
        start, end = -(ends[1] - cz) * MM, -(ends[0] - cz) * MM
        at = ((c["centre"][0] - cx) * MM, (c["centre"][1] - bottom) * MM)       # (X, Z)
    return f"    ({c['radius'] * 2 * MM:7.1f}, {start:7.1f}, {end:7.1f}, {axis.lower()!r}, ({at[0]:.1f}, {at[1]:.1f})),"


def write_script(path, name, boxes, cylinders, low, high, turn, holes=()):
    cx, cz, bottom = (low[0] + high[0]) / 2, (low[2] + high[2]) / 2, low[1]
    lines = []
    for i, b in enumerate(boxes):
        (x0, x1), (y0, y1), (z0, z1) = b["box"]
        X0, Y1, Z0 = to_blender_mm(x0, y0, z0, cx, cz, bottom)
        X1, Y0, Z1 = to_blender_mm(x1, y1, z1, cx, cz, bottom)
        # Edge names are in scan axes (x, y up, z); turn them into Blender's (X, Z up, -Y).
        rename = {"x": "X", "y": "Z", "z": "Y"}
        fil = {}
        for key, r in b["fillets"].items():
            parts = [key[:2], key[2:]]
            new = []
            for p in parts:
                s, ax = p[0], p[1]
                if ax == "z":
                    s = "-" if s == "+" else "+"
                new.append(s + rename[ax])
            fil["".join(sorted(new, key=lambda t: "XYZ".index(t[1])))] = round(r * MM, 1)
        lines.append(f"    ({X0:7.1f}, {X1:7.1f}, {Y0:7.1f}, {Y1:7.1f}, {Z0:7.1f}, {Z1:7.1f}, {fil!r}),")
    cyl_lines = [rod_line(c, cx, cz, bottom) for c in cylinders]
    hole_lines = [rod_line(h, cx, cz, bottom, through=0.1) for h in holes]
    size = (high - low) * MM
    text = f'''"""
make_{name}-primitives.py
-----------------------------------------------------------------------------
The scanned {name.replace("-", " ")}, rebuilt from simple shapes: flat-faced boxes with
rounded edges, and cylinders. MADE BY fit_primitives.py from the photo scan, then
meant to be improved by hand: merge boxes, fix sizes from the datasheet or
calipers, add holes and details.

Run it with Blender (no window needed):
  blender -b --python make_{name}-primitives.py
Makes {name}-primitives-mm.stl (millimetres) and {name}-primitives-views.png.
Uses blender_helpers.py (from the part-model-from-datasheet skill): keep a copy beside it.

Axes (millimetres): Z up, the bottom on Z = 0, centred on X = Y = 0.
The scan was turned {turn:.1f} degrees around the up axis to square it up.
Overall size from the scan: {size[0]:.1f} x {size[2]:.1f} x {size[1]:.1f} mm (X, Y, Z).

Where each number comes from (change the tag when you change a number):
  SCAN      measured on the photo scan (about +-1 mm; flat faces are better than that)
  DRAWING   written on the maker's drawing
  CALIPER   measured on the real object
  GUESS     not seen well by the scan (shiny, black or hidden): check it
-----------------------------------------------------------------------------
"""

import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from blender_helpers import *

# ----- Settings (millimetres) ---------------------------------------------------
# Boxes: X from, X to, Y from, Y to, Z from, Z to, fillets {{edge: radius}}.   All SCAN.
# An edge is named by its two faces, e.g. "+X+Z" = the top edge on the +X side.
BOXES = [
{chr(10).join(lines)}
]

# Cylinders: diameter, from, to (along the axis), axis, where (the other two axes).   All SCAN.
CYLINDERS = [
{chr(10).join(cyl_lines)}
]

# Round holes, cut out last: diameter, from, to, axis, where.   All SCAN (check each one).
HOLES = [
{chr(10).join(hole_lines)}
]

COLOUR = "grey plastic"


def fillet_box(ob, radii):
    """Round the named edges of a box. Bevel weights let each edge have its own radius."""
    if not radii:
        return ob
    biggest = max(radii.values())
    lo = [min(v.co[i] for v in ob.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in ob.data.vertices) for i in range(3)]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    weight = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        e[weight] = 0.0
        for key, r in radii.items():
            ok = True
            for face in (key[:2], key[2:]):
                axis, end = "XYZ".index(face[1]), (hi if face[0] == "+" else lo)
                ok &= all(abs(v.co[axis] - end[axis]) < 1e-4 for v in e.verts)
            if ok:
                e[weight] = r / biggest
    bm.to_mesh(ob.data)
    bm.free()
    m = ob.modifiers.new("fillets", "BEVEL")
    m.width, m.segments, m.limit_method = biggest, 4, "WEIGHT"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def union_all(pieces):
    """Join every piece in one go. Blender's MANIFOLD solver is made for this and stays clean
    with many touching boxes; joining them one at a time with EXACT broke after ~100 pieces."""
    model, rest = pieces[0], pieces[1:]
    if rest:
        group = bpy.data.collections.new("pieces")
        bpy.context.scene.collection.children.link(group)
        for p in rest:
            for c in p.users_collection:
                c.objects.unlink(p)
            group.objects.link(p)
        m = model.modifiers.new("union", "BOOLEAN")
        m.operation, m.operand_type, m.collection = "UNION", "COLLECTION", group
        try:
            m.solver = "MANIFOLD"        # Blender 4.5 and newer
        except TypeError:
            m.solver = "EXACT"
        bpy.context.view_layer.objects.active = model
        bpy.ops.object.modifier_apply(modifier=m.name)
        for p in rest:
            bpy.data.objects.remove(p)
        bpy.data.collections.remove(group)
    return model


def build():
    pieces = []
    for i, (x0, x1, y0, y1, z0, z1, radii) in enumerate(BOXES):
        pieces.append(fillet_box(box(f"box {{i + 1}}", x0, x1, y0, y1, z0, z1), radii))
    for i, (diameter, start, end, axis, at) in enumerate(CYLINDERS):
        # 0.05 mm longer at each end, so steps of a stepped cylinder overlap rather than just touch.
        pieces.append(rod(f"cylinder {{i + 1}}", diameter, start - 0.05, end + 0.05, axis=axis, at=at, vertices=64))
    model = union_all(pieces)
    for i, (diameter, start, end, axis, at) in enumerate(HOLES):
        join(model, rod(f"hole {{i + 1}}", diameter, start, end, axis=axis, at=at, vertices=32), "DIFFERENCE")
    paint(model, COLOUR)
    model.name = "{name} (from scan)"
    return model


VIEWS = {{   # name: (looking FROM this direction, which way is up on screen)
    "front": ((0, -1, 0), (0, 0, 1)),
    "side": ((1, 0, 0), (0, 0, 1)),
    "top": ((0, 0, 1), (0, 1, 0)),
    "angle": ((0.8, -1.0, 0.7), (0, 0, 1)),
}}


def main():
    start_empty_scene()
    ob = build()
    export_stl(ob, os.path.join(HERE, "{name}-primitives-mm.stl"))
    print_size("{name} from primitives.", ob)
    render_views(VIEWS, middle=(0, 0, {size[1] / 2:.1f}), ortho_scale={max(size) * 1.25:.0f}, distance={max(size) * 3:.0f},
                 out_path=os.path.join(HERE, "{name}-primitives-views.png"))


main()
'''
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ----- Main -------------------------------------------------------------------------------

def fit_primitives(mesh_path, name, output):
    xyz, _, tri = read_mesh(mesh_path)
    normals, areas, _ = triangle_normals(xyz, tri)
    turn = best_turn(normals, areas)
    xyz = turn_y(xyz, turn)
    normals, areas, middles = triangle_normals(xyz, tri)
    low, high = xyz.min(0), xyz.max(0)
    print(f"Squared up: turned {turn:.1f} degrees. Size {high - low} in.")

    planes = find_planes(normals, areas, middles)
    print(f"Flat faces: {len(planes)}")
    cylinders = find_cylinders(normals, areas, middles, np.random.default_rng(1))
    print(f"Cylinders: {len(cylinders)}")
    holes = [h for h in find_holes(normals, areas, middles, np.random.default_rng(2)) if real_hole(h, xyz, tri)]
    print(f"Holes: {len(holes)}")

    cylinders = reach_into_neighbours(cylinders, xyz, tri)
    planes = [p for p in planes if not tangent_to_cylinder(p, cylinders + holes)]
    lines = cut_lines(planes, cylinders, low, high)
    print(f"Cut lines: {[len(l) for l in lines]} -> {np.prod([len(l) - 1 for l in lines])} cells")
    filled = filled_cells(lines, xyz, tri, cylinders, holes)
    filled, lines = drop_needless_cuts(filled, lines)
    print(f"After dropping cuts that change nothing: {[len(l) for l in lines]}")
    raw = merge_into_boxes(filled, lines)
    boxes = join_touching_boxes([b for b in raw if min(b[k][1] - b[k][0] for k in range(3)) >= MIN_FEATURE])
    boxes = [b for b in boxes if np.prod([b[k][1] - b[k][0] for k in range(3)]) >= MIN_BOX_VOLUME]
    print(f"Boxes: {len(boxes)} (dropped {len(raw) - len(boxes)} crumbs thinner than {MIN_FEATURE} in "
          f"or smaller than {MIN_BOX_VOLUME} cubic in)")

    cloud, _ = sample_surface(xyz, tri, 0.01)

    def union_inside(points):
        hit = np.zeros(len(points), bool)
        for b in boxes:
            hit |= np.all([(points[:, k] > b[k][0]) & (points[:, k] < b[k][1]) for k in range(3)], 0)
        for c in cylinders:
            hit |= inside_cylinder(points, c)
        return hit
    results = [{"box": b, "fillets": fillets(b, cloud, union_inside)} for b in boxes]

    # The model's own outside (its flat faces), not the scan's noisy outermost points, sets
    # where Z = 0 and the middle are in the Blender script.
    ends = [np.array([[b[k][0] for k in range(3)], [b[k][1] for k in range(3)]]) for b in boxes]
    for c in cylinders:
        a, b_ = [k for k in range(3) if k != c["axis"]]
        lo_c, hi_c = np.zeros(3), np.zeros(3)
        lo_c[c["axis"]], hi_c[c["axis"]] = c["from"], c["to"]
        lo_c[a], hi_c[a] = c["centre"][0] - c["radius"], c["centre"][0] + c["radius"]
        lo_c[b_], hi_c[b_] = c["centre"][1] - c["radius"], c["centre"][1] + c["radius"]
        ends.append(np.array([lo_c, hi_c]))
    if ends:
        low, high = np.min([e[0] for e in ends], 0), np.max([e[1] for e in ends], 0)

    data = {"source": os.path.basename(mesh_path), "units": "inches, scan axes after turning",
            "turn_degrees": round(float(turn), 2), "low": low.round(4).tolist(), "high": high.round(4).tolist(),
            "planes": planes, "cylinders": cylinders, "holes": holes, "boxes": results,
            # How the Blender script's millimetres relate to the scan: turn the scan by turn_degrees
            # around y (turn_y), then X = (x - centre_x) * 25.4, Y = -(z - centre_z) * 25.4,
            # Z = (y - bottom) * 25.4. compare_to_scan.py uses this.
            "to_blender": {"turn_degrees": round(float(turn), 4), "centre_x": float((low[0] + high[0]) / 2),
                           "centre_z": float((low[2] + high[2]) / 2), "bottom": float(low[1])}}
    base = os.path.join(output, name + "-primitives")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    script = os.path.join(output, f"make_{name}-primitives.py")
    write_script(script, name, results, cylinders, low, high, turn, holes)
    with open(base + "-report.txt", "w", encoding="utf-8") as f:
        f.write(f"Primitive model of {os.path.basename(mesh_path)}\n\n")
        f.write(f"Turned {turn:.1f} degrees to square it up. Size {', '.join(f'{v:.2f}' for v in high - low)} in.\n\n")
        f.write(f"{len(planes)} flat faces (axis, facing, position in, area sq in):\n")
        for p in sorted(planes, key=lambda p: -p["area"]):
            f.write(f"  {'+' if p['sign'] > 0 else '-'}{'xyz'[p['axis']]}  at {p['at']:.3f}  area {p['area']:.2f}\n")
        f.write(f"\n{len(cylinders)} cylinders:\n")
        for c in cylinders:
            f.write(f"  along {'xyz'[c['axis']]}: diameter {2 * c['radius']:.3f} in ({2 * c['radius'] * MM:.1f} mm), "
                    f"{c['from']:.2f} to {c['to']:.2f}, {c['arc']} degrees seen\n")
        f.write(f"\n{len(holes)} round holes:\n")
        for h in holes:
            f.write(f"  along {'xyz'[h['axis']]}: diameter {2 * h['radius']:.3f} in ({2 * h['radius'] * MM:.1f} mm) "
                    f"at {h['centre'][0]:.2f}, {h['centre'][1]:.2f}, {h['arc']} degrees seen\n")
        f.write(f"\n{len(results)} boxes; {sum(len(r['fillets']) for r in results)} rounded edges.\n")
    print(f"Saved {script}\n      {base}.json and -report.txt")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild a scanned object from boxes and cylinders.")
    parser.add_argument("mesh", help="the low-poly scan (.ply, inches) from make_low_poly.py")
    parser.add_argument("--name", help="name for the files (default: the mesh's file name)")
    parser.add_argument("--output", help="folder for the files (default: the mesh's folder)")
    args = parser.parse_args()
    mesh = os.path.abspath(args.mesh)
    name = args.name or os.path.splitext(os.path.basename(mesh))[0]
    fit_primitives(mesh, name, os.path.abspath(args.output or os.path.dirname(mesh)))
