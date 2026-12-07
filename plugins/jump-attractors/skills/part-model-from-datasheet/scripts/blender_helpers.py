"""
blender_helpers.py
-----------------------------------------------------------------------------
The building blocks every make_<part>.py script uses: boxes, rods, cones,
lathe-turned shapes, rounded boards, colours, joining and cutting shapes,
saving the STL, and the check pictures (straight-on views on a white
background, tiled into one <part>-views.png).

They were written once per script in the Forced Perspective project (14 parts)
and gathered here so every part script stays short and they all work the same.

How a part script uses it: copy this file into the same folder as the part
scripts (the project's models/ folder), then at the top of make_<part>.py:

    import os, sys
    HERE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, HERE)           # Blender doesn't look next to the script by itself
    from blender_helpers import *

Runs inside Blender only (it needs bpy):
    "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --python models/make_<part>.py

All sizes are millimetres. Every shape has its real size baked into its mesh,
so the STL comes out exactly where the numbers say.
-----------------------------------------------------------------------------
"""

import math
import os
import tempfile

import bmesh
import bpy
import mathutils

__all__ = ["start_empty_scene", "box", "rod", "lathe", "tapered_box", "rounded_board", "round_edges",
           "paint", "join", "merge", "export_stl", "print_size", "render_views", "COLOURS"]

# Colours for the check pictures (the STL itself has no colour). Red, green, blue from 0 to 1.
COLOURS = {
    "black plastic": (0.08, 0.08, 0.08),
    "grey plastic": (0.45, 0.45, 0.45),
    "white plastic": (0.92, 0.92, 0.9),
    "steel": (0.62, 0.64, 0.66),
    "brass": (0.80, 0.65, 0.30),
    "copper": (0.75, 0.42, 0.20),
    "green board": (0.10, 0.45, 0.25),
    "blue board": (0.12, 0.30, 0.65),
    "red": (0.80, 0.12, 0.10),
    "red plastic": (0.80, 0.12, 0.10),
    "green plastic": (0.15, 0.60, 0.25),
    "blue plastic": (0.15, 0.35, 0.75),
    "yellow plastic": (0.95, 0.80, 0.15),
    "orange plastic": (0.95, 0.50, 0.10),
    "aluminium": (0.78, 0.79, 0.80),
}


def start_empty_scene():
    """Start from nothing: no default cube, light or camera."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _bake(ob):
    """Put the object's position, turn and size into its mesh, so the STL keeps the exact numbers."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


# ----- Shapes -------------------------------------------------------------------

def box(name, x0, x1, y0, y1, z0, z1):
    """A box between two corners."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    ob = bpy.context.active_object
    ob.name, ob.scale = name, (x1 - x0, y1 - y0, z1 - z0)
    return _bake(ob)


def rod(name, diameter, start, end, axis="z", at=(0.0, 0.0), end_diameter=None, vertices=48):
    """A cylinder along one axis, from `start` to `end` on that axis.
    at = where it sits on the other two axes, in order: axis "z" -> (x, y), "y" -> (x, z), "x" -> (y, z).
    Give end_diameter for a cone: `diameter` is at `start`, `end_diameter` at `end`."""
    d1 = diameter if end_diameter is None else end_diameter
    middle = (start + end) / 2
    a, b = at
    location = {"x": (middle, a, b), "y": (a, middle, b), "z": (a, b, middle)}[axis]
    # Blender makes cones pointing up +Z (radius1 at the bottom); turn them onto the axis,
    # and flip them when `end` is below `start`.
    up = 1 if end >= start else -1
    rotation = {"x": (0, math.radians(90 * up), 0), "y": (math.radians(-90 * up), 0, 0),
                "z": (0 if up > 0 else math.pi, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=diameter / 2, radius2=d1 / 2,
                                    depth=abs(end - start), location=location, rotation=rotation)
    ob = bpy.context.active_object
    ob.name = name
    return _bake(ob)


def lathe(name, profile, segments=96):
    """A round part made by spinning an outline around the Z axis (like a wood lathe).
    profile = list of (radius, z) points: start ON the axis at the bottom, go round the
    outside, and finish ON the axis at the top."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments),
                                        r * math.sin(2 * math.pi * i / segments), z))
                          for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tapered_box(name, bottom_x, bottom_y, top_x, top_y, z0, z1):
    """A box centred on X = Y = 0 whose top face is smaller than its bottom face (slanted sides)."""
    ob = box(name, -bottom_x / 2, bottom_x / 2, -bottom_y / 2, bottom_y / 2, z0, z1)
    for v in ob.data.vertices:
        if v.co.z > (z0 + z1) / 2:   # shrink only the top four corners
            v.co.x *= top_x / bottom_x
            v.co.y *= top_y / bottom_y
    return ob


def rounded_board(name, length, width, thick, radius):
    """A flat board with rounded corners, centred on X = Y = 0, from Z = 0 up to Z = thick:
    a cross of two boxes, plus a cylinder in each corner."""
    r = radius
    board = box(name, -length / 2 + r, length / 2 - r, -width / 2, width / 2, 0, thick)
    join(board, box("cross", -length / 2, length / 2, -width / 2 + r, width / 2 - r, 0, thick))
    for sx in (-1, 1):
        for sy in (-1, 1):
            join(board, rod("corner", 2 * r, 0, thick, at=(sx * (length / 2 - r), sy * (width / 2 - r))))
    return board


