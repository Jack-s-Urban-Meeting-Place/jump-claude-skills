"""
set_real_size.py
-----------------------------------------------------------------------------
Second step of the scan. COLMAP (scan_photos.py) gets the SHAPE right,
but its model has no real size and lies at a random angle. This script uses the
photo mat's numbered bullseye targets, whose exact spots are in the targets*.json files,
to turn the model into real inches, standing upright on the mat.

How it works, in plain words:
  1. Finds every bullseye in every photo (a black disc, a white ring, a black dot).
  2. Finds the mat in the 3D model: the biggest flat surface.
  3. For each bullseye seen in a photo, follows the line from the phone through
     that bullseye until it hits the mat. Sightings of the same target from
     different photos land in the same spot, so they bunch together.
  4. Works out which bunch is which target from the pattern they make
     (targets 7 and 8 are placed off-centre so the pattern can't be read backwards).
  5. Scales, turns and moves the whole model so the targets sit exactly where
     they are on the printed mat, then saves the model in inches.

Afterwards, in the saved model:
  x = inches to the right from the grid's top-left corner (square A1)
  y = inches up from the mat
  z = inches down the page (toward the ruler strip)
The same directions as the 3D viewer: y up, z toward you.

Run it with:   python set_real_size.py scan/photos-scan   (scan_photos.py runs it for you)
(scan_photos.py runs it for you at the end.)
Writes into the scan folder:
  real-size\\points-inches.ply    the dense point cloud, in inches
  real-size\\surface-inches.ply   the surface, in inches
  real-size\\transform.json       the scale and turn used, and how well the targets fit
Needs: numpy and opencv-python (pip install numpy opencv-python).
-----------------------------------------------------------------------------
"""

import itertools
import json
import os
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# bin\colmap.exe, not COLMAP.bat (the .bat breaks on paths with " - " in them). Same as scan_photos.py.
sys.path.insert(0, HERE)
from find_programs import find_colmap
COLMAP_PATH = find_colmap()
# Where the mats' target lists (targets.json, targets-big.json) are: next to this script,
# or in the skill's assets/mats folder.
MAT_FOLDERS = [HERE, os.path.join(HERE, "..", "assets", "mats")]

# ----- Settings ----------------------------------------------------------------
MIN_TARGET_PIXELS = 40         # ignore bullseyes smaller than this (area in pixels): too far away to be accurate
MIN_SIGHTINGS = 3              # a target must be seen in at least this many photos to count
MATCH_TOLERANCE_IN = 0.3       # a bunch counts as a target if it's within this many inches of it


# ----- Reading COLMAP's model ---------------------------------------------------

