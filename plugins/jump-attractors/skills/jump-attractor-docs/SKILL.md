---
name: jump-attractor-docs
description: Build or update the full JUMP documentation package for a hardware/interactive-exhibit project ("JUMP Attractors"), the style first made for the PLAY Button. The package: a plain-language README with a download button and build steps, AGENTS.md hand-off notes with history, a numbered BOM with DigiKey part numbers and a cart-upload CSV, a numbered SVG wiring diagram, an exact hole-by-hole breadboard layout with an interactive step-by-step build page, an interactive 3D assembly viewer that matches the breadboard hole for hole (hover for part names and part numbers, pull-apart slider, x-ray), built from simple shapes or straight from the project's CAD/STEP assembly, a Location button with a 3D map of the JUMP campus pinning where the exhibit is, and a top-level index.html that opens the viewer. Use this whenever the user wants to document, spec out, plan the parts for, make a BOM or wiring diagram for, make a 3D assembly of (including from a .step/.stp CAD file), or show where on campus is an exhibit, installation, Arduino/microcontroller build, sensor retrofit or other physical JUMP project, or says "do the PLAY Button style docs", "make the documentation package", or "set this up like the PLAY Button", even if they only ask for one piece of it.
---

# JUMP Attractor documentation package

JUMP (Jack's Urban Meeting Place) calls its interactive exhibits **JUMP Attractors**. Each one gets
the same documentation package, so anyone on the team (artists, kids' program staff, facilities, a
future AI assistant) can understand, buy parts for, build, and repair it.

The known-good example is the PLAY Button project. The templates in `assets/` are taken straight from
it, so they show the finished style (its 3D model, parts list and breadboard are left in as worked
examples to replace). JUMP staff can also open the whole project on the shared drive, in the
`MAKE REQUESTS\PLAY Button` folder: double-click its `index.html`. When in doubt about style or detail,
match those files.

**Read `references/house-rules.md` first and follow it.** These are JUMP's rules for every project:
MIT license, beginner-readable code with a header comment in every file, plain language, AGENTS.md +
one-line CLAUDE.md, footer credit line, JUMP logo on every page, download button in the README,
GitHub org and privacy checks, commit or push only when asked. If the user's own CLAUDE.md already has
the same rules, follow theirs where they differ.

## The package

```
<Project>/
├── index.html              opens the 3D viewer: the team's front door (internal, not on GitHub)
├── assembly/               3D viewer (internal, not on GitHub)
│   ├── index.html          page layout, header links, footer credit
│   ├── parts-data.js       names, BOM numbers, DigiKey numbers, "what it does", "where it is"
│   ├── models.js           every part built from simple shapes, in inches (or from a CAD file: see below)
│   ├── step-converter.html, step-converter.js, step-model-data.js   only when there's a CAD file
│   ├── part-models.js      places real part models in the scene (copy as-is; does nothing without the next two)
│   ├── part-layout.js      where each real part model goes; the fit check reads it too
│   ├── part-models-data.js the real part models, packed by models/pack_for_viewer.py; never edit by hand
│   ├── viewer.js           mouse controls, hover, parts list, explode, x-ray (copy as-is)
│   ├── docs.js             header buttons show the diagram, BOM, README and code in the main area (copy as-is)
│   ├── update_docs.py      packs README.md, BOM.md and the code into docs-data.js (set CODE_FOLDER)
│   ├── update-docs.bat     double-click version of update_docs.py
│   ├── docs-data.js        made by update_docs.py; never edit by hand
│   ├── campus.js           the "Location" page: 3D map of the JUMP campus with the exhibit's pin (copy as-is)
│   ├── campus-data.js      the campus block from OpenStreetMap (copy as-is; made by make_campus_data.py)
│   ├── make_campus_data.py refreshes campus-data.js (only needed to fix or update the map)
│   └── campus_lidar.py     measures heights, roofs and trees from the USGS lidar scan (used by make_campus_data.py --lidar)
├── models/                 only when parts have real models (part-model-from-datasheet skill):
│                           make_<part>.py, <part>-mm.stl, <part>-views.png, pack_for_viewer.py, check_fit.py
├── images/
│   ├── wiring-diagram.svg  hand-written SVG with numbered badges matching the BOM
│   ├── breadboard-layout.svg       exact hole-by-hole layout + build order (generated, never hand-edit)
│   ├── make_breadboard_diagram.py  makes the layout from its LAYOUT section; also refreshes docs-data.js
│   ├── wiring-steps.svg            no breadboard: the box, every part and wire tagged with its build step
│   ├── make_wiring_steps.py        makes it (and assembly/wiring-data.js) from one wire list
│   ├── download-button.svg
│   └── JUMP_Logo_Alt_White.png   top-right logo on every HTML page (from assets/)
├── <code folders>          e.g. an Arduino sketch folder with settings.h
├── BOM.md                  numbered shopping list, DigiKey first
├── bom-digikey.csv         complete list in DigiKey cart-upload format
├── bom-digikey-orderN.csv  one per follow-up order, when earlier orders were already placed
├── README.md               what it is, To install, parts summary, wiring, build steps, tuning, troubleshooting
├── AGENTS.md               hand-off notes + History table
├── CLAUDE.md               one line pointing at AGENTS.md
├── LICENSE                 MIT, "Copyright (c) <year> Jack's Urban Meeting Place (JUMP)"
└── .gitignore              keeps site photos, sketches, assembly/ and index.html off GitHub
```

**GitHub vs. internal:** only the code and docs go to GitHub. `assembly/` and the top-level
`index.html` are internal team resources on the shared drive. Site photos and whiteboard sketches are
private. Start from `assets/gitignore.txt`. The README should say the 3D viewer is internal and how to
open it, rather than linking into `assembly/` (that link would be broken on GitHub).

## The one idea that ties it together: BOM numbers

Every part gets a number in BOM.md, and **that same number appears everywhere**: as a black badge on the
wiring diagram, as a floating badge and tooltip in the 3D viewer, in the CSV's "Customer Reference"
column, and in README build steps ("Mount the electromagnet (#1)"). This is what lets someone holding
a part, a diagram, or a screen find the same thing in the others.

- `1`, `2`, ... for DigiKey parts. Keep a part's number stable when its supplier part changes:
  swap the row's contents instead of renumbering, because renumbering ripples through every file.
- `H1`, `H2`, ... for hardware-store items (spacers, brackets, tape, lever connectors, heavier wire).
- `N` (or a short letter) for things already on hand, such as the microcontroller.
- Existing parts of the exhibit get no number; they're shown in grey as "existing, don't change".

## Workflow

Work in this order. Each step feeds the next, and the user often changes the design midway (that's normal:
update every affected file, not just the one being discussed).

1. **Understand the exhibit.** Read any site photos and sketches, and ask for measurements that the 3D
   model and parts depend on (diameters, depths, panel thickness, mounting). Note which numbers are
   *measured* and which are *estimated from photos*; that distinction is carried into the docs and the
   viewer.
2. **Design and code.** Keep code beginner-readable, with all tunables in one settings file marked
   `<-- TUNE`. Compile it to check (see `references/verification.md`).
3. **BOM + CSV.** See `references/bom.md` for DigiKey lookup tips, table layout, cost totals, follow-up
   orders, and the "Things to know before ordering" section.
4. **Wiring diagram.** See `references/wiring-diagram.md`. Render it to PNG and look at it before showing
   the user; overlapping labels are the most common problem.
5. **Step-by-step build.** Every project gets one, whatever it's built on:
   - on a **breadboard**: the breadboard layout + step-by-step page, see "The breadboard trio";
   - on anything else (a **screw-terminal board**, perfboard, relay modules, panel jacks): the wiring
     steps page, see "Wiring steps (no breadboard)"
6. **3D viewer**, with its breadboard matching the layout hole for hole. See "Building the 3D viewer" below
   (and "Building the 3D viewer from a CAD file" when there's a STEP file). If the bought parts have
   real models (or a mount will be designed around them), use them and run the fit check: see
   "Using real part models in the viewer".
   Ask where the exhibit is (building, floor, which wall or room) and set its pin: see "The Location page".
7. **Top-level index.html, README, AGENTS.md, LICENSE, .gitignore.** Use the templates in `assets/`.
   Also copy `assets/claude-settings.json` to the project's `.claude/settings.json`, so anyone who opens
   the project in Claude Code gets the JUMP skills (see "Every project gets the JUMP skills").
8. **Verify, then report** what was checked and what wasn't (e.g. "hover not tried with a real mouse").

## The breadboard trio (always, whenever the build uses a breadboard)

These three always ship together and always agree with each other and with the code's pin settings.
Whenever any of them, the pin numbers, or the parts change, update all three in the same piece of work.

1. **Exact breadboard layout** (`images/breadboard-layout.svg`), generated by
   `images/make_breadboard_diagram.py` (copy from `assets/images/`, then edit its LAYOUT section).
   It shows every hole used: the microcontroller's pins named in place, each resistor, diode, MOSFET and
   jumper in its actual holes, every wire leaving the board labeled with where it goes, BOM badges, and a
   numbered "Build it in this order" list. First **draw the board as a true top view and check it
   against the maker's datasheet photo**: a BB400 with row 1 on the left has column J at the top and A
   at the bottom; its rail holes sit half a row along (spots like `top-:11.5`; none beside rows 6, 12,
   18, 24, 30); and each strip has its own polarity (beside J: - outer, + inner; beside A: - inner,
   + outer). Then **check which side each of the microcontroller's pin rows is on, against its
   datasheet pinout seen from above** (Nano, USB end at row 1: D12...TX1 in column g, D13/A0-A7/5V in
   column c; Arduino A000005, page 9). A mirrored board makes a right layout look wrong, and the other
   way round. Before laying it out, **pick the microcontroller pins for the
   most compact layout** (pins beside the free rows, resistors reaching straight from a pin row into a
   part's row, series/pull-down resistors for off-board parts kept at those parts, supply into the rails
   nearest the high-current parts). Count the jumpers, aim for the fewest and shortest, and tell the user
   the before/after. Add a "Check: row X column Y must be pin Z" step to catch a mirrored board.
2. **Step-by-step build page.** The generator tags every part with its build step and name; the viewer's
   **Breadboard** page then gives hover tooltips on every part and ◀ Back / Next ▶ buttons (and ← → keys)
   that place the parts one step at a time from an empty board, highlighting the current step on the board
   and in the list. Give every new part a step number and a plain-language name. `update_docs.py` packs the
   SVG into the viewer (`INTERACTIVE_SVGS`); the generator runs it automatically.
3. **Matching 3D breadboard.** In `models.js`, build the box contents with the breadboard helpers from the
   template (`bbHole`, `axialPart`, `jumper`, `fromBoard`, `breadboardTexture`) using the **same hole names**
   as the generator, so each part sits in exactly the same holes in 3D. Outside wires leave from their
   exact holes and run along the board's edge (not over it). Keep the **Breadboard (from above)** camera
   button so anyone can compare the 3D board with the 2D layout.

Verify all three: render the layout PNG; screenshot the Breadboard page at step 0, a middle step and a late
step (`?doc=breadboard&step=4`); screenshot the 3D board from above (`?view=breadboard-top&labels=0`) and
check it against the layout row by row. Say that hover tooltips weren't tried with a real mouse.
Details and planning rules: `references/wiring-diagram.md`.

## Wiring steps (no breadboard)

For builds on a screw-terminal board, perfboard, relay modules and panel parts (first done for
Forced Perspective's control box). The same idea as the breadboard trio, and the same three always agree:

1. **One wire list:** `images/make_wiring_steps.py` (copy from `assets/images/`). Fill in its settings:
   - `TITLE`, `VIEW` ("top" for a box on a table, "front" for one on a wall) and `ENCLOSURE`;
   - `TERMINALS`: each screw and lug, in its part model's own millimetres, with terminal names taken from
     the boards' pin tables (the datasheet's J-numbers, the silk-screen labels);
   - `STEPS`: the build in order, each step mounting parts and/or adding wires named
     `"<part label>/<terminal>"`. Chains (one wire joining several lugs) are allowed.

   It needs the parts placed in `assembly/part-layout.js` with real models (see "Using real part models"
   below). Simple-shape parts don't have terminal spots: give those parts a model first.
2. **The Wiring steps page:** in `assembly/index.html` use the `Wiring steps` nav link instead of
   `Breadboard`, and in `update_docs.py` put `("steps", "images/wiring-steps.svg")` in
   `INTERACTIVE_SVGS`. `docs.js` gives any such drawing the ◀ Back / Next ▶ page with hover names; the
   title and step-0 sentence come from the drawing (`data-title`, `data-step0`).
3. **The matching 3D wires:** the script also writes `assembly/wiring-data.js`; uncomment its `<script>`
   line in `index.html`, and `models.js`'s `defineWires()` draws every wire from it. Positions come
   only from `part-layout.js` (use `placed(label)` in `models.js` for anything else that must follow a part).
4. **The wire cut list:** the script prints a Markdown table (step, colour, from → to, inches to cut)
   and the total per colour; paste it into the README's build steps. Each step's text on the page ends
   with "cut N in" too. A length is the wire's path in the pulled-apart 3D view (lid wires: with the lid
   flipped forward), +10% for bends, +1 in for stripping, rounded up. Keep `EXPLODE` in the script the
   same as `EXPLODE` in `models.js`.

How the drawing reads: the box with its lid off and, when parts sit in the lid (`GROUP_LEAVES` "in"),
below it **the lid flipped forward**, inside up, as people hold it while wiring. Wires run in **square
routes on their own lanes** (along each wall, across the gap to the lid, between boards), so they never
sit on top of each other (`LANE_START`, `LANE_GAP`). Pressing Next makes the current step glow and
**fades finished steps** (`docs.js` marks them `done`; the drawing's CSS fades `.bb-part.done`).

Rules: **give every ground a place to land** (a lever connector, `JUNCTION` in the script, with an
opening per ground wire, beats twisting them together); **tag terminal spots that are guesses**
(GUESS in a comment, and say so in the report); run the script again after any wire or part change.
Verify: screenshot `?doc=steps&step=0`, a middle step and the last step, plus a 3D view of the box, and
check the wires land on the right terminals.

## Building the 3D viewer

Copy `assets/assembly/viewer.js`, `docs.js`, `update-docs.bat`, `campus.js` and `campus-data.js` unchanged, copy `update_docs.py` and
set its `CODE_FOLDER` (and `CODE_FIRST`, the settings file), then fill in templates:

- `assets/assembly/index.html`: replace the `{{...}}` placeholders (project name, subtitle, the header
  links to the wiring diagram, BOM, README and settings file, credit line, view buttons).
- `assets/assembly/parts-data.js`: one entry per part. Every BOM row that is physically installed gets
  an entry, spares and optional parts get `modeled: false`, and existing exhibit parts use
  `group: "existing"`. "what" says what it does and why; "where" says where to find it in the real thing.
- `assets/assembly/models.js`: a skeleton with all the helpers (materials, see-through materials,
  cylinders along any axis, polar positions, ring shapes, wires that stretch with the explode slider)
  and the breadboard helpers, with the PLAY Button's breadboard as a worked example to replace.
  Write one small `buildX(group)` function per area of the exhibit.

Conventions that make the viewer work well:

- **Units are inches**; the wall (or floor) is z = 0 and +z points toward the visitor. Put every size in
  a `SIZE` object at the top, each commented MEASURED or approx, so the next person can correct it.
- **New parts at real datasheet size**, existing parts at measured or estimated size.
- Tag every mesh with `userData.partId` (`addMesh` does this). The viewer finds parts by these ids.
- Use **see-through materials (opacity under 0.6)** for shells, faces and enclosures. The viewer lets
  hovers pass through them to the parts behind, so a visitor-facing panel never blocks inspection.
- **Explode groups**: each layer (frame, dish/chassis, electronics box, box contents, face) is its own
  group with an offset in `EXPLODE`, so the "Pull apart" slider separates layers along z.
- **Wires** are defined as lists of `[group, x, y, z]` points and rebuilt when the slider moves, so they
  stay attached to both ends. Add a heat-shrink sleeve with `shrinkAt`.
- Keep high-current paths visually distinct (thicker wires) and never route them through a breadboard.
- In `viewer.js`, adjust `VIEWS` (camera positions for Front/Angle/Side) to the exhibit's size and set
  `XRAY_PARTS` to the ids of the shells and panels that should fade in x-ray mode. View buttons can name
  any part id (e.g. `data-view="box"`) to fly to it, and such views switch x-ray on automatically.
- The page footer carries the MIT line and the credit `Built with Claude Code <version> (model: <model>)`.
- **Every HTML page shows the JUMP logo in the top-right corner of its header, linked to
  https://jumpboise.org/** (opens in a new tab, `title="Jack's Urban Meeting Place (JUMP)"`). Copy
  `assets/JUMP_Logo_Alt_White.png` into the project's `images/` folder. The logo is white on clear, so it
  must sit on a dark or colored header bar (the templates use the JUMP green `#1f8a4c`), never on white.
  Both page templates already include it; keep it when adapting them.
- **Document view:** the header buttons (3D model, Wiring diagram, Breadboard, Parts list (BOM), Build guide, Code,
  and Location, which shows the campus map described below)
  swap the main area between the 3D model and nicely rendered documents: Markdown via marked, code with
  highlight.js colors and one tab per file, BOM numbers drawn as the same black badges, the SVG diagram
  shown live. A page opened from disk can't read other files, so the text comes from `docs-data.js`.
  **Run `python assembly/update_docs.py` every time you change README.md, BOM.md or any code file**, or
  the viewer shows stale text (its bar shows the copy date). The web address remembers the view
  (`#bom`, `#code`; `?doc=bom` works for screenshots).
- The page loads three.js r147 from jsDelivr (the last version with plain-script OrbitControls), so it
  works by double-clicking with no server or build step. It needs internet once.
- Parts bought somewhere other than DigiKey get `store: "Amazon"` (or "McMaster"…) in `parts-data.js`;
  the tooltip and details panel then show that store's name next to the part number.

## Using real part models in the viewer

**When:** the bought parts have real 3D models, made with the **part-model-from-datasheet** skill
(an STL per part in the project's `models/` folder). Then the viewer shows each part's true shape,
and a fit check proves nothing collides before anyone prints a mount or drills a box.

1. **Pack the models:** copy `pack_for_viewer.py` and `check_fit.py` from that skill's `scripts/` into
   `models/`, then `python models/pack_for_viewer.py`. Every `<name>-mm.stl` becomes a model called
   `<name>` in `assembly/part-models-data.js`.
2. **Place them** in `assembly/part-layout.js` (from `assets/assembly/`): for each placed part a label,
   the model name, the part id from `parts-data.js`, a `turn` (which STL axis becomes the viewer's x,
   y-up and z-toward-visitor, e.g. `"X,Z,-Y"`), where its 0,0,0 goes in inches, and its explode group.
   Pairs that touch on purpose go in `meantToTouch`; parts through a hole (jacks in a box wall) in
   `mountedThrough`.
3. **Load them:** uncomment the two `<script>` lines for `part-models-data.js` and `part-layout.js` in
   `assembly/index.html`. `part-models.js` (copy as-is) adds them in `models.js`'s `build()`. Give
   colours in `PART_LOOKS` in `models.js` (an `opacity` under 0.6 makes a box see-through; `paint`
   colours one model in pieces). Delete each part's simple-shape version from the build functions.
4. **Run the fit check:** `python models/check_fit.py`. It reads the same `part-layout.js`, so it
   checks exactly what the viewer shows, and lists every pair closer than 5 mm and anything touching.
   Fix what touches, rerun until it says "Nothing touches", and tell the user the tightest gap.
5. **Verify:** screenshot `?view=box&xray=1` and a pulled-apart view, as usual.

This works alongside shape-built `models.js`. A CAD (.step) assembly, below, already contains real
parts, so it doesn't need this.

## Building the 3D viewer from a CAD file

**When:** the project has a real CAD assembly (a `.step` / `.stp` file exported from SolidWorks,
Fusion, Onshape, FreeCAD…), usually because someone designed a mount, frame or enclosure. Then the
viewer shows the real design, down to every screw and circuit board, instead of hand-made shapes. If
there's no CAD file, or only a sketch, build `models.js` from simple shapes as above. (Mixing is fine:
a CAD model can still have breadboard or wire helpers copied in from the plain template.)
First used for the Laser Cube mount.

1. **Convert the STEP file once.** Copy `assets/assembly/step-converter.html` and `step-converter.js`
   into the project's `assembly/` folder. The user double-clicks `step-converter.html`, chooses the
   STEP file, waits (about a minute for a big assembly; the page may freeze meanwhile), and clicks
   **Save step-model-data.js** into `assembly/`. It reads the file in the browser with occt-import-js
   (OpenCascade, from jsDelivr, needs internet) and keeps each solid's name, top-level group, colour and
   assembly path, with positions packed as 16-bit numbers. Expect a few MB; `linearDeflection` in
   `STEP_DETAIL` trades smoothness for size. Run it again whenever the CAD file changes. Claude can't
   click a file picker in headless Edge, so ask the user to do this step.
2. **Load it.** In `assembly/index.html`, uncomment `<script src="step-model-data.js">` (it must come
   before `models.js`).
3. **Make `models.js` from `assets/assembly/models-from-cad.js`** (rename it). Everything to change is in
   its SETTINGS block, pre-filled with the Laser Cube as a worked example to replace:
   - `cadToViewer`: CAD files are in mm and often z-up; the viewer is inches, y-up, +z toward the
     visitor. Use a turn (swap two axes, flip one sign), never a plain swap, which mirrors the model.
   - `PART_RULES`: **top-level CAD group name → part id** in `parts-data.js`. A function of the solid's
     own name splits one group into several BOM parts (e.g. washers vs. screws by McMaster number).
     To find the group names, open the viewer and press F12: the Console lists every group with its
     solid count and example names, and warns about groups no rule claims (those aren't drawn unless
     `DEFAULT_PART` is set). Or read them with Node:
     `node -e "eval(require('fs').readFileSync('assembly/step-model-data.js','utf8')+';global.M=STEP_MODEL');const c={};M.solids.forEach(s=>c[s.group]=(c[s.group]||0)+1);console.log(c)"`
   - `EXPLODE`: how far each part id slides for "Pull apart" (unlisted parts stay put).
   - `NICE_NAMES`: friendly names for CAD codes, matched on the start of the name. The tooltip shows the
     BOM part, then the exact piece: "Galvo scanner › S107-496853". McMaster names
     (`92545A159_Knurled-Head Thumb Screw`) are tidied automatically; codes like `ASM0004` are hidden.
   - `LOOK`: shine per part (colours come from the CAD file).
   - `CASE_GROUPS`: for a bought device modeled inside (projector, controller), its outer case pieces
     are found automatically (solids nearly as big as the device in two directions) and fade in x-ray
     mode, so the boards inside show. Whole parts that should fade still go in `XRAY_PARTS` in
     `viewer.js`.
4. **viewer.js is unchanged:** the template already shows `userData.subName` in the tooltip, adds a
   "You clicked" row with the CAD name, and fades `userData.xray` shapes. Just set `VIEWS` to the
   model's size (look at the Front/Angle/Side screenshots and adjust).
5. **What goes on GitHub:** `step-converter.*` and the `models.js` are code; the STEP file and
   `step-model-data.js` are large and may be a supplier's or the designer's work, so ask before
   publishing them (`assembly/` is internal by default anyway).

Verify with headless Edge (`references/verification.md`); give it a bigger budget for a big model
(`--virtual-time-budget=20000`). Screenshot the default view, `?explode=100`, `?xray=1` (the case should
fade and the inside show), and `?select=<part id>` for a part split by a function rule. Check the model
stands upright and isn't mirrored (text, threads, a known left/right feature). Check the Console output
(`--enable-logging=stderr --v=0`, or open it in a normal browser with F12) has no "No BOM part" warning
for groups that should show. Say that tooltip sub-part names weren't tried with a real mouse.

## The Location page (where the exhibit is on campus)

The viewer's **Location** button shows a 3D map of the JUMP campus block (9th to 11th St, Myrtle to
Front St: the JUMP building, the J.R. Simplot Company headquarters, lawns, paths and the streets
around it) with a yellow pin on the exhibit. Visitors can spin and zoom it, point at buildings for
their names, and switch between whole block, from above, from across Myrtle St and close to the pin.

- Copy `assets/assembly/campus.js` and `campus-data.js` unchanged. They're the same for every project.
- Set the pin in `parts-data.js` → `EXHIBIT_LOCATION`: name, building, floor, `x`/`y` and a plain-words
  `where` ("Ground floor, by the east doors"). `x`/`y` are feet east/north of the middle of the JUMP
  building. To find them, open the Location page and click the spot: the panel prints the numbers.
  If the user doesn't know the spot yet, leave the example and say so in the report.
- The map comes from **OpenStreetMap** (building outlines, lawns, paths, streets) and a **USGS lidar
  scan** flown 2023-10-24 (real building heights, stepped roof shapes, 125 trees), both credited on the
  page. `assets/assembly/make_campus_data.py` makes it; `--lidar` re-measures from the scan (downloads two
  73 MB tiles into Downloads, needs `pip install laspy lazrs`), and a run without `--lidar` keeps the
  measurements already in `campus-data.js`. After changing the map, copy the new `campus-data.js` into the
  skill's `assets/assembly/` too, so every project gets it.
- **Don't build from Google Maps, Google Earth or Street View**, not even from screenshots used only as
  reference for photogrammetry: their terms forbid making 3D content from their imagery. Looking at
  Street View the way a person would (to count floors, say) is fine.
- There is no 3D model of the inside of JUMP yet. When there is one, it belongs in `campus.js` as an
  extra layer (see the skill repo's AGENTS.md, "Ideas not done yet").
- The README gets a short **Where it is** line (building, floor, spot in words) near the top.

Verify: screenshot `?doc=location&campus=angle`, `campus=top` and `campus=pin`, and check the pin is in
the right place on the map.

## The Part Explorer (parts made of simple shapes)

When parts have **part files** (`models/<name>-primitives.json`, from the **model-from-mesh** skill:
boxes, cylinders and holes with named, tagged sizes), the project page gets a **Part Explorer**: each part
in 3D (with its scan faintly behind, if it has one); click a shape, type caliper readings, Save. Part
files come from a scan rebuilt by `fit_primitives.py`, or are **written by hand from a datasheet model's
numbers** for parts with no scan (see model-from-mesh, "Part files without a scan"; the PLAY Button did
this for its electromagnet, DC-DC converter and MOSFET). Hollow enclosures and lathe-turned parts (a fuse
holder) can't be part files yet: they stay ordinary datasheet models. Copy
`part-explorer.html` and `part-explorer.js` from that skill's `assets/` into `assembly/`, run its
`update_parts.py models` (it builds each part's STL and makes `assembly/part-primitives-data.js`), and
uncomment the `Part Explorer` link in `assembly/index.html`'s nav. The built STLs are ordinary part
models: place them in `part-layout.js` like any other (see "Using real part models in the viewer").

## Every project gets the JUMP skills

All JUMP skills are one plugin (`jump-attractors`) in one marketplace (`jump`, this GitHub repo), so
getting it gets them all. Every new project gets `.claude/settings.json` from
`assets/claude-settings.json`: it names the marketplace and turns the plugin on for the project. Tell
the user what each person has to do once, because the file alone doesn't install anything:

1. Open the project in Claude Code and accept the "trust this folder" question (until then the file is
   ignored, without a message).
2. Run, once per copy of the project: `claude plugin install jump-attractors@jump --scope project`
3. To get new versions automatically: in Claude Code, `/plugin` → **Marketplaces** → `jump` → turn on
   auto-update (it's off by default for GitHub marketplaces). Or update by hand:
   `claude plugin marketplace update jump`, then `/reload-plugins`.

Commit `.claude/settings.json` with the project (not `.claude/settings.local.json`, which stays personal).

## README shape

Follow the PLAY Button README. In order: a plain-language "what it is and how it works" (numbered steps),
a "Where it is" line (building, floor, spot), a Status line (what's built, tested, or still a guess), **To install** with the download button and
numbered unzip steps plus the "extract first" tip, Parts list summary pointing at BOM.md with totals,
the 3D viewer section (internal), Wiring (diagram image + from/to table), Building it (numbered, with BOM
numbers in each step), Tuning on site, Troubleshooting (what you see → likely cause), License and credit.

## AGENTS.md shape

Sections: what this is and who it's for, ground rules (including which systems must not be touched),
file map, how it works (with key design decisions and *why*), site facts learned from the owner (dated),
how to test (exact commands), known-good references, ideas not done yet / open questions, and a
**History** table (version, date, what changed). Add a History row for every notable change, including
design pivots and orders placed.

## Verifying

See `references/verification.md` for the headless-Edge screenshot commands (diagram and viewer, including
URL options like `?view=box&explode=60&xray=1&select=<id>`) and the arduino-cli compile/upload commands.
Look at every screenshot before telling the user something is done.
