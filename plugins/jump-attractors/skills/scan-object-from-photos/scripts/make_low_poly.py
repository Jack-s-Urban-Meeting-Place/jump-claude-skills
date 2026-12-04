"""
make_low_poly.py
-----------------------------------------------------------------------------
Last step of the photo scan (Step 4): turns the big scan surface into a light,
tidy 3D model that other people and programs can use.

How it works, in plain words:
  1. Tidies the scan's surface: drops the mat, keeps only the parts that real
     scan points back up (the surface maker invents a little skin where it had
     no data) and drops loose bits.
  2. Blender makes it lighter (about 40,000 triangles instead of millions) and
     smooths away the scan's fine crinkles a little (blender_simplify.py).
  3. Optionally fills a shiny or black area the photos couldn't see with a plain
     block (--fill), measured from the parts of the object the scan DID see.
  4. Checks that the light model stays within --tolerance of the full scan, and
     says so plainly.
  5. Saves <name>.glb (3D apps, web pages), <name>-mm.stl (CAD, 3D printing),
     <name>.ply (inches, for fit_primitives.py) and <name>-views.png.

Run it with (after scan_photos.py, and merge_scans.py if there are two scans):
    python make_low_poly.py scan/photos-scan --name my-object --output scan/model
It uses <scan>/merged/ if it exists (two scans joined), otherwise <scan>/real-size/.
Options:
    --faces 40000              triangles in the light model (20,000 is often still fine)
    --tolerance 0.06           inches the light model may differ from the full scan
    --fill x0,x1,y0,y1,z0,z1   a plain block (inches, scan axes) for an area the scan missed
Needs Blender (found by find_programs.py), numpy and opencv-python. A few minutes.
Axes and units: inches, y up from the mat, x and z across the mat from square A1.
-----------------------------------------------------------------------------
"""

import argparse
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from find_programs import need
from merge_scans import read_points, xyz_of
# mesh_tools.py lives in the model-from-mesh skill (installed beside this one).
sys.path.insert(1, os.path.join(HERE, "..", "..", "model-from-mesh", "scripts"))
from mesh_tools import keep_used, nearest_distance, read_mesh, sample_surface, write_mesh

# ----- Settings ----------------------------------------------------------------
BACKED_UP_IN = 0.08        # keep surface only where a scan point is this close (inches)
ABOVE_MAT_IN = 0.06        # surface lower than this is the mat, not the object
MIN_OBJECT_HEIGHT_IN = 0.25  # a loose piece lower than this is a lifted mat seam or tape, not the object
SMOOTH_STRENGTH = 0.3      # gentle: 0.5 x 4 passes pushed 0.5% of the camera scan past tolerance
SMOOTH_PASSES = 2
FILL_COLOUR = (38, 38, 38)


def scan_files(scan):
    """The best surface and points in a scan folder: joined scans first, then one scan."""
    for folder, surface, points in [("merged", "surface-merged.ply", "points-merged.ply"),
                                    ("real-size", "surface-inches.ply", "points-inches.ply")]:
        s, p = os.path.join(scan, folder, surface), os.path.join(scan, folder, points)
        if os.path.exists(s) and os.path.exists(p):
            return s, p
    sys.exit(f"No real-size scan in {scan}. Run scan_photos.py (and merge_scans.py) first.")


def tidy(surface_file, points_file):
    """Step 1: keep only surface above the mat that scan points back up, in big connected pieces."""
    xyz, rgb, tri = read_mesh(surface_file)
    points = xyz_of(read_points(points_file))
    points = points[points[:, 1] > ABOVE_MAT_IN]
    keep = (nearest_distance(points, xyz) < BACKED_UP_IN) & (xyz[:, 1] > ABOVE_MAT_IN)
    tri = tri[keep[tri].all(1)]
    # Join triangles that share corners into pieces; keep pieces bigger than 1% of the whole.
    parent = np.arange(len(xyz))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in tri:
        ra = root(a)
        parent[root(b)] = ra
        parent[root(c)] = ra
    roots = np.array([root(a) for a in tri[:, 0]])
    names, sizes = np.unique(roots, return_counts=True)
    big = [n for n in names[sizes > 0.01 * len(tri)]
           if xyz[tri[roots == n]].reshape(-1, 3)[:, 1].max() > MIN_OBJECT_HEIGHT_IN]   # stands up from the mat
    tri = tri[np.isin(roots, big)]
    print(f"  kept {len(tri)} triangles in {len(big)} piece(s)")
    return keep_used(xyz, rgb, tri)


