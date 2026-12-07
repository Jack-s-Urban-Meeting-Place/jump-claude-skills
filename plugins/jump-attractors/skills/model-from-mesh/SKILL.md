---
name: model-from-mesh
description: Rebuild a lumpy 3D mesh (a photo scan, a phone LiDAR scan from Polycam or Scaniverse, a downloaded STL/PLY) as a clean CAD-style part made of simple shapes, with truly flat faces, rounded edges (fillets), cylinders, knobs and round holes, saved as an editable part file where every size is a named number tagged with where it came from (SCAN, CALIPER, DRAWING, SCALED, PHOTO, GUESS). Part files can also be written by hand from a datasheet model's numbers. Includes the Part Explorer page, where people click a shape in 3D and type caliper readings, then save. Use it whenever the user wants a scan or mesh turned into clean geometry, "primitives", boxes and cylinders, flat faces and fillets, wants to fix a scanned model's sizes to caliper measurements, wants the Part Explorer, or wants to edit a part's dimensions by clicking it.
---

# A clean model from a mesh, and the Part Explorer

Scans are lumpy: good for seeing where things are, bad for designing a tight fit around. This skill
rebuilds a mesh the way a person would model it in CAD, from **boxes with flat faces and rounded edges,
cylinders and round holes**, and writes it as a **part file** that people can read and change. The
**Part Explorer** page then lets anyone click a shape and type what their calipers say.

It started as step 6 of `scan-object-from-photos` (which hands over to this skill), and works on any
mesh. Follow the JUMP house rules (`references/house-rules.md` of `jump-attractor-docs`).

## The part file

`models/<name>-primitives.json` is **the one place a part's sizes live**. Millimetres, Z up, the bottom
on Z = 0, centred on X = Y = 0 (like the part models). One shape per line:

```json
{"id": "box 1", "type": "box", "name": "body", "centre": [0, 0, 18], "size": [32.2, 18.0, 35.9],
 "fillets": {"+X+Z": 2.0, "-X-Y": 3.2}, "tags": {"size": ["SCAN", "CALIPER", "SCAN"], "centre": "SCAN", "fillets": "SCAN"}}
{"id": "cylinder 1", "type": "cylinder", "name": "pin", "axis": "y", "direction": -1, "base": [0.5, -4.1, 10.9],
 "diameter": 6.35, "length": 19.05, "attached": true, "tags": {"diameter": "CALIPER", "length": "CALIPER", "base": "GUESS"}}
{"id": "hole 1", "type": "hole", ...same as a cylinder, but cut out}
```

- A **box** has its middle and size; `fillets` names each rounded edge by its two faces (`"+X+Z"` = the
  top edge on the +X side) with its radius.
- A **cylinder** or **hole** has a `base` (the end that touches the part, which stays put when the length
  changes), an `axis` and `direction` it points along, a diameter and a length. An attached cylinder is
  sunk 1 mm into what it stands on when built, so they join.
- `sticks_out` on a box (`"-y"`) says it was found sticking out of the part: turning it into a cylinder
  in the Explorer points it that way, starting at the face.
- **Tags** say where each number came from: `SCAN` (the photo scan, about 1 mm), `CALIPER` (measured on
  the real part), `DRAWING` (written on the maker's drawing), `SCALED` (measured off the drawing's
  picture, about 0.3 mm), `PHOTO` (measured on a product photo), `GUESS`. The last four are the
  part-model-from-datasheet tags. Change the tag whenever you change a number. The Explorer shows any
  other tag as it is.
- `to_blender` records how the file's millimetres line up with the scan (for the comparison and the
  Explorer's faint scan).

## Steps