def round_edges(ob, width, segments=4):
    """Round all the sharp edges of a simple block, like a moulded plastic case."""
    m = ob.modifiers.new("round", "BEVEL")
    m.width, m.segments, m.limit_method = width, segments, "ANGLE"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


# ----- Colour, joining ----------------------------------------------------------

def paint(ob, colour):
    """Colour a piece for the check pictures. colour = a name from COLOURS, an (r, g, b), or a grey 0..1.
    Paint pieces BEFORE joining them: join() keeps each piece's colour."""
    if isinstance(colour, str):
        if colour not in COLOURS:     # a typo or a new name: say so, and carry on in grey
            print(f"WARNING: no colour called '{colour}'. Use one of: {', '.join(COLOURS)}, or (r, g, b). Using grey.")
            colour = "grey plastic"
        name, rgb = colour, COLOURS[colour]
    elif isinstance(colour, (int, float)):
        name, rgb = f"grey {colour:.2f}", (colour, colour, colour)
    else:
        name, rgb = "colour " + ",".join(f"{c:.2f}" for c in colour), tuple(colour)
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)            # what the check pictures (Workbench) show
    if mat.node_tree and mat.node_tree.nodes.get("Principled BSDF"):   # Blender 5 materials use nodes:
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)   # for .glb too
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def join(target, other, operation="UNION"):
    """Add (UNION) or cut away (DIFFERENCE) one shape into another, then delete the tool shape.
    EXACT booleans keep the sizes true; TRANSFER keeps each piece's colour."""
    m = target.modifiers.new(operation, "BOOLEAN")
    m.operation, m.solver, m.object = operation, "EXACT", other
    m.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(other)
    return target


def merge(name, parts):
    """Put many separate small shapes (like 30 pins) into one object, so one join() does them all."""
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    return ob


# ----- Saving -------------------------------------------------------------------

def export_stl(ob, path):
    """Save one object as a binary STL in millimetres."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    print("Saved", path)


def print_size(label, ob):
    """Print the model's overall size and where it sits, to check against the drawing's overall sizes."""
    lo = [min(v.co[i] for v in ob.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in ob.data.vertices) for i in range(3)]
    print(label, "Size (mm):", [round(h - l, 2) for l, h in zip(lo, hi)],
          "from", [round(v, 2) for v in lo], "to", [round(v, 2) for v in hi],
          "triangles:", sum(len(p.vertices) - 2 for p in ob.data.polygons))


def render_views(views, middle, ortho_scale, out_path, size=500, distance=200):
    """Straight-on (orthographic) views of everything in the scene, tiled side by side into one PNG.
    views = {name: (look FROM this direction, which way is up on screen)}, for example
            {"top": ((0, 0, 1), (0, 1, 0)), "angle": ((1, -1, 0.8), (0, 0, 1))}.
    middle = the point the views look at (mm); ortho_scale = how many mm fit across a picture."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.show_cavity = True
    shading.color_type = "MATERIAL"                 # each piece in its paint() colour
    shading.show_object_outline = True              # dark edge lines make flat boards readable
    shading.background_type = "VIEWPORT"
    shading.background_color = (1, 1, 1)
    scene.view_settings.view_transform = "Standard"  # without this the white background renders grey
    scene.render.resolution_x = scene.render.resolution_y = size
    cam = bpy.data.objects.new("view", bpy.data.cameras.new("view"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", ortho_scale, distance * 5

    folder = tempfile.mkdtemp()
    paths = []
    for name, (frm, up) in views.items():
        d = mathutils.Vector(frm).normalized()
        cam.location = mathutils.Vector(middle) + d * distance
        # A camera looks down its own -Z with +Y up on screen: build that turn directly
        # (to_track_quat alone leaves the view rolled).
        screen_up = mathutils.Vector(up)
        screen_up = (screen_up - screen_up.dot(d) * d).normalized()
        screen_right = screen_up.cross(d)
        cam.rotation_euler = mathutils.Matrix((screen_right, screen_up, d)).transposed().to_euler()
        scene.render.filepath = os.path.join(folder, f"view-{len(paths)}.png")
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    bpy.data.objects.remove(cam)

    # Paste the views side by side (Blender's own image tools, no extra installs).
    images = [bpy.data.images.load(p) for p in paths]
    w, h = images[0].size
    sheet = bpy.data.images.new("views", w * len(images), h)
    pixels = [0.0] * (w * len(images) * h * 4)
    for n, im in enumerate(images):
        px = im.pixels[:]
        for row in range(h):
            start = (row * w * len(images) + n * w) * 4
            pixels[start:start + w * 4] = px[row * w * 4:(row + 1) * w * 4]
    sheet.pixels = pixels
    sheet.filepath_raw = out_path
    sheet.file_format = "PNG"
    sheet.save()
    for im in images:
        bpy.data.images.remove(im)
    for p in paths:
        os.remove(p)
    os.rmdir(folder)
    print("Saved", out_path, "(views: " + ", ".join(views) + ")")
