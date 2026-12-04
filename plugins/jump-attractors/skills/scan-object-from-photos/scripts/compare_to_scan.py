"""
compare_to_scan.py
-----------------------------------------------------------------------------
Checks a clean model (the STL from make_<name>-primitives.py, or any model in
the same axes) against the photo scan it was built from. It answers two
questions, in millimetres:

  1. How much of the SCAN does the model miss?   (scan surface far from the model)
  2. How much of the MODEL is made up?           (model surface far from the scan)

and draws a check picture, <model>-vs-scan.png: three straight-on views (front,
side, top). Top row: the scan, coloured by how far it is from the model. Bottom
row: the model, coloured by how far it is from the scan.
    green  within 1 mm      yellow  1 to 3 mm      red  more than 3 mm
Red areas on the top row are parts of the object the model leaves out; red on the
bottom row is material the model adds that isn't there.

Run it with:
    python compare_to_scan.py scan/model/my-object.ply scan/model/my-object-primitives-mm.stl
It reads <name>-primitives.json (next to the STL) to line the two up.
Needs: numpy, opencv-python.
-----------------------------------------------------------------------------
"""

import argparse
import json
import math
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fit_primitives import turn_y
from mesh_tools import nearest_distance, read_mesh, read_stl, sample_surface

GOOD_MM, OK_MM = 1.0, 3.0
COLOURS = {"good": (90, 170, 60), "ok": (40, 200, 230), "bad": (50, 50, 220)}   # blue, green, red
VIEWS = [("front", 0, 2, 1), ("side", 1, 2, 0), ("top", 0, 1, 2)]   # name, across, up, depth (Blender axes)


def scan_in_blender_mm(xyz, t):
    """Scan inches -> the Blender script's millimetres (see to_blender in the JSON)."""
    p = turn_y(xyz, t["turn_degrees"])
    return np.stack([(p[:, 0] - t["centre_x"]) * 25.4, -(p[:, 2] - t["centre_z"]) * 25.4,
                     (p[:, 1] - t["bottom"]) * 25.4], 1)


def colour_of(d):
    out = np.empty((len(d), 3), np.uint8)
    out[:] = COLOURS["bad"]
    out[d <= OK_MM] = COLOURS["ok"]
    out[d <= GOOD_MM] = COLOURS["good"]
    return out


def view(points, colours, across, up, depth, low, high, size=420):
    """A straight-on picture of coloured points; nearer points cover farther ones."""
    scale = (size - 20) / max(high[across] - low[across], high[up] - low[up])
    picture = np.full((size, size, 3), 255, np.uint8)
    u = ((points[:, across] - low[across]) * scale + 10).astype(int)
    v = (size - 10 - (points[:, up] - low[up]) * scale).astype(int)
    order = np.argsort(points[:, depth])            # far to near (larger depth = nearer the viewer)
    for du in (-1, 0, 1):                          # 3 x 3 pixel dots, so hidden faces don't show through
        for dv in (-1, 0, 1):
            uu, vv = np.clip(u[order] + du, 0, size - 1), np.clip(v[order] + dv, 0, size - 1)
            picture[vv, uu] = colours[order]
    return picture


def summary(label, d):
    return (f"{label}: half within {np.median(d):.1f} mm, 90% within {np.percentile(d, 90):.1f} mm; "
            f"{100 * np.mean(d <= GOOD_MM):.0f}% within {GOOD_MM:g} mm, {100 * np.mean(d <= OK_MM):.0f}% within {OK_MM:g} mm")


def compare(scan_path, stl_path, json_path=None):
    json_path = json_path or stl_path.replace("-mm.stl", ".json")
    transform = json.load(open(json_path, encoding="utf-8"))["to_blender"]
    s_xyz, _, s_tri = read_mesh(scan_path)
    s_xyz = scan_in_blender_mm(s_xyz, transform)
    m_xyz, m_tri = read_stl(stl_path)
    scan_points, _ = sample_surface(s_xyz, s_tri, 0.6)
    model_points, _ = sample_surface(m_xyz, m_tri, 0.6)
    missed = nearest_distance(model_points, scan_points)     # scan -> model
    made_up = nearest_distance(scan_points, model_points)    # model -> scan
    lines = [summary("Scan covered by the model", missed), summary("Model backed by the scan", made_up)]
    print("\n".join(lines))

    low = np.minimum(scan_points.min(0), model_points.min(0))
    high = np.maximum(scan_points.max(0), model_points.max(0))
    rows = []
    for points, d in ((scan_points, missed), (model_points, made_up)):
        rows.append(np.hstack([view(points, colour_of(d), a, u, dep, low, high) for _, a, u, dep in VIEWS]))
    picture = np.vstack(rows)
    for i, (name, *_ ) in enumerate(VIEWS):
        cv2.putText(picture, name, (i * 420 + 8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 60, 60), 1)
    cv2.putText(picture, "scan vs model", (8, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 60, 60), 1)
    cv2.putText(picture, "model vs scan", (8, 420 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 60, 60), 1)
    out = stl_path.replace("-mm.stl", "-vs-scan.png")
    cv2.imwrite(out, picture)
    print("Saved", out)
    return {"scan_within_1mm": float(np.mean(missed <= 1)), "model_within_1mm": float(np.mean(made_up <= 1)),
            "scan_median_mm": float(np.median(missed)), "model_median_mm": float(np.median(made_up))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="How close is a clean model to the scan?")
    parser.add_argument("scan", help="the low-poly scan (.ply, inches)")
    parser.add_argument("model", help="the model's STL (millimetres, from make_<name>-primitives.py)")
    parser.add_argument("--json", help="the <name>-primitives.json (default: next to the STL)")
    args = parser.parse_args()
    compare(os.path.abspath(args.scan), os.path.abspath(args.model), args.json)
