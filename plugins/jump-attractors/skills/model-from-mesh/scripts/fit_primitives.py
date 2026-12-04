"""
fit_primitives.py
-----------------------------------------------------------------------------
Rebuilds a scanned object (or any 3D mesh) out of simple shapes, the way a
person would model it in CAD: boxes with truly flat faces and rounded edges
(fillets), cylinders, and round holes. The scan is lumpy; this model is clean,
and every size in it is a number you can read and change.

How it works, in plain words:
  1. Squares it up: turns the scan so its main walls face along x and z.
  2. Finds flat faces: groups of triangles that face the same way at the same
     height. Each becomes an exactly flat wall at the measured position.
  3. Finds cylinders (curved areas whose facing directions all point away from
     one line: a lens, a knob, a post), measured slice by slice so a stepped
     one (a lens's rings) becomes steps; and round holes (facing IN to a line).
  4. Fills the shape with boxes: it cuts space ONLY along the flat faces it
     found, keeps the pieces that are inside the scan, and merges them into as
     few boxes as it can. So every box face lies on a measured wall.
  5. Guesses fillets: on each outside edge it measures how far the scan's
     surface sits back from the sharp corner. A rounded edge of radius r sits
     back 0.414 r, so r = 2.414 x that gap.
  6. Writes the PART FILE, <name>-primitives.json: every shape with a name and its
     sizes in millimetres, each tagged SCAN. That file is what people edit, by hand
     or in the Part Explorer page, and what build_part.py builds.

Run it with:
    python fit_primitives.py scan/model/my-object.ply --name my-object
Makes, in the same folder (or --output):
    my-object-primitives.json        the part file (the shapes, to edit)
    my-object-primitives-report.txt  what it found, in plain words
Then:
    blender -b --python build_part.py -- my-object-primitives.json  -> my-object-primitives-mm.stl + views
    python compare_to_scan.py my-object.ply my-object-primitives-mm.stl   -> how close it is

Units: the mesh is in inches with y up (the photo scan's axes); the part file and STL
are in millimetres, Z up, the bottom on Z = 0 and centred on X = Y = 0 (like the part models).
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
PROTRUSION_GAP = 0.04      # scan surface closer than this to a shape already found counts as covered
ROUNDNESS = 0.22           # a lump is a cylinder if its sides' distance from the middle varies less than this x radius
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
                c["attached"] = end           # the part file keeps this end fixed when the length changes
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


# ----- 5b. Things sticking out (knobs, pins, levers) ----------------------------------------

def protrusions(xyz, tri, boxes, cylinders):
    """Second look, at whatever sticks out past the boxes and cylinders found so far: a knob, a pin,
    a lever. On a lumpy scan (black or small parts) the first cylinder search can miss these,
    because the whole surface looks a bit curved. Each lump is measured on its own: which face it
    grows out of, how far, and whether its cross-section is round (a cylinder) or not (a box)."""
    cloud, _ = sample_surface(xyz, tri, 0.01)

    def covered(points, grow):
        hit = np.zeros(len(points), bool)
        for b in boxes:
            hit |= np.all([(points[:, k] > b[k][0] - grow) & (points[:, k] < b[k][1] + grow) for k in range(3)], 0)
        for c in cylinders:
            hit |= inside_cylinder(points, c, grow)
        return hit

    if not boxes:
        return [], []
    loose = cloud[~covered(cloud, PROTRUSION_GAP)]
    # Group the loose points into lumps (touching 0.06 in cells).
    cell = 0.06
    keys = [tuple(k) for k in np.floor(loose / cell).astype(int)]
    where = {}
    for i, k in enumerate(keys):
        where.setdefault(k, []).append(i)
    lumps, seen = [], set()
    for start in where:
        if start in seen:
            continue
        stack, members = [start], []
        seen.add(start)
        while stack:
            k = stack.pop()
            members += where[k]
            for d in np.ndindex(3, 3, 3):
                nb = (k[0] + d[0] - 1, k[1] + d[1] - 1, k[2] + d[2] - 1)
                if nb in where and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        lumps.append(loose[members])

    body_lo = np.min([[b[k][0] for k in range(3)] for b in boxes], 0)
    body_hi = np.max([[b[k][1] for k in range(3)] for b in boxes], 0)
    new_cylinders, new_boxes = [], []
    for pts in lumps:
        lo, hi = np.percentile(pts, 2, 0), np.percentile(pts, 98, 0)
        if len(pts) < 150 or (hi - lo).max() < 2 * MIN_FEATURE:
            continue                                      # a crumb
        # The face it grows out of: the side where it reaches furthest past the body.
        reach = np.concatenate([body_lo - lo, hi - body_hi])
        side = int(np.argmax(reach))
        axis, direction = side % 3, (-1 if side < 3 else 1)
        if reach[side] < MIN_FEATURE:
            continue                                      # not sticking out: a bump on a face
        base = body_lo[axis] if direction < 0 else body_hi[axis]
        tip = lo[axis] if direction < 0 else hi[axis]
        a, b = [k for k in range(3) if k != axis]
        # Its sides (not the end cap): the middle 70% of its length.
        along = (pts[:, axis] - base) * direction
        length = (tip - base) * direction
        side_pts = pts[(along > 0.15 * length) & (along < 0.85 * length)]
        if len(side_pts) < 30:
            side_pts = pts
        centre = np.median(side_pts[:, [a, b]], 0)
        dist = np.linalg.norm(side_pts[:, [a, b]] - centre, axis=1)
        radius = float(np.median(dist))
        round_enough = np.std(dist) < ROUNDNESS * radius
        if round_enough:
            c = {"axis": axis, "centre": [round(float(v), 4) for v in centre], "radius": round(radius, 4),
                 "from": round(float(min(base, tip)), 4), "to": round(float(max(base, tip)), 4),
                 "arc": 360, "area": 0.0, "attached": "from" if direction > 0 else "to", "found": "sticking out"}
            # Reach 1 mm into the body, like the other attached cylinders.
            c["from" if direction > 0 else "to"] = round(base - direction * 0.04, 4)
            new_cylinders.append(c)
        else:
            box = [[float(lo[k]), float(hi[k])] for k in range(3)]
            box[axis] = sorted([base - direction * 0.04, tip])
            new_boxes.append({"box": box, "grows": (axis, direction)})
    return new_cylinders, new_boxes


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


# ----- Writing the part file -------------------------------------------------------------

AXIS_TO_BLENDER = {0: ("x", 1), 1: ("z", 1), 2: ("y", -1)}   # scan x, y (up), z -> Blender X, Z (up), -Y


def part_file(name, mesh_path, boxes, cylinders, holes, low, high, turn, output="."):
    """The part as simple shapes, in Blender millimetres (Z up, bottom on Z = 0, centred on X = Y = 0).
    This is the file people edit (by hand, or in the Part Explorer) and build_part.py builds."""
    cx, cz, bottom = (low[0] + high[0]) / 2, (low[2] + high[2]) / 2, low[1]

    def point(x, y, z):
        return [round((x - cx) * MM, 2), round(-(z - cz) * MM, 2), round((y - bottom) * MM, 2)]

    def edge(key):
        """A fillet edge name in scan axes ("+x+y") -> Blender's ("+X+Z")."""
        out = []
        for face in (key[:2], key[2:]):
            axis, sign = AXIS_TO_BLENDER["xyz".index(face[1])]
            s = face[0] if sign > 0 else ("-" if face[0] == "+" else "+")
            out.append(s + axis.upper())
        return "".join(sorted(out, key=lambda f: "XYZ".index(f[1])))

    shapes = []
    for i, b in enumerate(boxes):
        (x0, x1), (y0, y1), (z0, z1) = b["box"]
        lo, hi = point(x0, y0, z1), point(x1, y1, z0)
        shape = {"id": f"box {i + 1}", "type": "box", "name": f"box {i + 1}",
                 "centre": [round((a + c) / 2, 2) for a, c in zip(lo, hi)],
                 "size": [round(c - a, 2) for a, c in zip(lo, hi)],
                 "fillets": {edge(k): round(r * MM, 2) for k, r in sorted(b["fillets"].items())},
                 "tags": {"size": ["SCAN"] * 3, "centre": "SCAN", "fillets": "SCAN"}}
        if "grows" in b:          # it sticks out of the part: which way (turning it into a pin uses this)
            axis, sign = AXIS_TO_BLENDER[b["grows"][0]]
            shape["sticks_out"] = ("+" if sign * b["grows"][1] > 0 else "-") + axis
            shape["name"] = f"sticking out {i + 1}"
        shapes.append(shape)
    for kind, items in (("cylinder", cylinders), ("hole", holes)):
        for i, c in enumerate(items):
            a, b_ = [k for k in range(3) if k != c["axis"]]
            # The base is the end that touches the part (a knob's root); it stays put when the length changes.
            from_end = c.get("attached") != "to"
            along = c["from"] if from_end else c["to"]
            if c.get("attached"):
                along += 0.04 if from_end else -0.04     # undo the 1 mm push (build_part.py sinks the base itself)
            spot = [0.0, 0.0, 0.0]
            spot[c["axis"]], spot[a], spot[b_] = along, c["centre"][0], c["centre"][1]
            axis, sign = AXIS_TO_BLENDER[c["axis"]]
            length = abs(c["to"] - c["from"]) - (0.04 if c.get("attached") else 0)
            shapes.append({"id": f"{kind} {i + 1}", "type": kind, "name": f"{kind} {i + 1}",
                           "axis": axis, "direction": sign * (1 if from_end else -1),
                           "base": point(*spot), "diameter": round(2 * c["radius"] * MM, 2),
                           "length": round(length * MM, 2), "attached": bool(c.get("attached")) or kind == "hole",
                           "tags": {"diameter": "SCAN", "length": "SCAN", "base": "SCAN"}})
    return {
        "part": name,
        "units": "mm",
        "axes": "Z up, the bottom on Z = 0, centred on X = Y = 0 (like the part models)",
        "made_by": "fit_primitives.py from " + os.path.basename(mesh_path),
        "scan": os.path.relpath(mesh_path, output).replace(os.sep, "/"),   # the scan, from this file's folder
        "tags": "SCAN = measured on the scan (about 1 mm); CALIPER = measured on the real thing; "
                "DRAWING = from the maker's drawing; GUESS = not seen well, check it",
        # How these millimetres relate to the scan (compare_to_scan.py and the Part Explorer use this):
        # turn the scan by turn_degrees around its up axis, then X = (x - centre_x) * 25.4,
        # Y = -(z - centre_z) * 25.4, Z = (y - bottom) * 25.4.
        "to_blender": {"turn_degrees": round(float(turn), 4), "centre_x": float(cx), "centre_z": float(cz),
                       "bottom": float(bottom)},
        "shapes": shapes,
    }


def write_part_file(path, data):
    """JSON with one shape per line, so the file reads like a parts list."""
    head = {k: v for k, v in data.items() if k != "shapes"}
    text = json.dumps(head, indent=2)[:-2] + ',\n  "shapes": [\n'
    text += ",\n".join("    " + json.dumps(s) for s in data["shapes"]) + "\n  ]\n}\n"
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

    extra_cylinders, extra_boxes = protrusions(xyz, tri, boxes, cylinders)
    cylinders += extra_cylinders
    grows = {}                                    # box number -> which way it sticks out (for the Part Explorer)
    for extra in extra_boxes:
        grows[len(boxes)] = extra["grows"]
        boxes.append(extra["box"])
    print(f"Sticking out: {len(extra_cylinders)} cylinder(s), {len(extra_boxes)} box(es)")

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
    # where Z = 0 and the middle are in the part file.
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

    for i, g in grows.items():
        results[i]["grows"] = g
    data = part_file(name, mesh_path, results, cylinders, holes, low, high, turn, output)
    base = os.path.join(output, name + "-primitives")
    write_part_file(base + ".json", data)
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
    print(f"Saved {base}.json (the part, to edit) and -report.txt")
    print(f"Next: blender -b --python build_part.py -- \"{base}.json\"")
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