def read_colmap_model(scan_folder):
    """Exports COLMAP's model as text and reads cameras, photo positions and 3D points."""
    sparse = os.path.join(scan_folder, "sparse", "0")
    text = os.path.join(scan_folder, "sparse-text")
    os.makedirs(text, exist_ok=True)
    subprocess.run([COLMAP_PATH, "model_converter", "--input_path", sparse, "--output_path", text,
                    "--output_type", "TXT"], check=True, capture_output=True)

    cameras = {}
    for line in open(os.path.join(text, "cameras.txt")):
        if line.startswith("#") or not line.strip():
            continue
        p = line.split()
        model, params = p[1], [float(v) for v in p[4:]]
        if model == "SIMPLE_RADIAL":
            f, cx, cy, k = params
            K, dist = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]), np.array([k, 0, 0, 0])
        elif model == "SIMPLE_PINHOLE":
            f, cx, cy = params
            K, dist = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]), np.zeros(4)
        elif model in ("PINHOLE", "RADIAL", "OPENCV"):
            fx, fy, cx, cy = params[:4]
            K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
            dist = np.array((params[4:] + [0, 0, 0, 0])[:4]) if model == "OPENCV" else \
                np.array(([params[4], params[5]] if model == "RADIAL" else []) + [0, 0, 0, 0])[:4]
        else:
            sys.exit(f"Camera model {model} isn't handled yet.")
        cameras[p[0]] = (K, dist)

    photos = []
    for line in open(os.path.join(text, "images.txt")):
        p = line.split()
        if len(p) != 10 or line.startswith("#"):
            continue
        qw, qx, qy, qz, tx, ty, tz = map(float, p[1:8])
        R = np.array([
            [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
            [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
            [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
        t = np.array([tx, ty, tz])
        photos.append({"name": p[9], "R": R, "t": t, "centre": -R.T @ t, "camera": cameras[p[8]]})

    points = np.array([[float(v) for v in line.split()[1:4]]
                       for line in open(os.path.join(text, "points3D.txt"))
                       if not line.startswith("#") and line.strip()])
    return photos, points


# ----- Finding bullseyes in a photo ----------------------------------------------

def find_bullseyes(image_path):
    """Returns the pixel centres of every bullseye in one photo.
    A bullseye is a dark shape, with a light hole in it, with a dark dot in the hole,
    all three sharing a centre, in the right size ratios."""
    gray = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if gray is None:
        return []
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _, dark = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    contours, hierarchy = cv2.findContours(dark, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    if hierarchy is None:
        return []
    hierarchy = hierarchy[0]
    found = []
    for outer, (_, _, hole, parent) in enumerate(hierarchy):
        if hole < 0 or len(contours[outer]) < 5:
            continue
        outer_area = cv2.contourArea(contours[outer])
        if outer_area < MIN_TARGET_PIXELS:
            continue
        dot = hierarchy[hole][2]
        if dot < 0 or hierarchy[dot][0] >= 0 or len(contours[dot]) < 5 or len(contours[hole]) < 5:
            continue      # needs exactly one dot in the hole
        hole_ratio = cv2.contourArea(contours[hole]) / outer_area
        dot_ratio = cv2.contourArea(contours[dot]) / outer_area
        if not (0.2 < hole_ratio < 0.6 and 0.02 < dot_ratio < 0.18):
            continue
        (ox, oy), (ow, oh), _ = cv2.fitEllipse(contours[outer])
        (dx, dy), _, _ = cv2.fitEllipse(contours[dot])
        if np.hypot(ox - dx, oy - dy) > 0.15 * max(ow, oh):
            continue
        found.append((dx, dy))
    return found


# ----- Geometry helpers -----------------------------------------------------------

def fit_mat_plane(points):
    """Finds the biggest flat surface among COLMAP's points (the mat). Returns (point on it, unit normal)."""
    rng = np.random.default_rng(0)
    size = np.linalg.norm(points.max(0) - points.min(0))
    best = (0, None)
    for _ in range(2000):
        a, b, c = points[rng.choice(len(points), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-12:
            continue
        n /= np.linalg.norm(n)
        inliers = np.abs((points - a) @ n) < 0.004 * size
        if inliers.sum() > best[0]:
            best = (inliers.sum(), inliers)
    on_mat = points[best[1]]
    middle = on_mat.mean(0)
    normal = np.linalg.svd(on_mat - middle)[2][2]   # smallest spread direction = the mat's normal
    return middle, normal, on_mat


def ray_hits_mat(photo, pixel, middle, normal):
    """Where the line from the phone through one pixel meets the mat."""
    K, dist = photo["camera"]
    xn, yn = cv2.undistortPoints(np.array([[pixel]], dtype=np.float64), K, dist)[0, 0]
    direction = photo["R"].T @ np.array([xn, yn, 1.0])
    along = ((middle - photo["centre"]) @ normal) / (direction @ normal)
    return photo["centre"] + along * direction if along > 0 else None


def similarity_3d(source, target):
    """Best scale, turn and shift taking source points onto target points (Umeyama's method)."""
    ms, mt = source.mean(0), target.mean(0)
    s0, t0 = source - ms, target - mt
    U, S, Vt = np.linalg.svd(t0.T @ s0 / len(source))
    fix = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ fix @ Vt
    scale = np.trace(np.diag(S) @ fix) / (s0 ** 2).sum(1).mean()
    return scale, R, mt - scale * R @ ms


def match_targets(bunches, known):
    """Works out which bunch is which target. Tries every way of pairing two bunches with two
    known targets, keeps the pairing that puts the most other bunches on targets.
    Returns (pairs {bunch: target}, tied). tied = another reading fits just as well."""
    best, tied = (0, None, None), False
    for i, j in itertools.permutations(range(len(bunches)), 2):
        for a, b in itertools.permutations(range(len(known)), 2):
            for mirror in (False, True):
                p, q = bunches[i].copy(), bunches[j].copy()
                pts = bunches.copy()
                if mirror:
                    p[1], q[1] = -p[1], -q[1]
                    pts = pts * [1, -1]
                # 2D similarity from (p, q) to (known a, known b), using complex numbers.
                zp, zq = complex(*p), complex(*q)
                ka, kb = complex(*known[a]), complex(*known[b])
                if abs(zq - zp) < 1e-9:
                    continue
                m = (kb - ka) / (zq - zp)
                moved = [m * (complex(*pt) - zp) + ka for pt in pts]
                pairs = {}
                for n, z in enumerate(moved):
                    distances = [abs(z - complex(*k)) for k in known]
                    k = int(np.argmin(distances))
                    if distances[k] < MATCH_TOLERANCE_IN and k not in pairs.values():
                        pairs[n] = k
                if len(pairs) > best[0]:
                    best = (len(pairs), pairs, mirror)
                    tied = False
                elif len(pairs) == best[0] and pairs != best[1]:
                    tied = True       # a different reading of the targets fits just as well
    return best[1], tied


def find_which_mat(flat):
    """Tries every mat's targets file (targets*.json next to this script) and returns the
    one whose layout fits the bunches best: (targets, known 2D spots, pairs, file name)."""
    best = None
    files = sorted({os.path.join(folder, n): n for folder in MAT_FOLDERS if os.path.isdir(folder)
                    for n in os.listdir(folder) if n.startswith("targets") and n.endswith(".json")})
    for path in files:
        name = os.path.basename(path)
        targets = json.load(open(path))["targets"]
        known = np.array([[t["x_in"], t["y_in"]] for t in targets], dtype=float)
        pairs, tied = match_targets(flat, known)
        if pairs and (best is None or len(pairs) > len(best[2])):
            best = (targets, known, pairs, name, tied)
    if best and best[4]:
        print("  Warning: two different readings of the targets fit equally well, so the model may be "
              "turned or flipped. Take more photos where the middle targets show.")
    return best


# ----- Reading and writing PLY files -----------------------------------------------

PLY_TYPES = {"float": "f4", "float32": "f4", "double": "f8", "uchar": "u1", "uint8": "u1",
             "int": "i4", "int32": "i4", "uint": "u4", "short": "i2", "ushort": "u2", "char": "i1"}


def transform_ply(source, destination, scale, R, shift):
    """Copies a binary PLY file (as COLMAP writes them), moving every point into inches."""
    with open(source, "rb") as f:
        header = b""
        while True:
            line = f.readline()
            if not line:
                sys.exit(f"{source} has no end to its header.")
            header += line
            if line.strip() == b"end_header":     # works with Windows (\r\n) or Unix (\n) line ends
                break
        body = f.read()
    lines = header.decode("ascii").splitlines()
    if "format binary_little_endian 1.0" not in lines:
        sys.exit(f"{source} isn't a binary PLY file.")
    vertex_count, fields, in_vertex = 0, [], False
    for line in lines:
        p = line.split()
        if p[:2] == ["element", "vertex"]:
            vertex_count, in_vertex = int(p[2]), True
        elif p[:1] == ["element"]:
            in_vertex = False
        elif p[:1] == ["property"] and in_vertex:
            fields.append((p[2], "<" + PLY_TYPES[p[1]]))
    vertices = np.frombuffer(body, dtype=np.dtype(fields), count=vertex_count).copy()
    xyz = np.stack([vertices["x"], vertices["y"], vertices["z"]], 1).astype(np.float64)
    xyz = scale * xyz @ R.T + shift
    vertices["x"], vertices["y"], vertices["z"] = xyz.T
    if "nx" in vertices.dtype.names:
        normals = np.stack([vertices["nx"], vertices["ny"], vertices["nz"]], 1) @ R.T
        vertices["nx"], vertices["ny"], vertices["nz"] = normals.T
    with open(destination, "wb") as f:
        f.write(header)
        f.write(vertices.tobytes())
        f.write(body[vertices.nbytes:])        # the faces don't change


# ----- The whole step ----------------------------------------------------------------

def set_real_size(scan_folder, photos_folder=None):
    scan_folder = os.path.abspath(scan_folder)
    photos, points = read_colmap_model(scan_folder)
    photos_folder = photos_folder or os.path.join(scan_folder, "images")
    if not os.path.isdir(photos_folder):
        photos_folder = os.path.join(scan_folder, "dense", "0", "images")
    print(f"Finding the mat and the targets in {len(photos)} photos ...")

    middle, normal, on_mat = fit_mat_plane(points)
    centres = np.array([p["centre"] for p in photos])
    if ((centres - middle) @ normal).mean() < 0:
        normal = -normal                          # point the mat's normal toward the phone (up)
    # Two directions lying flat in the mat, for 2D positions on it.
    across = np.linalg.svd(on_mat - middle)[2][0]
    down = np.cross(normal, across)

    hits = []
    for photo in photos:
        image = os.path.join(photos_folder, photo["name"])
        for pixel in find_bullseyes(image):
            hit = ray_hits_mat(photo, pixel, middle, normal)
            if hit is not None:
                hits.append(hit)
    if not hits:
        sys.exit("No targets found in any photo. Are the bullseyes visible and sharp?")
    hits = np.array(hits)

    # Bunch sightings that land close together on the mat.
    mat_size = np.linalg.norm(on_mat.max(0) - on_mat.min(0))
    radius = 0.012 * mat_size
    bunches, unused = [], np.ones(len(hits), bool)
    while unused.any():
        seed = hits[unused][0]
        near = unused & (np.linalg.norm(hits - seed, axis=1) < radius)
        near = unused & (np.linalg.norm(hits - hits[near].mean(0), axis=1) < radius)
        if near.sum() >= MIN_SIGHTINGS:
            bunches.append((hits[near].mean(0), int(near.sum())))
        unused &= ~near
        if not near.any():
            unused[np.argmax(unused)] = False
    print(f"  {len(hits)} sightings of bullseyes, in {len(bunches)} bunches")
    if len(bunches) < 3:
        sys.exit("Fewer than 3 targets found. Take more photos where the bullseyes show.")

    # 2D positions of the bunches on the mat. (Any units: matching two bunches to two
    # targets fixes the size, so every other bunch can be checked in inches.)
    flat = np.array([[(b - middle) @ across, (b - middle) @ down] for b, _ in bunches])
    found = find_which_mat(flat)
    if not found or len(found[2]) < 3:
        sys.exit("Couldn't tell which target is which. Make sure at least 3 targets show in many photos.")
    targets, known, pairs, targets_file, _ = found
    print(f"  This is the mat in {targets_file}")

    model_points = np.array([bunches[n][0] for n in pairs])
    mat_points = np.array([[known[k][0], 0.0, known[k][1]] for k in pairs.values()])
    scale, R, shift = similarity_3d(model_points, mat_points)
    fitted = scale * model_points @ R.T + shift
    errors = np.linalg.norm(fitted - mat_points, axis=1)
    if (scale * (R @ normal))[1] < 0:
        print("  Warning: the model came out upside down; check the targets.")

    out = os.path.join(scan_folder, "real-size")
    os.makedirs(out, exist_ok=True)
    report = {
        "about": "COLMAP model -> inches on the photo mat: new = scale * R * old + shift. "
                 "x right from square A1's top-left corner, y up from the mat, z down the page.",
        "mat_targets_file": targets_file,
        "scale_inches_per_colmap_unit": float(scale),
        "R": R.tolist(), "shift": shift.tolist(),
        "targets_used": [{"number": targets[k]["number"], "seen_in_photos": bunches[n][1],
                          "off_by_inches": round(float(e), 4)}
                         for (n, k), e in zip(pairs.items(), errors)],
        "average_target_error_inches": round(float(errors.mean()), 4),
    }
    json.dump(report, open(os.path.join(out, "transform.json"), "w"), indent=2)

    dense = os.path.join(scan_folder, "dense", "0")
    for source, name in (("fused.ply", "points-inches.ply"), ("meshed-poisson.ply", "surface-inches.ply")):
        if os.path.exists(os.path.join(dense, source)):
            transform_ply(os.path.join(dense, source), os.path.join(out, name), scale, R, shift)

    print(f"  Matched {len(pairs)} targets: "
          + ", ".join(f"#{targets[k]['number']} ({bunches[n][1]} photos)" for n, k in pairs.items()))
    print(f"  Average target error: {errors.mean():.3f} in (worst {errors.max():.3f} in)")
    print(f"  Saved the model in inches to {out}")
    return report


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python set_real_size.py <scan folder> [photos folder]")
    set_real_size(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
