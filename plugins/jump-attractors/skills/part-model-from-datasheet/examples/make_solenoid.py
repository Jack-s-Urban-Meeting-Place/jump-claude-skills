"""
make_solenoid.py
-----------------------------------------------------------------------------
Makes a 3D model (STL, millimetres) of the push solenoid, part #4:
SparkFun ROB-11015 "Solenoid - 5V (Small)" = Zonhen ZHO-0420S-05A4.5.
Built from simple shapes using the maker's drawing (datasheet page 4,
"ZHO-0420S-05A4.5 SPECIFICATION.pdf", version B), then checked against
DigiKey's product photos.

Uses blender_helpers.py (box, rod, join, paint, render_views...): keep a copy next to this script.
Run it with Blender (no window needed), from the project folder:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --python models/make_solenoid.py
Makes:
  models/solenoid-rob-11015-mm.stl           the model at rest (power off), for Fusion (mm)
  models/solenoid-rob-11015-power-on-mm.stl  the same with the plunger pulled in and the tip pushed out
  models/solenoid-rob-11015-views.png  the same four views as the drawing, to compare

Axes in the STL (the "at rest" position, power off):
  +Y  the PUSH end: the thin Ø1.6 rod with the Ø3 tip. Y = 0 is the frame's end face there.
  -Y  the spring end: Ø4 head, Ø7 washer and spring.
  Z   across the two steel side walls; the wall with the two Ø1.5 mounting holes lies on Z = 0.
  X   across the open sides, where you can see the coil. The wires leave the +X side.

Where each number comes from:
  DRAWING   written on the maker's drawing (trust it, ± the tolerance shown)
  SCALED    measured off the drawing's picture with a ruler (good to about ±0.3 mm)
  PHOTO     measured on SparkFun's straight-on product photo, scaled by the 20.5 mm frame
  GUESS     not on the drawing: check against the photos or calipers
-----------------------------------------------------------------------------
"""


import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                                    # blender_helpers.py next to this script,
sys.path.insert(1, os.path.join(HERE, "..", "scripts"))     # or in the skill's scripts/ folder
from blender_helpers import *

# ----- Settings (millimetres) ---------------------------------------------------
# Steel frame: a U bent around the push end, plus a plate across the spring end.
FRAME_ACROSS_WALLS = 12.0   # DRAWING 12 ± 0.2 (Z: outside of one wall to outside of the other)
FRAME_WALL_WIDTH = 11.0     # DRAWING 11 ± 0.2 (X: how wide each side wall is)
FRAME_LENGTH = 20.5         # DRAWING 20.5 (push-end face to the tips of the walls)
TOP_PLATE_DROP = 0.5        # DRAWING 20.5 - 20: the spring-end plate sits this far below the wall tips
STEEL = 1.0                 # SCALED: wall and plate thickness
TOP_PLATE = 1.3             # SCALED: spring-end plate thickness
BEND_RADIUS = 1.0           # SCALED: the U's rounded outside corners at the push end

# Mounting holes, in the Z = 0 wall.
HOLE = 1.5                  # DRAWING 2 × Ø1.5 (a SparkFun buyer measured 1.6; tap or screw M2)
HOLE_NEAR_PUSH_END = 5.0    # DRAWING 5 ± 0.1 from the push-end face
HOLE_SPACING_ALONG = 10.0   # DRAWING 10 ± 0.1 between the holes, along the length
HOLE_SPACING_ACROSS = 6.0   # DRAWING 6 ± 0.1 between the holes, across (they sit diagonally:
                            # the one nearer the spring end is on the wire side)

# Coil inside the frame (shows on the two open sides).
COIL_DIAMETER = 10.0        # SCALED: fills the space between the walls
BOBBIN_FLANGE = 0.8         # SCALED: the plastic flanges at each end of the coil

