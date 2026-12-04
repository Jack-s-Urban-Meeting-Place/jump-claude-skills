"""
locate_marks.py
-----------------------------------------------------------------------------
Finds where coloured marks drawn on a scan photo are on the real-size 3D model.

Someone takes one of the scan photos, draws circles on it in pure red or pure
green (for example red = power button, green = threaded holes), and saves it
with the original name at the start (IMG_0043.jpg -> IMG_0043_power_button.png).
Because COLMAP knows exactly where the phone was for that photo, this script
follows the line from the phone through the middle of each circle until it
hits the model, and prints the spot in inches.

How it works, in plain words:
  1. Finds the photo in the scan by its name, and the phone's position and lens.
  2. Finds each red and each green circle (pure colours only, so the photo itself
     doesn't count) and takes its middle.
  3. Follows that line into the model: the first model points close to the line
     are the surface the mark is on. Also notes which way that surface faces.
  4. Moves the answer into real inches (transform.json), and, for a photo from
     the second scan of a merge, onto the first scan (merge.json).

Run it with:
  python locate_marks.py <scan folder> <marked photo> [--merge <merged folder>]
  e.g. python locate_marks.py scan/photos-scan "scan/marked/IMG_0043_power_button.png" --first-scan
       python locate_marks.py scan/photos-upside-down-scan "scan/marked/IMG_0016_holes.png"
              --merge scan/photos-scan/merged
       (a photo from the FIRST scan can use the merged model too: add --merge ... --first-scan)
Writes <marked photo name>-marks.json next to the model it used, and prints a table.
Needs: numpy and opencv-python.
-----------------------------------------------------------------------------
"""

import argparse
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from set_real_size import read_colmap_model
from merge_scans import read_points, xyz_of

# ----- Settings ----------------------------------------------------------------
COLOURS = {                       # name: (blue, green, red) test on each pixel
    "red": lambda b, g, r: (r > 200) & (g < 70) & (b < 70),
    "green": lambda b, g, r: (g > 200) & (r < 90) & (b < 110),
}
SMALLEST_MARK_PIXELS = 30         # ignore coloured specks smaller than this
LINE_REACH_IN = 0.04              # model points this close to the line count as "on" it


def find_marks(image):
    """Returns {colour: [outline, ...]}: for each drawn circle, the pixels just inside its line.
    Circles that touch each other stay separate because each has its own inside."""
    b, g, r = [image[..., i].astype(int) for i in range(3)]
    marks = {}
    for name, test in COLOURS.items():
        mask = test(b, g, r).astype(np.uint8) * 255
        outlines, tree = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        insides = [c[:, 0, :].astype(float) for c, link in zip(outlines, tree[0] if tree is not None else [])
                   if link[3] >= 0 and cv2.contourArea(c) >= SMALLEST_MARK_PIXELS]
        marks[name] = insides
    return marks


def where_line_hits(origin, direction, cloud, normals):
    """First surface along the line: returns (point, facing) or (None, None)."""
    to_points = cloud - origin
    along = to_points @ direction
    off = np.linalg.norm(to_points - np.outer(along, direction), axis=1)
    near = (off < LINE_REACH_IN) & (along > 0)
    if near.sum() < 5:
        return None, None
    first = np.percentile(along[near], 3)                       # the front surface, not points behind it
    front = near & (along < first + 0.08)
    point = origin + direction * np.median(along[front])
    facing = normals[front].mean(0) if normals is not None else np.zeros(3)
    if np.linalg.norm(facing) > 0:
        facing /= np.linalg.norm(facing)
        if facing @ direction > 0:                              # point it back toward the phone
            facing = -facing
    return point, facing


