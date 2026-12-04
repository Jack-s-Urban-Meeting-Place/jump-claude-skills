"""
make_photo_guide.py
-----------------------------------------------------------------------------
Makes the two pictures that show people how to take the photos (Step 2):

  assets/photo-guide-rings.png     the object on the mat on a lazy Susan, with the
                                   three rings of camera spots (low, middle, high)
  assets/photo-guide-examples.png  what the photos look like from each ring, at four
                                   turns of the lazy Susan (0, 90, 180, 270 degrees)

Everything is drawn in Blender with the real photo mat as a picture on the lazy
Susan and a stand-in object (a box with a lens), so nobody's real photos are used.

Run it once after changing the rings below (the skill ships the pictures ready-made):
    python make_photo_guide.py
It turns the mat's PDF into a picture, then runs itself inside Blender.
Needs: Blender (find_programs.py), pypdfium2, numpy, opencv-python. About 2 minutes.
-----------------------------------------------------------------------------
"""

import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
MAT_PDF = os.path.join(ASSETS, "mats", "photo-mat-11x17.pdf")
MAT_SIZE = (17.0, 11.0)          # inches: the small mat's sheet

# ----- The three rings (inches from the middle of the lazy Susan) ----------------------
# name, how far out, how high, photos per turn, colour of the camera spots (r, g, b)
RINGS = [
    ("low", 17, 6.5, 16, (0.95, 0.55, 0.10)),      # about 15 degrees up
    ("middle", 15, 12.5, 16, (0.15, 0.45, 0.90)),  # about 35 degrees up
    ("high", 9, 17.5, 12, (0.20, 0.65, 0.30)),     # about 60 degrees up, looking down
]
EXAMPLE_TURNS = (0, 90, 180, 270)


# ----- Part 1: outside Blender -------------------------------------------------------

def make_pictures():
    import cv2
    import numpy as np
    import pypdfium2 as pdfium
    sys.path.insert(0, HERE)
    from find_programs import need

    work = tempfile.mkdtemp(prefix="photo-guide-")
    page = pdfium.PdfDocument(MAT_PDF)[0].render(scale=4).to_numpy()
    cv2.imwrite(os.path.join(work, "mat.png"), page)
    result = subprocess.run([need("Blender"), "-b", "--python", os.path.abspath(__file__), "--", work],
                            capture_output=True, text=True)
    if "Traceback" in result.stdout + result.stderr:
        sys.exit("Blender stopped with an error:\n" + (result.stdout + result.stderr)[-2000:])

    font = cv2.FONT_HERSHEY_SIMPLEX
    # Overview with a legend.
    overview = cv2.imread(os.path.join(work, "overview.png"))
    y = 34
    cv2.putText(overview, "Take three rings of photos. Turn the lazy Susan, not the object.", (20, y), font, 0.8, (40, 40, 40), 2)
    for name, out, up, count, colour in RINGS:
        y += 34
        angle = math.degrees(math.atan2(up - 2, out))
        bgr = tuple(int(255 * c) for c in colour[::-1])
        cv2.circle(overview, (32, y - 8), 9, bgr, -1)
        cv2.putText(overview, f"{name} ring: about {angle:.0f} degrees up, {count} photos (turn about {360 // count} degrees each time)",
                    (50, y), font, 0.62, (40, 40, 40), 1)
    cv2.imwrite(os.path.join(ASSETS, "photo-guide-rings.png"), overview)

    # Examples: one row per ring, one column per turn.
    rows = []
    for name, out, up, count, colour in RINGS:
        cells = []
        for turn in EXAMPLE_TURNS:
            cell = cv2.imread(os.path.join(work, f"example-{name}-{turn}.png"))
            cv2.rectangle(cell, (0, 0), (cell.shape[1] - 1, 30), (255, 255, 255), -1)
            cv2.putText(cell, f"{name} ring, turned {turn} degrees", (8, 21), font, 0.55, (40, 40, 40), 1)
            cells.append(cell)
        rows.append(np.hstack(cells))
    examples = np.vstack(rows)
    banner = np.full((44, examples.shape[1], 3), 255, np.uint8)
    cv2.putText(banner, "What the photos look like: the whole object, the mat's edges and targets around it, sharp and evenly lit.",
                (12, 29), font, 0.62, (40, 40, 40), 1)
    cv2.imwrite(os.path.join(ASSETS, "photo-guide-examples.png"), np.vstack([banner, examples]))
    print("Saved photo-guide-rings.png and photo-guide-examples.png in", os.path.normpath(ASSETS))