# Moving parts. They are one piece (head, washer, plunger, push rod, tip) that slides along Y.
# The drawing shows it in TWO places: the cut-away view has it pulled in (power ON: head 4.2 above
# the plate, tip 3.5 out), the side view has it at rest (power OFF: head ~7.3 above the walls, tip
# against the frame). SparkFun's photos agree with the side view at rest.
# The script saves both: solenoid-rob-11015-mm.stl (at rest) and ...-power-on-mm.stl (pushed).
HEAD_DIAMETER = 4.0         # DRAWING Ø4
HEAD_ABOVE_PLATE = 4.2      # DRAWING 4.2, power ON: spring-end plate to the top of the head
HEAD_HEIGHT = 1.3           # SCALED
WASHER_DIAMETER = 7.0       # SCALED (the C-shaped washer in the end view)
WASHER_THICK = 0.9          # SCALED
SPRING_DIAMETER = 5.8       # PHOTO (SparkFun front photo; the drawing looks 5.2)
ROD_DIAMETER = 1.6          # DRAWING Ø1.6, the push rod
ROD_OUT = 3.5               # DRAWING 3.5 ± 0.2, power ON: push-end face to the Ø3 tip
TIP_DIAMETER = 3.0          # DRAWING Ø3
TIP_THICK = 1.4             # DRAWING: what's left of 29.1 = 4.2 + 20 + 3.5 + tip (the side view agrees)
STROKE = 3.5                # DRAWING: at rest the tip sits against the frame, so the push is ROD_OUT.
                            # (SparkFun says "about 4.5 mm" and the part number ends A4.5: the
                            # maker's nominal stroke. Measure the real one if the press is marginal.)

# Wires: two UL1007 26 AWG, black, 50 ± 5 mm to a 2-pin JST PH 2.0 plug (DRAWING).
WIRE_DIAMETER = 1.1         # GUESS: typical outside size of UL1007 26 AWG
WIRE_EXIT_FROM_PUSH_END = 1.8   # SCALED: they leave the +X open side this far from the push end
WIRE_STUB = 8.0             # how much wire to draw (the rest is floppy: leave room for 50 mm)