1. **Fit:** `python <skill>/scripts/fit_primitives.py <mesh.ply> --name <part> --output models`
   (a photo scan's low-poly `.ply` in inches, y up; other meshes: convert to that first). For a photo
   scan, use the `.ply` that the scan skill's `make_low_poly.py` writes: the tested numbers came from it,
   and an older, differently exported model of the same camera fitted much worse (42% within 1 mm, not 63%). It squares the
   mesh up, finds flat faces, stepped cylinders and real holes, fills the shape with as few boxes as it
   can (every box face on a measured wall), takes a second look at anything **sticking out** (a knob, a
   pin, a lever: a cylinder if it's round enough, else a box) and measures each outside edge's fillet.
   Writes `models/<part>-primitives.json` and `-report.txt`.
2. **Build:** `python <skill>/scripts/update_parts.py models` builds every part file in Blender
   (`build_part.py`: `<part>-primitives-mm.stl` + `-views.png`) and packs them, with their scans, into
   `assembly/part-primitives-data.js` for the Part Explorer. It needs `blender_helpers.py` from
   `part-model-from-datasheet` (found automatically when the skills are installed together).
3. **Check:** `python <skill>/scripts/compare_to_scan.py <mesh.ply> models/<part>-primitives-mm.stl`
   prints how much of the scan the model covers and how much of the model is made up (within 1 mm and
   3 mm) and draws `<part>-primitives-vs-scan.png` (green within 1 mm, yellow to 3 mm, red beyond).
   **Look at it, and at the views picture.**
4. **Improve**, in the Part Explorer or the part file: put in caliper and datasheet sizes, turn lumps
   into clean pins and knobs, delete what isn't part of it (a strap, a cable), add holes the scan
   couldn't see, remove fillet guesses that are only noise. Then step 2 again.
5. **Hand it over:** the STL, the part file and both pictures; say which sizes came from where and what
   is still a guess. The STL is an ordinary part model for jump-attractor-docs' viewer (`part-layout.js`).

## Part files without a scan (from a datasheet model)

A part modelled from its datasheet (part-model-from-datasheet: a `make_<part>.py` Blender script) can
have a part file too, so its sizes can be checked and changed in the Part Explorer like a scanned part.
Write it **by hand** (a short `models/make_part_files.py` that writes the JSON) from the numbers in the
`make_<part>.py` settings block, keeping each number's tag (`DRAWING`, `SCALED`, `PHOTO`, `GUESS`). Leave
out `scan` and `to_blender`: there's nothing to compare with, and the Explorer hides its scan option.
Keep the part file's axes the same as the STL's (say them in `"axes"`), and give every shape a plain
name ("case", "M4 threaded hole"). The PLAY Button project did this for an electromagnet, a DC-DC
converter and a TO-220 MOSFET (its `models/make_part_files.py`; JUMP shared drive, `MAKE REQUESTS\PLAY
Button`). Once written, **the part file is where those sizes live**: running the writer again throws
away caliper readings saved from the Explorer, so say so at the top of it.

What the format can't hold yet, so those parts stay datasheet models (their `make_<part>.py` and STL):

- **hollow boxes**: an enclosure with walls and a lid (a box is always solid);
- **lathe-turned shapes**: anything with a curved outline spun round, like an in-line fuse holder
  (only straight cylinders and steps).

Modelling tips that came out of it:

- **Screw-terminal blocks:** model the body, then a thin barrier box between each pair of terminals,
  and a short cylinder for each screw head in the gap. One solid box for the whole block buries the
  screw heads, and then nobody can see or check where the wires go.
- **Overlap shapes that touch by about 0.1 mm** (a barrier sitting on a body, a block on a board).
  Shapes that only touch can make Blender's join fail silently: a 17-barrier terminal block in Forced
  Perspective came out 0 mm tall, screw heads only, until its barriers sank 0.1 mm into the body. Keep
  fillets under half the thinnest side too (1.5 mm, not 1.6 mm, on a 1.6 mm board).
  `build_part.py` now warns when the built part's size doesn't match what its shapes add up to.
- **Colours:** a part file's `"colour"` is one of `blender_helpers.COLOURS`: black, grey, white, red,
  green, blue, yellow or orange plastic, steel, aluminium, brass, copper, green board, blue board. An
  unknown name builds in grey with a warning.
- Put the shapes in the order someone would look for them: main body first, then what's attached to
  it, holes last.

## The Part Explorer

`assets/part-explorer.html` and `part-explorer.js` (copy into the project's `assembly/`, beside the 3D
viewer, and fill in `{{PROJECT_NAME}}` and the credit; the viewer's nav has a commented `Part Explorer`
link to turn on). It shows each part's shapes in 3D with the scan faintly behind (no scan option for parts written
from a datasheet). People can:

- click a shape (or pick it from the list) and type its sizes, in inches or millimetres; the model
  changes as they type, and the size is tagged CALIPER (they can choose DRAWING or GUESS);
- choose which side of a box stays put while it grows; set where a cylinder's base is and which way
  it points;
- turn a box into a cylinder or a hole and back (a lump that sticks out becomes a pin in one click);
- add or delete shapes; undo;
- **Save**: in Edge or Chrome it writes the part file straight into the project's `models` folder (the
  browser asks once which folder; "Load the latest from the folder" reads it back). Other browsers
  download the file to put in `models/` by hand. Then run `update_parts.py models` (or ask Claude) to
  rebuild the STL and the page.

Test it with screenshots (`?part=<name>&select=<shape id>&units=mm`). To click through it with the
browser pane, serve the project folder (`python -m http.server` in the background, stop it after);
`window.PartExplorer.text()` returns the part file as it would be saved. The pane can't use the folder
save; say that Save wasn't tried with a real folder unless the user tries it.

## How well it works (tested 2026-12-04)

- **Known test part** (80 x 50 x 25 mm block, 4 mm fillets, 30 mm boss, 10 mm hole; turned 20 degrees,
  scan-like noise): one box 79.9 x 50.0 x 25.0 mm, fillets 3.8-4.3 mm, boss 30.0 mm, hole 10.2 mm;
  100% of the scan within 1 mm.
- **Camera in its cage** (Forced Perspective photo scan): 82 boxes, a stepped lens, fillets; 63% within 1 mm.
- **Camera quick release** (Laser Cube, from three 4K videos; black and small in the frame): the body as
  one 32 x 18 x 36 mm box plus four sticking-out pieces; 86% within 1 mm. In the Part Explorer the front
  lump became a 0.25 in x 0.75 in pin in four edits, saved, and rebuilt into a clean STL.

## Ideas not done yet

Slanted (non-axis) flat faces; cylinders that aren't along x, y or z; fillets on the joined model rather
than box by box (and drawn in the Explorer); finding holes in the full-detail scan instead of the
light one; snapping sizes to a datasheet's numbers automatically; dragging shapes in the Explorer.

## The files

| File | What it does |
|---|---|
| `scripts/fit_primitives.py` | Mesh -> part file (flat faces, cylinders, holes, things sticking out, fillets) |
| `scripts/build_part.py` | Part file -> STL + views picture (runs in Blender) |
| `scripts/update_parts.py` | Builds every part file and packs them for the Part Explorer |
| `scripts/compare_to_scan.py` | How close a built part is to its scan, with a coloured picture |
| `scripts/mesh_tools.py` | Reading/writing PLY and STL, nearest-point search, surface sampling |
| `assets/part-explorer.html`, `part-explorer.js` | The Part Explorer page (copy into `assembly/`) |
