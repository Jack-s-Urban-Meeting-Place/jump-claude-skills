"""
merge_scans.py
-----------------------------------------------------------------------------
Third (optional) step of the scan. Joins two scans of the same object
into one: for example one with the camera upright and one with it upside down,
so the model has a top AND a bottom.

Each scan is already in real inches (set_real_size.py), but the camera sat
differently on the mat each time. This script finds the turn and shift that
lays the second scan on top of the first, using the parts both scans can see
(the handle, the lens, the cage sides), then saves the two together.

How it works, in plain words:
  1. Cuts each scan down to just the object: drops the mat (everything less than
     a few hundredths of an inch above it) and anything far from the middle.
  2. Makes a first guess of the turn by lining up each scan's longest, middle and
     shortest directions. That leaves 24 possible ways round, so it tries them all.
  3. For each guess, nudges the second scan again and again until each of its
     points sits as close as possible to a point of the first ("ICP"). Points
     with no partner nearby (props, or sides only one scan saw) are ignored.
  4. Keeps the guess where the most points ended up touching, and saves.

Run it with:
  python merge_scans.py <first scan folder> <second scan folder> [--output folder]
  e.g. python merge_scans.py scan/photos-scan scan/photos-upside-down-scan
The first scan stays where it is; the second one is moved onto it.

Writes (default: <first scan folder>\\merged):
  points-merged.ply    both point clouds together, in the first scan's inches
  surface-merged.ply   a surface made from those points (COLMAP's Poisson mesher)
  merge.json           the turn and shift used, and how well the scans fit
Needs: numpy and opencv-python (pip install numpy opencv-python), and COLMAP.
-----------------------------------------------------------------------------
"""

import argparse
import itertools
import json
import os
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from set_real_size import COLMAP_PATH, PLY_TYPES   # same COLMAP and PLY settings

# ----- Settings ----------------------------------------------------------------
ABOVE_MAT_IN = 0.06        # points lower than this (inches) are the mat, not the object
OBJECT_RADIUS_IN = 7.0     # keep points within this distance (inches, across the mat) of the object's middle
SAMPLE_SPACING_IN = 0.06   # thin the clouds to about one point per this many inches while fitting
TOUCHING_IN = 0.05         # two points closer than this count as the same spot
SURFACE_TRIM = 5           # COLMAP's Poisson trim: higher cuts away more thin areas. Its default (10)
                           # cut away almost the whole camera once the mat was removed; 5 keeps it.


# ----- Reading and writing point clouds -----------------------------------------------

def read_points(path):
    """Reads a binary PLY point cloud (as COLMAP writes them) into a numpy table."""
    with open(path, "rb") as f:
        fields, count = [], 0
        while True:
            line = f.readline()
            if not line:
                sys.exit(f"{path} has no end to its header.")
            p = line.strip().decode("ascii").split()
            if p[:2] == ["element", "vertex"]:
                count = int(p[2])
            elif p[:1] == ["property"]:
                fields.append((p[2], "<" + PLY_TYPES[p[1]]))
            elif p == ["end_header"]:
                break
        return np.frombuffer(f.read(), dtype=np.dtype(fields), count=count).copy()


def write_points(path, table):
    names = {v: k for k, v in PLY_TYPES.items() if not k[-1].isdigit()}
    header = f"ply\nformat binary_little_endian 1.0\nelement vertex {len(table)}\n"
    for name in table.dtype.names:
        header += f"property {names[table.dtype[name].str[1:]]} {name}\n"
    with open(path, "wb") as f:
        f.write((header + "end_header\n").encode("ascii"))
        f.write(table.tobytes())


def xyz_of(table):
    return np.stack([table["x"], table["y"], table["z"]], 1).astype(np.float64)


def move(table, R, shift):
    """Returns a copy of the cloud turned by R and moved by shift (normals turn too)."""
    out = table.copy()
    xyz = xyz_of(table) @ R.T + shift
    out["x"], out["y"], out["z"] = xyz.T
    if "nx" in out.dtype.names:
        n = np.stack([out["nx"], out["ny"], out["nz"]], 1) @ R.T
        out["nx"], out["ny"], out["nz"] = n.T
    return out


# ----- Finding the object and fitting ---------------------------------------------------

def just_the_object(table):
    """Drops the mat and stray points far from the object."""
    xyz = xyz_of(table)
    high = xyz[:, 1] > 0.5
    middle = np.median(xyz[high][:, [0, 2]], axis=0)
    near = np.hypot(xyz[:, 0] - middle[0], xyz[:, 2] - middle[1]) < OBJECT_RADIUS_IN
    return table[(xyz[:, 1] > ABOVE_MAT_IN) & near]


def thin_out(xyz, spacing):
    """One point per little cube, so the fit is quick and dense spots don't count extra."""
    cells = np.floor(xyz / spacing).astype(np.int64)
    _, first = np.unique(cells, axis=0, return_index=True)
    return xyz[first]


class NearestFinder:
    """Finds, for any point, the closest point of a fixed cloud (OpenCV's FLANN k-d tree)."""
    def __init__(self, xyz):
        self.xyz = xyz
        self.index = cv2.flann_Index(xyz.astype(np.float32), dict(algorithm=1, trees=4))

    def nearest(self, query):
        found, squared = self.index.knnSearch(query.astype(np.float32), 1, params=dict(checks=64))
        return self.xyz[found[:, 0]], np.sqrt(squared[:, 0])