# ----- Part 2: inside Blender ------------------------------------------------------------

def build_scene(work):
    import bpy
    import mathutils

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "Standard"

    def material(name, colour, image=None, roughness=0.6):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*colour, 1)
        bsdf.inputs["Roughness"].default_value = roughness
        if image:
            tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(image)
            mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        return mat

    def add(ob, mat):
        ob.data.materials.append(mat)
        return ob

    # Table, lazy Susan (a round wooden turntable), the mat on top.
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -1.2))
    add(bpy.context.active_object, material("table", (0.82, 0.80, 0.76)))
    bpy.ops.mesh.primitive_cylinder_add(radius=7, depth=0.6, location=(0, 0, -0.9), vertices=96)
    add(bpy.context.active_object, material("lazy Susan base", (0.30, 0.20, 0.12)))
    bpy.ops.mesh.primitive_cylinder_add(radius=10.5, depth=0.6, location=(0, 0, -0.3), vertices=128)
    add(bpy.context.active_object, material("lazy Susan top", (0.55, 0.38, 0.22)))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.01))
    mat_ob = bpy.context.active_object
    mat_ob.scale = (MAT_SIZE[0], MAT_SIZE[1], 1)
    add(mat_ob, material("photo mat", (1, 1, 1), os.path.join(work, "mat.png"), roughness=0.8))

    # The stand-in object: a box with a lens and a knob (like a small camera).
    body = material("object body", (0.20, 0.22, 0.25), roughness=0.4)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.5))
    box = bpy.context.active_object
    box.scale = (5, 3, 3)
    add(box, body)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.1, depth=2.2, location=(0.8, -2.6, 1.6), rotation=(math.pi / 2, 0, 0))
    add(bpy.context.active_object, material("lens", (0.08, 0.08, 0.09), roughness=0.3))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=0.5, location=(-1.6, 0.4, 3.25))
    add(bpy.context.active_object, material("knob", (0.75, 0.15, 0.10)))

    # Soft, even light: a big sky light plus one soft lamp.
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.95, 0.95, 0.95, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    bpy.ops.object.light_add(type="AREA", location=(6, -8, 30))
    lamp = bpy.context.active_object
    lamp.data.energy, lamp.data.size = 4500, 20

    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def look(frm, at=(0, 0, 1.4)):
        frm, at = mathutils.Vector(frm), mathutils.Vector(at)
        cam.location = frm
        cam.rotation_euler = (at - frm).to_track_quat("-Z", "Y").to_euler()

    # Example photos from each ring. Turning the lazy Susan by T is the same as the camera
    # going round by -T, so the examples move the camera.
    scene.render.resolution_x, scene.render.resolution_y = 480, 320
    cam.data.lens = 26                              # like a phone's normal lens
    for name, out, up, count, colour in RINGS:
        for turn in EXAMPLE_TURNS:
            a = math.radians(-90 - turn)
            look((out * math.cos(a), out * math.sin(a), up))
            scene.render.filepath = os.path.join(work, f"example-{name}-{turn}.png")
            bpy.ops.render.render(write_still=True)

    # Overview: little camera markers on the three rings, seen from far away.
    for name, out, up, count, colour in RINGS:
        mark = material(f"{name} ring", colour, roughness=0.5)
        for i in range(count):
            a = 2 * math.pi * i / count
            where = mathutils.Vector((out * math.cos(a), out * math.sin(a), up))
            bpy.ops.mesh.primitive_cone_add(radius1=0.55, radius2=0, depth=1.2, location=where, vertices=12)
            cone = bpy.context.active_object
            cone.rotation_euler = (mathutils.Vector((0, 0, 1.4)) - where).to_track_quat("Z", "Y").to_euler()
            add(cone, mark)
            bpy.ops.mesh.primitive_cube_add(size=0.9, location=where - (mathutils.Vector((0, 0, 1.4)) - where).normalized() * 0.6)
            add(bpy.context.active_object, mark)
    scene.render.resolution_x, scene.render.resolution_y = 1100, 860
    cam.data.lens = 30
    look((30, -44, 34), (0, 0, 9))      # aimed above the object, so the rings sit below the caption
    scene.render.filepath = os.path.join(work, "overview.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--" in sys.argv:                 # started by Blender
        build_scene(sys.argv[sys.argv.index("--") + 1])
    else:
        make_pictures()
