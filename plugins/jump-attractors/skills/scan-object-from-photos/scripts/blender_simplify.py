"""
blender_simplify.py
-----------------------------------------------------------------------------
Runs INSIDE Blender (make_low_poly.py starts it; you don't run it yourself).
Blender is used because its "Decimate" tool is very good at making a mesh
lighter while keeping its shape and colours.

Two jobs:
  simplify   <in.ply> <out.ply> <faces> <smooth strength> <smooth passes>
             Cuts the mesh down to about <faces> triangles, then smooths away the
             scan's fine crinkles a little (keeping the volume the same).
  export     <in.ply> <out name> [object name]
             Saves <out name>.glb (for 3D apps and web pages, metres, y up),
             <out name>-mm.stl (for CAD and 3D printing, millimetres, z up) and
             three check pictures <out name>-front-left/-front/-back-right.png.
Both read and write the scan's own axes: inches, y up from the mat, x and z across it.
-----------------------------------------------------------------------------
"""

import math
import sys

import bpy
import mathutils


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.ply_import(filepath=path)
    ob = bpy.context.selected_objects[0]
    bpy.context.view_layer.objects.active = ob
    return ob


def simplify(src, out, faces, strength, passes):
    ob = load(src)
    before = len(ob.data.polygons)
    m = ob.modifiers.new("simplify", "DECIMATE")
    m.decimate_type, m.ratio, m.use_collapse_triangulate = "COLLAPSE", faces / before, True
    bpy.ops.object.modifier_apply(modifier="simplify")
    if passes > 0:
        m = ob.modifiers.new("smooth", "LAPLACIANSMOOTH")
        m.lambda_factor, m.iterations = strength, passes
        m.use_volume_preserve, m.use_normalized = True, True
        bpy.ops.object.modifier_apply(modifier="smooth")
    print(f"simplified {before} -> {len(ob.data.polygons)} triangles")
    bpy.ops.wm.ply_export(filepath=out, export_colors="SRGB", export_normals=False, export_uv=False,
                          ascii_format=False, forward_axis="Y", up_axis="Z")


def export(src, out, name="Scanned object"):
    ob = load(src)
    ob.name = name
    # Scan axes are y up; Blender is z up. Turn a quarter round x, and inches -> metres.
    ob.rotation_euler = (math.radians(90), 0, 0)
    ob.scale = (0.0254,) * 3
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    me = ob.data
    mat = bpy.data.materials.new("scan colours")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    colours = nodes.new("ShaderNodeVertexColor")
    colours.layer_name = me.color_attributes[0].name
    mat.node_tree.links.new(colours.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    bpy.ops.export_scene.gltf(filepath=out + ".glb", export_format="GLB", export_yup=True)
    ob.scale = (1000,) * 3                                  # metres -> millimetres for the STL
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.wm.stl_export(filepath=out + "-mm.stl", forward_axis="Y", up_axis="Z")
    ob.scale = (0.001,) * 3
    bpy.ops.object.transform_apply(scale=True)

    # Three check pictures, plain grey background, scan colours.
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "VERTEX"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.background_type = "VIEWPORT"
    scene.display.shading.background_color = (0.92, 0.93, 0.95)
    scene.render.resolution_x, scene.render.resolution_y = 900, 700
    cam = bpy.data.objects.new("view", bpy.data.cameras.new("view"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    low = mathutils.Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
    high = mathutils.Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
    size = max(high - low)                              # metres
    cam.data.type, cam.data.ortho_scale = "ORTHO", size * 1.35
    cam.data.clip_end = size * 20
    middle = (low + high) / 2
    # Blender -y is the scan's +z (one edge of the mat: the "front" picture looks from that edge).
    for name, direction in [("front-left", (-0.6, -1.0, 0.7)), ("front", (0, -1, 0.15)), ("back-right", (0.8, 1.0, 0.5))]:
        d = mathutils.Vector(direction).normalized()
        cam.location = middle + d * size * 4
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = f"{out}-{name}.png"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "simplify":
        simplify(args[1], args[2], int(args[3]), float(args[4]), int(args[5]))
    elif args[0] == "export":
        export(args[1], args[2], *args[3:4])