def locate_marks(scan_folder, marked_photo, merged_folder=None, first_scan=False):
    photos, _ = read_colmap_model(scan_folder)
    stem = os.path.basename(marked_photo)
    photo = next((p for p in photos if stem.upper().startswith(os.path.splitext(p["name"])[0].upper())), None)
    if photo is None:
        sys.exit(f"None of the scan's photos has a name that {stem} starts with.")
    print(f"{stem}\n  is scan photo {photo['name']}")

    with open(os.path.join(scan_folder, "real-size", "transform.json")) as f:
        t = json.load(f)
    scale, R, shift = t["scale_inches_per_colmap_unit"], np.array(t["R"]), np.array(t["shift"])
    turn2, shift2 = np.eye(3), np.zeros(3)
    if merged_folder:
        with open(os.path.join(merged_folder, "merge.json")) as f:
            m = json.load(f)
        if not first_scan:                                     # the first scan was never moved
            turn2, shift2 = np.array(m["turn"]), np.array(m["shift_in"])
        cloud_table = read_points(os.path.join(merged_folder, "points-merged.ply"))
        out_folder = merged_folder
    else:
        cloud_table = read_points(os.path.join(scan_folder, "real-size", "points-inches.ply"))
        out_folder = os.path.join(scan_folder, "real-size")
    cloud = xyz_of(cloud_table)
    normals = (np.stack([cloud_table["nx"], cloud_table["ny"], cloud_table["nz"]], 1).astype(float)
               if "nx" in cloud_table.dtype.names else None)

    image = cv2.imread(marked_photo)
    if image is None:                                          # OpenCV reads GIFs through VideoCapture
        ok, image = cv2.VideoCapture(marked_photo).read()
    K, dist = photo["camera"]
    origin = turn2 @ (scale * R @ photo["centre"] + shift) + shift2

    results = []
    print(f"  {'mark':<9}{'x':>8}{'y':>8}{'z':>8}   facing (x, y, z)")
    for colour, found in find_marks(image).items():
        found.sort(key=lambda c: (round(c[:, 1].mean() / 40), c[:, 0].mean()))   # top to bottom, left to right
        for n, inside in enumerate(found, 1):
            # Aim at 12 spots around the inside of the circle, not its middle: the middle of a
            # hole is dark and empty in the model, but the plate around it is solid.
            spots = inside[np.linspace(0, len(inside) - 1, 12).astype(int)]
            hits, facings = [], []
            for px, py in spots:
                flat = cv2.undistortPoints(np.array([[[px, py]]], np.float64), K, dist)[0, 0]
                direction = turn2 @ R @ photo["R"].T @ np.array([flat[0], flat[1], 1.0])
                direction /= np.linalg.norm(direction)
                point, facing = where_line_hits(origin, direction, cloud, normals)
                if point is not None:
                    hits.append(point); facings.append(facing)
            label = f"{colour} {n}"
            if len(hits) < 4:
                print(f"  {label:<9}  (most lines missed the model)")
                continue
            hits = np.array(hits)
            # Drop lines that slipped past the object to something far behind it.
            depth = np.linalg.norm(hits - origin, axis=1)
            keep = depth < np.median(depth) + 0.3
            point = np.median(hits[keep], axis=0)
            facing = np.median(np.array(facings)[keep], axis=0)
            facing /= max(np.linalg.norm(facing), 1e-9)
            middle = inside.mean(0)
            print(f"  {label:<9}{point[0]:8.2f}{point[1]:8.2f}{point[2]:8.2f}   "
                  f"({facing[0]:+.2f}, {facing[1]:+.2f}, {facing[2]:+.2f})   {keep.sum()}/12 lines")
            results.append({"mark": label, "colour": colour, "pixel": middle.round(1).tolist(),
                            "inches": point.round(3).tolist(), "facing": facing.round(3).tolist(),
                            "lines_used": int(keep.sum())})
    out_file = os.path.join(out_folder, os.path.splitext(stem)[0] + "-marks.json")
    with open(out_file, "w") as f:
        json.dump({"photo": photo["name"], "marked_photo": stem, "marks": results}, f, indent=2)
    print(f"  saved {out_file}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find coloured marks from a scan photo on the 3D model.")
    parser.add_argument("scan", help="the scan folder the photo belongs to")
    parser.add_argument("marked_photo", help="the marked-up photo (its name starts with the original's)")
    parser.add_argument("--merge", help="use the merged model in this folder (sees more sides)")
    parser.add_argument("--first-scan", action="store_true",
                        help="with --merge: this photo is from the first scan, which stayed put")
    args = parser.parse_args()
    locate_marks(args.scan, args.marked_photo, args.merge, args.first_scan)
