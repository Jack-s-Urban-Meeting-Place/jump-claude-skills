"""
build_part.py
-----------------------------------------------------------------------------
Builds a part from its PART FILE (<name>-primitives.json): boxes with rounded
edges, cylinders and holes, all in millimetres. Saves the STL for CAD and 3D
printing, and a picture of four views to check it by eye.

The part file is the one place the sizes live. It's made by fit_primitives.py
from a scan, and changed by hand or in the Part Explorer page (click a shape,
type the caliper reading, Save). Then run this again to rebuild the STL.

Run it with Blender (no window needed):
    blender -b --python build_part.py -- models/my-object-primitives.json
    blender -b --python build_part.py -- models/            (every *-primitives.json there)
Makes, next to each part file:
    my-object-primitives-mm.stl     millimetres, Z up, for Fusion / CAD / slicers
    my-object-primitives-views.png  front, side, top and an angled view

Uses blender_helpers.py from the part-model-from-datasheet skill (found beside this
script, beside the part file, or in that skill's folder).
-----------------------------------------------------------------------------
"""

import glob
import json
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))

# ----- Settings ----------------------------------------------------------------
SINK_MM = 1.0          # an attached cylinder (a knob) reaches this far into what it stands on, so they join
HOLE_EXTRA_MM = 0.5    # holes are cut this much longer at each end, so they cut cleanly through
CYLINDER_SIDES = 64


def find_helpers(part_folder):
    for folder in (HERE, part_folder, os.path.join(HERE, "..", "..", "part-model-from-datasheet", "scripts")):
        if os.path.exists(os.path.join(folder, "blender_helpers.py")):
            sys.path.insert(0, os.path.abspath(folder))
            return
    sys.exit("Can't find blender_helpers.py (from the part-model-from-datasheet skill). Copy it beside this script.")


def fillet_box(ob, radii):
    """Round the named edges of a box ("+X+Z" = the top edge on the +X side). Bevel weights
    let each edge have its own radius in one bevel."""
    radii = {k: r for k, r in radii.items() if r > 0}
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
    """Join every piece in one go. Blender's MANIFOLD solver stays clean with many touching
    boxes; joining them one at a time with EXACT broke after about 100 pieces."""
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


def round_shape(s, extra_start, extra_end, sides):
    """A cylinder or hole from its base point, direction, length and diameter."""
    from blender_helpers import rod
    k = "xyz".index(s["axis"])
    others = [s["base"][i] for i in range(3) if i != k]
    start = s["base"][k] - s["direction"] * extra_start
    end = s["base"][k] + s["direction"] * (s["length"] + extra_end)
    return rod(s["name"], s["diameter"], start, end, axis=s["axis"], at=tuple(others), vertices=sides)


def build(part):
    from blender_helpers import box, join, paint
    pieces = []
    for s in part["shapes"]:
        if s["type"] == "box":
            lo = [c - d / 2 for c, d in zip(s["centre"], s["size"])]
            hi = [c + d / 2 for c, d in zip(s["centre"], s["size"])]
            pieces.append(fillet_box(box(s["name"], lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), s.get("fillets", {})))
        elif s["type"] == "cylinder":
            sink = SINK_MM if s.get("attached") else 0.05
            pieces.append(round_shape(s, sink, 0.05, CYLINDER_SIDES))
    if not pieces:
        sys.exit("The part file has no boxes or cylinders.")
    model = union_all(pieces)
    for s in part["shapes"]:
        if s["type"] == "hole":
            join(model, round_shape(s, HOLE_EXTRA_MM, HOLE_EXTRA_MM, 32), "DIFFERENCE")
    paint(model, part.get("colour", "grey plastic"))
    model.name = part["part"]
    return model


def expected_size(part):
    """The size the shapes add up to (boxes and cylinders; holes only cut), to check the build against."""
    lo, hi = [float("inf")] * 3, [float("-inf")] * 3
    for s in part["shapes"]:
        if s["type"] == "box":
            a = [c - d / 2 for c, d in zip(s["centre"], s["size"])]
            b = [c + d / 2 for c, d in zip(s["centre"], s["size"])]
        elif s["type"] == "cylinder":
            k = "xyz".index(s["axis"])
            a, b = list(s["base"]), list(s["base"])
            b[k] += s["direction"] * s["length"]
            a, b = [min(u, v) for u, v in zip(a, b)], [max(u, v) for u, v in zip(a, b)]
            for i in range(3):
                if i != k:
                    a[i] -= s["diameter"] / 2
                    b[i] += s["diameter"] / 2
        else:
            continue
        lo = [min(u, v) for u, v in zip(lo, a)]
        hi = [max(u, v) for u, v in zip(hi, b)]
    return [h - l for l, h in zip(lo, hi)]


def check_size(part, ob):
    """Blender's join can fail without an error (shapes that only TOUCH, never overlap, are the usual
    cause): the part comes out missing pieces or 0 mm tall. Compare with what the shapes add up to."""
    built = [max(v.co[i] for v in ob.data.vertices) - min(v.co[i] for v in ob.data.vertices) for i in range(3)]
    want = expected_size(part)
    off = [abs(b - w) > max(1.0, 0.05 * w) for b, w in zip(built, want)]
    if any(off):
        print(f"WARNING: {part['part']} built {[round(v, 1) for v in built]} mm, but its shapes add up to "
              f"{[round(v, 1) for v in want]} mm. Look at its views picture. Usually the join failed: make shapes "
              "that touch overlap by about 0.1 mm and keep fillets under half the thinnest side. Or a hole cuts "
              "away more than it should. Fix it, then build again.")


def build_file(path):
    from blender_helpers import export_stl, print_size, render_views, start_empty_scene
    part = json.load(open(path, encoding="utf-8"))
    start_empty_scene()
    ob = build(part)
    out = path[:-len(".json")]
    export_stl(ob, out + "-mm.stl")
    print_size(part["part"] + ":", ob)
    check_size(part, ob)
    lo = [min(v.co[i] for v in ob.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in ob.data.vertices) for i in range(3)]
    size = max(h - l for l, h in zip(lo, hi))
    views = {"front": ((0, -1, 0), (0, 0, 1)), "side": ((1, 0, 0), (0, 0, 1)),
             "top": ((0, 0, 1), (0, 1, 0)), "angle": ((0.8, -1.0, 0.7), (0, 0, 1))}
    render_views(views, middle=[(l + h) / 2 for l, h in zip(lo, hi)], ortho_scale=size * 1.3,
                 distance=size * 3, out_path=out + "-views.png")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        sys.exit("Give the part file: blender -b --python build_part.py -- models/my-object-primitives.json")
    target = os.path.abspath(args[0])
    files = sorted(glob.glob(os.path.join(target, "*-primitives.json"))) if os.path.isdir(target) else [target]
    find_helpers(os.path.dirname(files[0]) if files else target)
    for path in files:
        build_file(path)


main()