def add_block(xyz, rgb, tri, box):
    """Step 3: a plain box for an area the photos couldn't measure."""
    x0, x1, y0, y1, z0, z1 = box
    corners = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    block = np.array([t for a, b, c, d in sides for t in ((a, b, c), (a, c, d))]) + len(xyz)
    return (np.vstack([xyz, corners]), np.vstack([rgb, np.tile(FILL_COLOUR, (8, 1))]).astype(np.uint8),
            np.vstack([tri, block]))


def how_far(full_xyz, xyz, tri):
    """Step 4: distance from every full-detail corner to the light model's surface."""
    samples, _ = sample_surface(xyz, tri, 0.008)
    return nearest_distance(samples, full_xyz)


def blender(*args):
    result = subprocess.run([need("Blender"), "-b", "--python", os.path.join(HERE, "blender_simplify.py"), "--",
                             *args], capture_output=True, text=True)
    if result.returncode != 0 or "Traceback" in result.stderr + result.stdout:
        sys.exit("Blender stopped with an error:\n" + (result.stderr + result.stdout)[-1500:])


def make_low_poly(scan, name, output, faces=40000, tolerance=0.06, fill=None):
    import shutil
    import tempfile
    import cv2
    work = tempfile.mkdtemp(prefix="low-poly-")         # in-between files (large), deleted at the end
    os.makedirs(output, exist_ok=True)
    surface, points = scan_files(scan)
    print(f"1. Tidying the scan's surface ({os.path.relpath(surface, scan)}) ...")
    full = tidy(surface, points)
    write_mesh(os.path.join(work, "tidy.ply"), *full)
    print(f"2. Making it lighter in Blender ({faces} triangles) ...")
    blender("simplify", os.path.join(work, "tidy.ply"), os.path.join(work, "light.ply"),
            str(faces), str(SMOOTH_STRENGTH), str(SMOOTH_PASSES))
    light = read_mesh(os.path.join(work, "light.ply"))
    print("3. Checking it against the full scan ...")
    d = how_far(full[0], light[0], light[2])
    over = float((d > tolerance).mean())
    print(f"   half the surface within {np.median(d):.3f} in, 99% within {np.percentile(d, 99):.3f} in; "
          f"{100 * (1 - over):.2f}% within {tolerance} in")
    if over > 0.001:
        print("   WARNING: more than 0.1% is outside the tolerance. Raise --faces or lower the smoothing.")
    xyz, rgb, tri = light
    if fill:
        print("4. Filling the area the scan missed with a block ...")
        xyz, rgb, tri = add_block(xyz, rgb, tri, fill)
    final = os.path.join(output, name + ".ply")
    write_mesh(final, xyz, rgb, tri)
    print("5. Saving the model files and pictures (Blender) ...")
    blender("export", final, os.path.join(output, name), name.replace("-", " "))
    views = ("front-left", "front", "back-right")
    pictures = [cv2.imread(os.path.join(output, f"{name}-{v}.png")) for v in views]
    cv2.imwrite(os.path.join(output, name + "-views.png"), np.hstack(pictures))
    for v in views:
        os.remove(os.path.join(output, f"{name}-{v}.png"))
    size = xyz.max(0) - xyz.min(0)
    print(f"   {len(tri)} triangles, {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} in (x, y up, z).")
    print(f"   Saved {name}.glb, {name}-mm.stl, {name}.ply and {name}-views.png in {output}")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Make a light, tidy model from a photo scan.")
    parser.add_argument("scan", help="scan folder from scan_photos.py (e.g. scan/photos-scan)")
    parser.add_argument("--name", default="scanned-object", help="file name for the model (no spaces)")
    parser.add_argument("--output", help="where to save it (default: <scan>/../model)")
    parser.add_argument("--faces", type=int, default=40000)
    parser.add_argument("--tolerance", type=float, default=0.06)
    parser.add_argument("--fill", help="x0,x1,y0,y1,z0,z1 in inches: a block for an area the scan missed")
    args = parser.parse_args()
    scan = os.path.abspath(args.scan)
    output = os.path.abspath(args.output or os.path.join(os.path.dirname(scan), "model"))
    fill = [float(v) for v in args.fill.split(",")] if args.fill else None
    make_low_poly(scan, args.name, output, args.faces, args.tolerance, fill)