def best_turn(a, b):
    """The turn and shift that best lays points a onto points b (pairs, same order)."""
    ma, mb = a.mean(0), b.mean(0)
    U, _, Vt = np.linalg.svd((b - mb).T @ (a - ma))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    return R, mb - R @ ma


def icp(moving, finder, R, shift, start_reach, end_reach, rounds):
    """Nudges `moving` onto the finder's cloud, only pairing points closer than `reach`."""
    for step in range(rounds):
        reach = start_reach * (end_reach / start_reach) ** (step / max(rounds - 1, 1))
        placed = moving @ R.T + shift
        partner, dist = finder.nearest(placed)
        pair = dist < reach
        if pair.sum() < 20:
            break
        R, shift = best_turn(moving[pair], partner[pair])
    placed = moving @ R.T + shift
    _, dist = finder.nearest(placed)
    return R, shift, dist


def main_directions(xyz):
    """The cloud's longest, middle and shortest directions, as the columns of a proper turn."""
    _, vectors = np.linalg.eigh(np.cov((xyz - xyz.mean(0)).T))
    vectors = vectors[:, ::-1]
    if np.linalg.det(vectors) < 0:
        vectors[:, 2] *= -1
    return vectors


def all_24_turns():
    """Every way to point a box's three axes along three axes (24 proper turns)."""
    turns = []
    for order in itertools.permutations(range(3)):
        for signs in itertools.product([1, -1], repeat=3):
            M = np.zeros((3, 3))
            for row, (col, s) in enumerate(zip(order, signs)):
                M[row, col] = s
            if np.linalg.det(M) > 0:
                turns.append(M)
    return turns


# ----- The whole step ----------------------------------------------------------------------

def merge_scans(first_folder, second_folder, output_folder=None):
    first_file = os.path.join(first_folder, "real-size", "points-inches.ply")
    second_file = os.path.join(second_folder, "real-size", "points-inches.ply")
    output_folder = output_folder or os.path.join(first_folder, "merged")
    os.makedirs(output_folder, exist_ok=True)

    print("Reading the two scans ...")
    first = just_the_object(read_points(first_file))
    second = just_the_object(read_points(second_file))
    print(f"  object points: {len(first)} in the first, {len(second)} in the second")
    a = thin_out(xyz_of(second), SAMPLE_SPACING_IN)    # moves
    b = thin_out(xyz_of(first), SAMPLE_SPACING_IN)     # stays
    finder = NearestFinder(b)

    print("Trying 24 first guesses ...")
    Ea, Eb = main_directions(a), main_directions(b)
    results = []
    for M in all_24_turns():
        R = Eb @ M @ Ea.T
        shift = b.mean(0) - R @ a.mean(0)
        R, shift, dist = icp(a, finder, R, shift, 1.0, 0.15, 25)
        results.append(((dist < TOUCHING_IN).mean(), R, shift))
    results.sort(key=lambda r: -r[0])
    print("  best guesses touch: " + ", ".join(f"{r[0]:.0%}" for r in results[:4]))

    print("Fine fitting ...")
    _, R, shift = results[0]
    R, shift, dist = icp(a, finder, R, shift, 0.15, 0.03, 40)
    touching = dist < TOUCHING_IN
    gap = float(np.sqrt(np.mean(dist[touching] ** 2)))
    print(f"  {touching.mean():.0%} of the second scan's points touch the first; "
          f"their average gap is {gap:.3f} in")
    if results[1][0] > 0.9 * results[0][0] and touching.mean() < 0.5:
        print("  WARNING: two ways round fit almost equally well. Check the result by eye.")

    print("Saving ...")
    merged = np.concatenate([first, move(second, R, shift).astype(first.dtype)])
    points_file = os.path.join(output_folder, "points-merged.ply")
    write_points(points_file, merged)
    surface_file = os.path.join(output_folder, "surface-merged.ply")
    made = subprocess.run([COLMAP_PATH, "poisson_mesher", "--input_path", points_file,
                           "--output_path", surface_file, "--PoissonMeshing.trim", str(SURFACE_TRIM)],
                          capture_output=True, text=True)
    if made.returncode != 0:
        print("  COLMAP couldn't make the surface:", made.stderr[-500:])
    with open(os.path.join(output_folder, "merge.json"), "w") as f:
        json.dump({"first_scan": os.path.abspath(first_folder),
                   "second_scan": os.path.abspath(second_folder),
                   "turn": R.tolist(), "shift_in": shift.tolist(),
                   "share_touching": float(touching.mean()), "average_gap_in": gap}, f, indent=2)
    print(f"  Saved {len(merged)} points to {output_folder}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Join two real-size scans of the same object.")
    parser.add_argument("first", help="scan folder that stays put (e.g. scan/photos-scan)")
    parser.add_argument("second", help="scan folder that is moved onto it (e.g. scan/photos-upside-down-scan)")
    parser.add_argument("--output", help="where to save (default: <first>\\merged)")
    args = parser.parse_args()
    merge_scans(args.first, args.second, args.output)