# ----- The model ----------------------------------------------------------------
def round_push_end_bends(frame):
    """Round only the U's two bends at the push end (a plain round_edges() would round every edge)."""
    W, A = FRAME_WALL_WIDTH, FRAME_ACROSS_WALLS
    bevel = frame.modifiers.new("round", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method = BEND_RADIUS, 4, "WEIGHT"
    bm = bmesh.new()
    bm.from_mesh(frame.data)
    weight = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        a, b = e.verts[0].co, e.verts[1].co
        is_bend = (abs(a.y) < 1e-4 and abs(b.y) < 1e-4 and abs(a.x - b.x) > W - 0.01
                   and (min(a.z, b.z) < 1e-4 or max(a.z, b.z) > A - 1e-4))
        e[weight] = 1.0 if is_bend else 0.0
    bm.to_mesh(frame.data)
    bm.free()
    bpy.context.view_layer.objects.active = frame
    bpy.ops.object.modifier_apply(modifier=bevel.name)


def build(power_on=False):
    W, A, L, S = FRAME_WALL_WIDTH, FRAME_ACROSS_WALLS, FRAME_LENGTH, STEEL
    axis = (0, A / 2)                                # the plunger runs down the middle: (x, z) for rods along Y
    plate_top = -(L - TOP_PLATE_DROP)                # spring-end plate's outer face (Y)

    # U frame: two side walls joined by the push-end plate, the bends rounded.
    frame = paint(box("frame", -W / 2, W / 2, -L, 0, 0, A), "steel")
    join(frame, box("inside", -W / 2 - 1, W / 2 + 1, -L - 1, -S, S, A - S), "DIFFERENCE")
    round_push_end_bends(frame)

    # Spring-end plate between the walls, sitting TOP_PLATE_DROP below their tips.
    join(frame, paint(box("top plate", -W / 2, W / 2, plate_top - TOP_PLATE, plate_top, S, A - S), "steel"))

    # Coil and its bobbin flanges, between the plates.
    coil_y0, coil_y1 = -S, plate_top - TOP_PLATE
    for y0, y1 in [(coil_y0 - BOBBIN_FLANGE, coil_y0), (coil_y1, coil_y1 + BOBBIN_FLANGE)]:
        join(frame, paint(box("bobbin flange", -W / 2 + 0.3, W / 2 - 0.3, y0, y1, S, A - S), "black plastic"))
    join(frame, paint(rod("coil", COIL_DIAMETER, coil_y1, coil_y0, axis="y", at=axis), "copper"))

    # The moving piece, placed for POWER ON (as in the cut-away view), then slid back for rest.
    slide = 0.0 if power_on else -STROKE
    head_top = plate_top - HEAD_ABOVE_PLATE + slide
    washer_top = head_top + HEAD_HEIGHT
    spring_top = washer_top + WASHER_THICK
    join(frame, paint(rod("spring", SPRING_DIAMETER, plate_top + 0.01, spring_top, axis="y", at=axis, vertices=32), "steel"))
    join(frame, paint(rod("washer", WASHER_DIAMETER, spring_top, washer_top, axis="y", at=axis), "steel"))
    join(frame, paint(rod("head", HEAD_DIAMETER, washer_top + 0.01, head_top, axis="y", at=axis), "steel"))

    # Push end: rod and tip (at rest the tip touches the frame).
    tip_start = ROD_OUT + slide
    if tip_start > 0.05:
        join(frame, paint(rod("push rod", ROD_DIAMETER, -0.01, tip_start + 0.01, axis="y", at=axis, vertices=24), "steel"))
    join(frame, paint(rod("tip", TIP_DIAMETER, max(tip_start, -0.01), tip_start + TIP_THICK, axis="y", at=axis), "steel"))

    # Two mounting holes through the Z = 0 wall, diagonal.
    wire_side = +1   # the wires leave +X; the hole nearer the spring end is on that side
    for along, across in [(HOLE_NEAR_PUSH_END, -wire_side), (HOLE_NEAR_PUSH_END + HOLE_SPACING_ALONG, wire_side)]:
        join(frame, rod("hole", HOLE, -1, S + 1, axis="z", at=(across * HOLE_SPACING_ACROSS / 2, -along), vertices=24),
             "DIFFERENCE")

    # Two wires leaving the +X open side near the push end, then running along +Y.
    wy = -WIRE_EXIT_FROM_PUSH_END
    for k in (-1, 1):
        wz = A / 2 + k * WIRE_DIAMETER / 2
        x_out = W / 2 + WIRE_DIAMETER / 2
        join(frame, paint(rod("wire out", WIRE_DIAMETER, W / 2 - 0.95, W / 2 + 0.55, axis="x", at=(wy, wz), vertices=12), "black plastic"))
        join(frame, paint(rod("wire", WIRE_DIAMETER, wy, wy + WIRE_STUB, axis="y", at=(x_out, wz), vertices=12), "black plastic"))

    frame.name = "Solenoid ROB-11015 (ZHO-0420S-05A4.5)"
    return frame


VIEWS = {   # name: (looking FROM this direction, which way is up on screen)
    "open-side": ((1, 0, 0), (0, -1, 0)),          # like the drawing's cut-away view (spring end up)
    "wall-with-holes": ((0, 0, -1), (0, -1, 0)),   # like the drawing's side view
    "spring-end": ((0, -1, 0), (-1, 0, 0)),        # like the drawing's end view (wires down)
    "angle": ((0.9, -0.6, -0.8), (0, -1, 0)),
}


def main():
    start_empty_scene()
    pushed = build(power_on=True)
    export_stl(pushed, os.path.join(HERE, "solenoid-rob-11015-power-on-mm.stl"))
    bpy.data.objects.remove(pushed)
    ob = build(power_on=False)
    export_stl(ob, os.path.join(HERE, "solenoid-rob-11015-mm.stl"))
    print_size("Solenoid made.", ob)
    render_views(VIEWS, middle=(0, -10, 6), ortho_scale=36, distance=80,
                 out_path=os.path.join(HERE, "solenoid-rob-11015-views.png"))


main()
