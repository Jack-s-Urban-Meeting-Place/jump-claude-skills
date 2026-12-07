---
name: part-model-from-datasheet
description: Make an accurate 3D model (STL for Fusion/CAD, plus check pictures) of a bought part such as a solenoid, motor, switch, sensor, connector or module, when the maker offers no CAD file. It reads the dimension drawing in the part's datasheet (including scanned-image PDFs), builds the part from simple shapes with a Blender script whose every size says where it came from, renders the drawing's views, and checks the model against the seller's product photos with a red-outline overlay. It can also pack the models into the jump-attractor-docs 3D viewer and check that parts placed together don't collide. Use it whenever the user wants a 3D model, STL, STEP-like stand-in or "something to design around" for a specific part number or a whole parts list, asks to find a CAD file for a part, asks whether parts will fit in a box or hit each other, or says a part model doesn't match its datasheet or photos.
---

# 3D model of a part from its datasheet and photos

JUMP designs 3D-printed mounts around bought parts (a solenoid, a button, a sensor). Makers rarely
publish CAD, and a model built from a few numbers on a shop page is wrong in the ways that matter
(where the holes are, which end moves, where the wires leave). This skill builds the model from the
maker's **dimension drawing**, then checks it against **real photos** of the part.

The first one made this way: the SparkFun ROB-11015 solenoid (Zonhen ZHO-0420S-05A4.5) for the
Forced Perspective project, where the skill then modelled all 14 bought parts. Its script is
`examples/make_solenoid.py`: copy it as the starting point.

Follow the JUMP house rules (beginner-readable code, a comment at the top of every file, plain
language). They're in `references/house-rules.md` of the `jump-attractor-docs` skill (same plugin),
and in the user's CLAUDE.md if they have one.

## The files in this skill

| File | What it does | Runs in |
|---|---|---|
| `scripts/get_datasheets.py` | Lists every datasheet (name, source, size) to ask once, then downloads them | Python |
| `scripts/pdf_pages.py` | Turns PDF pages into PNGs, so scanned drawings can be read | Python (pypdfium2, opencv-python) |
| `scripts/ruler.py` | Crops part of a picture and adds pixel rulers, for measuring | Python (opencv-python) |
| `scripts/blender_helpers.py` | Shapes (box, rod/cone, lathe, rounded board...), colours, joins, STL export, white check pictures | Blender |
| `examples/make_solenoid.py` | The worked example, built on `blender_helpers.py` | Blender |
| `scripts/compare_to_photo.py` | Lays the model's outline over a straight-on product photo | Python (opencv-python) |
| `scripts/pack_for_viewer.py` | Packs every `*-mm.stl` into `assembly/part-models-data.js` for the 3D viewer | Python (numpy) |
| `scripts/check_fit.py` | Finds the smallest gap between every pair of placed parts; warns about any that touch | Python (numpy, opencv-python) |

The scripts are copied into the project's `models/` folder and run from there.

## Step 0: look for a real CAD file first (5 minutes, no more)

Search the maker's site, the seller (SparkFun, Adafruit, DigiKey, Mouser) and GrabCAD / SnapEDA /
Ultra Librarian / 3D ContentCentral for the exact part number. A maker's STEP file beats anything
below. A stranger's model is only a hint: check it against the drawing like your own. If nothing
turns up, say so and carry on.

## Step 1: get the numbers from the datasheet drawing

1. **Get the PDFs, asking once.** Find every part's datasheet link first and put them in a
   `datasheets.csv` (`bom,name,url`). `python scripts/get_datasheets.py datasheets.csv` lists each file
   with its name, source and size **without downloading**. Show that table, ask once, and after a yes
   run it again with `--download`: it saves `03 SunFounder TS0011 relay module.pdf`... into
   `Datasheets/` (BOM number first). Keep `Datasheets/` in `.gitignore` (makers' copyright; the
   jump-attractor-docs gitignore template has it). If a site blocks the script or the browser pane
   only offers a download, ask the user to download that one by hand. Don't fight the site.
