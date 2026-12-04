"""
pack_for_viewer.py
-----------------------------------------------------------------------------
Packs the part models (the *-mm.stl files in the project's models/ folder)
into one JavaScript file, assembly/part-models-data.js, so the 3D viewer
(jump-attractor-docs skill) can show the real shapes.

Why a .js file and not the STLs themselves: the viewer is opened straight from
the disk (double-click index.html), and a page opened that way isn't allowed to
read other files. A <script> file is the one thing it can load.

Copy this script into the project's models/ folder and run it after changing or
adding a part model:
    python models/pack_for_viewer.py
Every <name>-mm.stl in models/ becomes a model called <name> (for example
solenoid-rob-11015-mm.stl -> "solenoid-rob-11015"); part-layout.js places them.
Once assembly/part-layout.js exists, only the models it names are packed (a big scan
lying in models/ would otherwise make the viewer slow to open).
Sizes stay in millimetres, each in its own STL axes.

Needs:  python -m pip install numpy
-----------------------------------------------------------------------------
"""

import base64
import glob
import json
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ----- Settings -----------------------------------------------------------------
MODELS_FOLDER = HERE
OUTPUT = os.path.join(HERE, "..", "assembly", "part-models-data.js")
LAYOUT = os.path.join(HERE, "..", "assembly", "part-layout.js")

# Extra options for single files, by model name. "drop_below_y" leaves out a loose piece:
# for example a wall adapter's STL that also has its DC plug lying beside it, which the
# viewer draws as a cable instead:   "adapter-swi18-5v": {"drop_below_y": -25},
OPTIONS = {
}

# Leave these files out (for example a second, "pressed" position of a button).
SKIP = ("-pressed-mm.stl", "-power-on-mm.stl")


def read_stl(path):
    """Triangles from a binary STL (what Blender writes), as an (n, 3, 3) array in mm."""
    with open(path, "rb") as f:
        f.read(80)
        count = struct.unpack("<I", f.read(4))[0]
        record = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
        data = np.frombuffer(f.read(count * record.itemsize), dtype=record)
    return data["v"].astype(np.float32)


def shared_corners(triangles):
    """Turn a triangle soup into corner points + a list of which points make each triangle.
    Corners shared by several triangles are stored once: about 3 times smaller."""
    corners = triangles.reshape(-1, 3)
    rounded = np.round(corners / 0.001).astype(np.int64)            # same point = same to 1 µm
    _, first, index = np.unique(rounded, axis=0, return_index=True, return_inverse=True)
    return corners[first], index.reshape(-1).astype(np.uint32)


def packed(array):
    return base64.b64encode(array.tobytes()).decode("ascii")


def main():
    files = sorted(f for f in glob.glob(os.path.join(MODELS_FOLDER, "*-mm.stl")) if not f.endswith(SKIP))
    if os.path.exists(LAYOUT):
        text = open(LAYOUT, encoding="utf-8").read()
        layout = json.loads(text[text.index("{", text.index("const PART_LAYOUT")):text.rindex("}") + 1])
        wanted = {p["model"] for p in layout["parts"]}
        left_out = [f for f in files if os.path.basename(f)[:-len("-mm.stl")] not in wanted]
        files = [f for f in files if f not in left_out]
        if left_out:
            print("Not in part-layout.js, so not packed:", ", ".join(os.path.basename(f) for f in left_out))
        missing = wanted - {os.path.basename(f)[:-len("-mm.stl")] for f in files}
        if missing:
            print("WARNING: part-layout.js names models with no STL here:", ", ".join(sorted(missing)))
    if not files:
        print("No *-mm.stl files in", MODELS_FOLDER)
        return
    models = {}
    for path in files:
        name = os.path.basename(path)[:-len("-mm.stl")]
        how = OPTIONS.get(name, {})
        triangles = read_stl(path)
        if "drop_below_y" in how:
            triangles = triangles[~(triangles[:, :, 1] < how["drop_below_y"]).all(axis=1)]
        points, index = shared_corners(triangles)
        models[name] = {
            "file": os.path.basename(path),
            "min": [round(float(v), 2) for v in points.min(axis=0)],
            "max": [round(float(v), 2) for v in points.max(axis=0)],
            "positions": packed(points.astype(np.float32)),
            "indices": packed(index),
        }
        print(f"{name:28s} {len(triangles):6d} triangles  {len(points):6d} corners")

    os.makedirs(os.path.dirname(os.path.abspath(OUTPUT)), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write("// part-models-data.js: MADE BY models/pack_for_viewer.py, don't edit by hand.\n")
        f.write("// The real shape of each bought part, from the STL files in models/ (millimetres,\n")
        f.write("// each in its own STL axes). part-layout.js says where each goes.\n")
        f.write("// positions = float32 x,y,z; indices = uint32, three per triangle; both base64.\n")
        f.write("const PART_MODELS = " + json.dumps(models) + ";\n")
    print(f"Saved {os.path.normpath(OUTPUT)} ({os.path.getsize(OUTPUT) // 1024} KB)")


main()
