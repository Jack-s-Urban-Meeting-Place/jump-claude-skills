"""
update_parts.py
-----------------------------------------------------------------------------
Run this after a part file changes (edited by hand, or saved from the Part
Explorer page). For every <name>-primitives.json in the models folder it:

  1. builds the part in Blender (build_part.py): <name>-primitives-mm.stl and
     <name>-primitives-views.png, next to the part file;
  2. packs every part file, plus its scan for comparison, into
     assembly/part-primitives-data.js, which the Part Explorer page reads.

Why a .js file: the Explorer is opened straight from the disk (double-click),
and a page opened that way can't read other files. A <script> file is the one
thing it can load.

Run it with:
    python update_parts.py models                 (from the project folder)
    python update_parts.py models --no-build      (only repack for the Explorer: no Blender)
The Explorer data goes to <models>/../assembly/ (or --output).
Needs: numpy, opencv-python; Blender for building.
-----------------------------------------------------------------------------
"""

import argparse
import base64
import glob
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compare_to_scan import scan_in_blender_mm
from mesh_tools import read_mesh

SCAN_TRIANGLES = 30000     # scans with more triangles are thinned for the page (it only shows them faintly)


def find_blender():
    """Blender, found the same way as the photo-scan skill does (or on the PATH)."""
    sys.path.insert(1, os.path.join(HERE, "..", "..", "scan-object-from-photos", "scripts"))
    try:
        from find_programs import find_blender as finder
        return finder()
    except ImportError:
        import shutil
        return os.environ.get("BLENDER") or shutil.which("blender")


def packed(array):
    return base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")


def scan_for_page(part_path, part):
    """The part's scan in the part file's millimetres, packed small, or None if it isn't there."""
    if not part.get("scan") or not part.get("to_blender"):
        return None
    path = os.path.normpath(os.path.join(os.path.dirname(part_path), part["scan"]))
    if not os.path.exists(path):
        print(f"   (scan {part['scan']} not found beside the part file: the page won't show it)")
        return None
    xyz, _, tri = read_mesh(path)
    if len(tri) > SCAN_TRIANGLES:
        tri = tri[np.random.default_rng(1).choice(len(tri), SCAN_TRIANGLES, replace=False)]
    mm = scan_in_blender_mm(xyz, part["to_blender"]).astype(np.float32)
    used = np.unique(tri)
    renumber = -np.ones(len(mm), np.int64)
    renumber[used] = np.arange(len(used))
    return {"positions": packed(mm[used]), "indices": packed(renumber[tri].astype(np.uint32))}


def main():
    parser = argparse.ArgumentParser(description="Rebuild parts and pack them for the Part Explorer.")
    parser.add_argument("models", help="the folder with the <name>-primitives.json part files")
    parser.add_argument("--output", help="where part-primitives-data.js goes (default: <models>/../assembly)")
    parser.add_argument("--no-build", action="store_true", help="only pack for the Explorer; don't run Blender")
    args = parser.parse_args()
    models = os.path.abspath(args.models)
    files = sorted(glob.glob(os.path.join(models, "*-primitives.json")))
    if not files:
        sys.exit(f"No *-primitives.json part files in {models}")

    if not args.no_build:
        blender = find_blender()
        if not blender:
            sys.exit("Blender not found (set the BLENDER environment variable), or use --no-build.")
        for path in files:
            print(f"Building {os.path.basename(path)} ...")
            result = subprocess.run([blender, "-b", "--python", os.path.join(HERE, "build_part.py"), "--", path],
                                    capture_output=True, text=True)
            if result.returncode != 0 or "Traceback" in result.stdout + result.stderr:
                sys.exit("Blender stopped with an error:\n" + (result.stdout + result.stderr)[-1500:])
            size = [l for l in result.stdout.splitlines() if "Size (mm)" in l]
            print("   " + (size[0] if size else "built"))
            for warning in (l for l in result.stdout.splitlines() if l.startswith("WARNING")):
                print("   " + warning)

    parts = {}
    for path in files:
        part = json.load(open(path, encoding="utf-8"))
        parts[part["part"]] = {"file": os.path.basename(path), "part": part, "scan": scan_for_page(path, part)}
    output = os.path.abspath(args.output or os.path.join(models, "..", "assembly"))
    os.makedirs(output, exist_ok=True)
    out = os.path.join(output, "part-primitives-data.js")
    with open(out, "w", encoding="utf-8") as f:
        f.write("// part-primitives-data.js: MADE BY update_parts.py (model-from-mesh skill), don't edit by hand.\n")
        f.write("// Every part file in the models folder, and its scan (millimetres, float32 x,y,z + uint32\n")
        f.write("// triangle corners, base64), for the Part Explorer page.\n")
        f.write(f"const PART_PRIMITIVES = {json.dumps({'folder': os.path.basename(models), 'parts': parts})};\n")
    print(f"Packed {len(parts)} part(s) for the Part Explorer: {out} ({os.path.getsize(out) // 1024} KB)")


if __name__ == "__main__":
    main()