2. **Make pictures of the pages.** The Read tool can't render PDFs on this machine (no pdftoppm),
   and many datasheets are scanned images anyway:
   `python scripts/pdf_pages.py "<datasheet.pdf>" <scratch folder>`
   It needs `pypdfium2` and `opencv-python` (install them with pip if they're missing).
   Look at each page and find the dimension drawing.
3. **Read every written number** and note which view it's in. Then crop each view with a pixel
   ruler (`python scripts/ruler.py page4.png x0 y0 x1 y1 out.png`) to read off things that aren't
   written (thicknesses, small parts). Turn pixels into mm using a written size in the **same view**
   (each view of a drawing can have its own slightly different scale).
4. **Work out the drawing's views.** Chinese and European drawings usually use first-angle
   projection, so a view placed below shows the part seen from above. Match the views by their
   widths (for example, the 12 mm and 11 mm sides) to know which face each one shows.
5. **Watch for moving parts drawn in different positions.** The solenoid drawing showed the
   plunger pulled in on the cut-away view (head 4.2 mm out) and at rest on the side view (head
   ~7.3 mm out). The difference gave the real stroke (3.5 mm, not the 4.5 mm the shop said).
   Check that the sizes add up, for example the overall length = the sum of the parts.
6. **Note things that are "intrinsic" (the same in a mirror)** to place features without mirror
   mistakes: for example, "the hole nearer the spring end is on the wire side".

## Step 2: build it in Blender from simple shapes

Copy `scripts/blender_helpers.py` and `examples/make_solenoid.py` into the project's `models/` folder,
rename the example `make_<part>.py` and change it. The helpers give you `box`, `rod` (cylinders and cones
along any axis), `lathe` (round parts from an outline), `tapered_box`, `rounded_board`, `round_edges`,
`paint`, `join` (add or cut), `merge`, `export_stl`, `print_size` and `render_views`. Improve a helper in
the skill rather than copying a changed one into one script. Keep the example's layout:

- **A settings block at the top, in mm, with every size tagged by where it came from:**
  `DRAWING` (written on the drawing, give the tolerance), `SCALED` (measured off the drawing's
  picture, about ±0.3 mm), `PHOTO` (measured on a photo), `GUESS` (nothing to go on: say what to
  measure). This is what tells the user which sizes to trust when designing a tight fit.
- **Axes that make sense for designing around it**, written in the header: for example, the
  moving end along +Y, the mounting face on Z = 0, centred on X = 0.
- Boxes and cylinders joined with EXACT booleans (`join`). The helpers bake each shape's size and
  position into its mesh, so the STL lands exactly where the numbers say.
- **Paint each piece** (`paint(piece, "black plastic")`, `"steel"`, `"brass"`, `"green board"`... or any
  (r, g, b)) *before* joining it: the check pictures then show plastic, metal and board apart.
- **One STL per position of a moving part** (at rest, and pushed or pulled), so the user can check
  clearances in both.
- Leave out what doesn't affect fitting (hidden insides), but keep what does: holes, bosses,
  where the wires leave, the plug if it has to fit through something.
- Render the **same views as the drawing**, straight on (orthographic), plus one angled view, with
  `render_views(VIEWS, middle, ortho_scale, out_path)`: one tiled `<part>-views.png` on a true white
  background. Each view is "look from" and "up on screen" vectors (see the example).

Run it headless:
`"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --python <script>.py`
(Mac: `/Applications/Blender.app/Contents/MacOS/Blender -b --python <script>.py`; other Blender
versions work if their folder name matches)
and check the printed size against the drawing's overall sizes.

## Step 3: check it against product photos

1. **Find photos of the same part number.** Seller pages often have several angles.
   - SparkFun pages list their photos in the HTML: in the browser pane, collect the `img` URLs
     that contain `/catalog/product/` and the part number, then download the full-size ones
     (drop the `?...` sizing part of the address) with curl into a scratch folder.
   - DigiKey has 360° photo sets but sits behind a Cloudflare bot check that the browser pane
     can't pass, and you must not try to get around it. Ask the user to clear it in the pane if
     those photos are really needed; otherwise use another seller's photos.
2. **Straight-on photos:** measure them with `ruler.py`, scaled by a known size (the frame's
   length). Then overlay the model:
   `python scripts/compare_to_photo.py <photo> <render tile> "<photo box>" "<render box>" out.png`
   Both boxes are the same feature (for example the frame's outline) in each picture. Red lines
   that follow the photo's edges mean the model is right. Fix and rerun until they do, and change
   each corrected size's tag to `PHOTO`.
3. **Angled photos** can't be overlaid simply, but they answer yes/no questions: which wall has the
   holes, whether there are holes on both sides, which end the wires leave, the shape of the coil
   or case, the plug type.
4. **Photogrammetry (COLMAP) from a 360° photo set** is possible but rarely worth it for a small
   part: the drawing plus two or three good photos is usually enough. Try it only if the part has
   no drawing.

## Step 4: hand it over

- Put the STL(s), the script and the views picture in the project's `models/` folder. Seller
  photos and overlays stay in a scratch folder: they're the seller's pictures, not JUMP's.
- Tell the user, in plain words:
  - where each number came from;
  - which sizes are still guesses, and what to caliper;
  - the STL's axes and units (mm);
  - anything the drawing and the shop disagree on (like the stroke).
- Record the part's facts and sources in the project's AGENTS.md (and History), and the files in its
  file map.
- **If the project has a jump-attractor-docs 3D viewer** (or the parts go in one box or mount), put the
  models in it and check the fit: copy `scripts/pack_for_viewer.py` and `scripts/check_fit.py` into
  `models/`, run `python models/pack_for_viewer.py`, place each part in `assembly/part-layout.js`, then
  `python models/check_fit.py`. The details are in that skill's "Using real part models in the viewer".
  Report the tightest gap and anything that touches.

## Lessons from the first part

- A model built from the shop's three box sizes got the part's whole layout wrong: the holes were on
  the wrong face, the wrong end moved, and the frame shape was different. Always find the drawing.
- Datasheets from small makers are often scanned images inside a PDF: render them, don't try to
  extract text.
- A drawing can show a moving part in a different position in each view. Compare views before
  trusting one number.
- The straight-on product photo matched the drawing-based model within about 0.3 mm. It caught one
  size the drawing got wrong (spring Ø5.8, not 5.2).

## Lessons from doing a whole parts list at once (Forced Perspective, 13 parts)

- **Ask once, then download** all the datasheets (now `scripts/get_datasheets.py`, Step 1).
- **Sites that block automatic downloads:** DigiKey product pages (Cloudflare; but its file server
  `mm.digikey.com` works), switchcraft.com and e-switch.com product pages (bot checks), hammfg.com and
  Same Sky product pages (403), Arduino store (Cloudflare; docs.arduino.cc works). Don't fight them.
  datasheet.octopart.com often mirrors a blocked maker's drawing.
- **Shop listings disagree with drawings** surprisingly often (IoT relay 170 vs 158.9 mm, arcade
  button height and nut). Trust the drawing, check with a photo, and tell the user which you used.
- **Some maker drawings are sketches, not to scale** (CUI wall adapters): only the written numbers
  count, and every view has its own px/mm.
- **Small sellers' boards often have no drawing** (relay modules): a straight-down photo in their own
  PDF, scaled by the board's stated size, gives hole positions good enough to plan with; tell the user
  to caliper before printing.
- **Panel parts:** put the panel's outside face at Z = 0 facing +Z, give the panel hole (and flats or
  anti-turn pegs) and the panel-thickness range. Snap-in lights may only fit thin panels.
- Several parts can be built in parallel by helpers, one group each, each writing only its own
  `make_<part>.py`, STLs and views picture; the main session does the docs.
- Workbench renders a grey background unless `scene.view_settings.view_transform = "Standard"`
  (`render_views` does this); per-piece colours help blades, outlets and terminals show up.
- **Screw-terminal blocks:** model the body plus a thin barrier between each pair of terminals and a
  screw head in each gap (each sunk about 0.1 mm into the body: shapes that only touch can make the join
  fail silently), not one solid box: a solid box buries the screw heads, so nobody can see where
  the wires land (PLAY Button's DC-DC converter).
- **Part files for the Part Explorer:** a finished datasheet model can also get a hand-written
  model-from-mesh part file (same numbers, same tags), so people can check and change its sizes in the
  Part Explorer. Not for hollow enclosures or lathe-turned parts (see model-from-mesh).
- **Every placed part counts in the fit check**, not just the ones in the box: in Forced Perspective it
  caught power relay A's plug-in cord hitting relay B on the table beside the box.
- **Pack only what the viewer places.** A 40,000-triangle scan sitting in `models/` doubled
  `part-models-data.js` to 1.9 MB; `pack_for_viewer.py` now packs only the models `part-layout.js` names.
- **Check the fit with the real models.** In Forced Perspective the fit check found a 52 mm button
  switch going through the Arduino and both boards hitting the box's lid-screw posts. Box sizes alone
  would have missed both. Keep positions in `part-layout.js` only, so the viewer and the check agree.
