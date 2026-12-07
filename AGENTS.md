# AGENTS.md: jump-claude-skills

Read this first if you're an AI assistant or developer changing this repo.

## What this is and who it's for

A Claude Code plugin marketplace for **JUMP (Jack's Urban Meeting Place)** in Boise. It shares the
`jump-attractor-docs` skill with JUMP staff so anyone can make the documentation package for an
interactive exhibit ("JUMP Attractor"): README with download button, AGENTS.md, numbered DigiKey BOM +
cart CSV, numbered SVG wiring diagram, breadboard trio (exact layout, step-by-step page, matching 3D),
a three.js assembly viewer, and a Location page with a 3D map of the JUMP campus. Many users are artists and non-technical staff, so install steps and
wording stay plain.

## Ground rules

- Follow the skill's own `references/house-rules.md` (MIT, beginner-readable files with header
  comments, plain language, AGENTS.md history, GitHub privacy checks, commit or push only when asked).
- **Nothing personal or private in this repo**: no personal file paths, emails, account names, site
  photos or participants' work. The skill names the PLAY Button only by its folder on the shared drive.
- Keep all three install routes working: installers (A), plugin marketplace (B), claude.ai zip (C).

## File map

| Path | Job |
|---|---|
| `.claude-plugin/marketplace.json` | Marketplace "jump"; lists the plugins |
| `plugins/jump-attractors/.claude-plugin/plugin.json` | Plugin manifest |
| `plugins/jump-attractors/skills/jump-attractor-docs/SKILL.md` | The docs skill's instructions |
| `.../jump-attractor-docs/references/` | house-rules.md, bom.md, wiring-diagram.md, verification.md |
| `.../jump-attractor-docs/assets/` | Templates: assembly viewer, top-level index.html, breadboard generator, logo, download button, gitignore, LICENSE |
| `.../assets/assembly/campus.js`, `campus-data.js`, `make_campus_data.py` | Location page: 3D campus map (9th–11th St, Myrtle–Front St) built from OpenStreetMap, with the exhibit's pin set in `parts-data.js` |
| `.../assets/assembly/step-converter.html`, `step-converter.js`, `models-from-cad.js` | 3D viewer from a CAD file: the converter turns a .step into `step-model-data.js` in the browser (occt-import-js 0.0.23); `models-from-cad.js` is the models.js template that maps CAD groups to BOM parts |
| `.../assets/assembly/campus_lidar.py` | Measures real building heights, roof shapes and trees from the USGS 3DEP lidar scan (flown 2023-10-24) for `make_campus_data.py --lidar` |
| `.../assets/images/make_wiring_steps.py` | Wiring steps (no breadboard): one wire list -> `images/wiring-steps.svg` (step page) + `assembly/wiring-data.js` (3D wires); `docs.js` gives any packed drawing the Back/Next page |
| `.../assets/assembly/part-models.js`, `part-layout.js` | Real part models in the viewer: `part-models.js` (copy as-is) places the STLs packed into `part-models-data.js`; `part-layout.js` says where each goes and is also read by the fit check |
| `plugins/jump-attractors/skills/part-model-from-datasheet/SKILL.md` | The part model skill's instructions (datasheet drawing → Blender model → photo check → viewer and fit check) |
| `.../part-model-from-datasheet/scripts/` | `blender_helpers.py` (shared shapes, colours, white check pictures), `get_datasheets.py` (list, ask once, download), `pdf_pages.py`, `ruler.py`, `compare_to_photo.py`, `pack_for_viewer.py`, `check_fit.py` |
| `.../part-model-from-datasheet/examples/make_solenoid.py` | Worked example (SparkFun ROB-11015), built on `blender_helpers.py` |
| `plugins/jump-attractors/skills/scan-object-from-photos/SKILL.md` | The photo scan skill: a 6-step checklist (mat, photos, software, scan + low-poly, datasheet, primitives) |
| `.../scan-object-from-photos/assets/` | `mats/` (photo mat PDFs/SVGs and `targets*.json`), `photo-guide-rings.png`, `photo-guide-examples.png` (rendered by `make_photo_guide.py`) |
| `.../scan-object-from-photos/scripts/` | `find_programs.py` (COLMAP/Blender on any PC), `check_setup.py`, `frames_from_video.py`, `check_photos.py`, `scan_photos.py`, `set_real_size.py`, `merge_scans.py`, `locate_marks.py`, `make_low_poly.py` + `blender_simplify.py`, `make_photo_mat.py`, `make_photo_guide.py` |
| `plugins/jump-attractors/skills/model-from-mesh/` | Mesh -> clean part of simple shapes: `fit_primitives.py` (writes the part file `models/<part>-primitives.json`), `build_part.py` (Blender: part file -> STL), `update_parts.py` (build all + pack for the Explorer), `compare_to_scan.py`, `mesh_tools.py`; `assets/part-explorer.html/.js` (click a shape, type caliper sizes, Save) |
| `.../jump-attractor-docs/assets/claude-settings.json` | Goes into every new project as `.claude/settings.json`: names the `jump` marketplace and turns the plugin on |
| `install-windows.bat`, `install-mac.command` | Copy every skill folder (any with a SKILL.md) to `~/.claude/skills/` |
| `make_skill_zip.py` → `downloads/<skill>.zip` | One zip per skill for claude.ai upload |
| `images/` | README download button and JUMP logo |

## How it works

Claude Code finds skills in `~/.claude/skills/<name>/SKILL.md` (route A) or inside installed plugins
(route B: `marketplace.json` → `plugins/jump-attractors/` → `skills/`). The `description` line at the
top of `SKILL.md` decides when Claude reaches for the skill, so keep the trigger phrases in it.

## How to test

1. `python make_skill_zip.py`, then check the zip lists `jump-attractor-docs/SKILL.md`.
2. Check both `.json` files parse:
   `python -c "import json;json.load(open('.claude-plugin/marketplace.json'))"`.
3. Run `install-windows.bat`, start a new Claude Code session, and ask "what skills do you have?".
4. After pushing, try route B: `/plugin marketplace add Jack-s-Urban-Meeting-Place/jump-claude-skills`.

## Known-good references

- The PLAY Button project (JUMP shared drive, `MAKE REQUESTS\PLAY Button`): the package the skill
  describes, end to end.
- The Laser Cube project (JUMP shared drive, `MAKE REQUESTS\Laser Cube`): the first 3D viewer built
  from a CAD file (`assembly/step-converter.html`, `assembly/models.js`).
- The Forced Perspective project (JUMP shared drive, `MAKE REQUESTS\Forced Prespective`, typo and all):
  all 14 bought parts modelled with part-model-from-datasheet (`models/`), placed in its viewer, fit-checked.
- README style: https://github.com/Jack-s-Urban-Meeting-Place/laser-frame-studio

## Ideas not done yet

- **Inside of JUMP in 3D** for the Location map. Plan: model it in Blender, export a `.glb`, pack it into a
  `campus-interior.js` (base64, so it opens from disk like docs-data.js), load it in `campus.js` with
  three.js r147's `GLTFLoader`, and add a floor picker. Then pins can sit in real rooms.
- Sharper roofs and walls: the lidar roof is a 5 ft grid, so angled walls look stepped. Could trace
  each roof level's outline instead, or model the two big buildings by hand in Blender using the lidar
  as a guide. Staff photogrammetry (own photos, not Google's) or a licensed drone flight could add colour.

- Publish to the JUMP organization's plugin catalog in claude.ai, so staff can find it without GitHub.
- More skills (exhibit maintenance logs, project write-ups) as new folders under `skills/`.
- **Photo scan web page**: the owner wants a page with a progress bar for each step of
  scan-object-from-photos (not started).
- **model-from-mesh**: slanted (non-axis) flat faces, cylinders that aren't along x/y/z, fillets on the
  joined model instead of per box (and drawn in the Explorer), finding holes from the full-detail scan
  rather than the light one, snapping sizes to datasheet values automatically, dragging shapes in the
  Explorer. The Explorer's save-to-folder was checked to be available in Edge from a file, but not yet
  tried with a real folder (the browser pane can't).
- **Project settings**: whether `autoUpdate` on the marketplace in a project's `.claude/settings.json`
  is honoured (the docs only show it for managed settings); test before relying on it.
- Part models: a STEP export alongside the STL (Blender can't write STEP; would need FreeCAD or CadQuery).

## History

| Version | Date | What changed |
|---|---|---|
| 1.0.0 | 2026-12-01 | First shareable version. Skill copied from the PLAY Button session; personal paths removed; JUMP house rules bundled as `references/house-rules.md`; installers, plugin marketplace and claude.ai zip added. |
| 1.1.0 | 2026-12-01 | Location button in the viewer: a 3D map of the JUMP campus block (from OpenStreetMap, not Google, whose terms forbid copying) with a pin for the exhibit set by `EXHIBIT_LOCATION` in `parts-data.js`. Added `campus.js`, `campus-data.js`, `make_campus_data.py`; SKILL.md, verification notes and README updated. |
| 1.2.0 | 2026-12-01 | Campus map uses real measurements from the free USGS 3DEP lidar scan (flown 2023-10-24): building heights (JUMP 112 ft, Simplot HQ 148 ft at their highest roofs, up from estimates of 75 and 115), stepped roof shapes, and 125 trees. Added `campus_lidar.py` and `make_campus_data.py --lidar`. Decided against Google: no copying their imagery (even screenshots for photogrammetry) and no embedded Google map, so JUMP keeps a 3D map it controls. |
| 1.3.0 | 2026-12-02 | 3D viewer can be built from the project's CAD file (first done for the Laser Cube mount). Added `step-converter.html`/`.js` (STEP → `step-model-data.js`, keeping each solid's name, group, colour and assembly path) and the `models-from-cad.js` template (PART_RULES, NICE_NAMES, per-part looks, automatic see-through case, explode per part). Template `viewer.js` now shows the exact CAD piece under the pointer, a "You clicked" row, a `store` label for non-DigiKey parts, and fades shapes tagged `userData.xray`; harmless for shape-built models. New SKILL.md section "Building the 3D viewer from a CAD file". |
| 1.4.0 | 2026-12-04 | New skill **part-model-from-datasheet** (from the Forced Perspective session, where it modelled 14 parts), with the owner's improvement list done: shared `blender_helpers.py` (the solenoid example rebuilt on it gives the identical STL), white check pictures with a colour per piece, `get_datasheets.py` (list name/source/size, ask once, download into gitignored `Datasheets/`), `pack_for_viewer.py` and `check_fit.py` (generalised; positions now come from one shared `part-layout.js`). jump-attractor-docs: `part-models.js` + `part-layout.js` templates, `PART_LOOKS` hook in `models.js`, new SKILL.md section "Using real part models in the viewer", `Datasheets/` in the gitignore template. Installers and `make_skill_zip.py` now handle every skill. |
| 1.5.0 | 2026-12-04 | New skill **scan-object-from-photos** (photo-mat + COLMAP workflow from Forced Perspective) as a 6-step checklist: print the mat + lazy Susan, take three rings of photos (rendered guide pictures), check the software (`check_setup.py`, including the Blender MCP add-on), check the photos (`check_photos.py` contact sheet) then scan and make the low-poly model (`make_low_poly.py`, general version of the camera script), find datasheet/reference photos, and rebuild from simple shapes (`fit_primitives.py`: flat faces, stepped cylinders, holes, fillets, as an editable Blender script; `compare_to_scan.py`). No personal paths: `find_programs.py` finds COLMAP and Blender. Known test part rebuilt within 0.1 mm (fillets 3.8-4.3 vs 4 mm); camera scan 63% within 1 mm. Gitignore template gains the scan folders. |
| 1.6.0 | 2026-12-04 | jump-attractor-docs: **Wiring steps** page for builds without a breadboard (from the Forced Perspective session): `assets/images/make_wiring_steps.py` (one wire list with TERMINALS in model mm, STEPS, a JUNCTION for grounds; top or front view) writes `wiring-steps.svg` and `wiring-data.js`; generic `docs.js` step pages (data-title, data-step0); `models.js` draws wires from `wiring-data.js` and has `placed(label)`; workflow step 5 is now breadboard OR wiring steps. scan-object-from-photos: **video** works: `frames_from_video.py` keeps the sharpest frame per stretch (tested on 3 Laser Cube quick-release videos: 114 frames, all placed by COLMAP, 0.76 px error). part-model-from-datasheet: `pack_for_viewer.py` packs only models named in `part-layout.js`; fit-check lesson (every placed part counts). Also `make_low_poly.py` drops loose pieces under 0.25 in tall (a lifted mat seam). |
| 1.7.0 | 2026-12-04 | New skill **model-from-mesh**: the primitive rebuild moved out of scan-object-from-photos (its step 6 now hands over). It writes an editable **part file** (`<part>-primitives.json`: named boxes/cylinders/holes in mm with SCAN/CALIPER/DRAWING/GUESS tags) instead of a generated script; `build_part.py` builds it; `update_parts.py` builds all and packs them; a second 'sticking out' pass finds knobs/pins/levers. **Part Explorer** page: click a shape, type caliper sizes (in or mm), turn a box into a cylinder or hole, add/delete/undo, save to the models folder (Edge/Chrome) or download. Tested: the quick release's front lump became a 0.25 x 0.75 in pin, saved, rebuilt. jump-attractor-docs: Part Explorer nav link and section; `assets/claude-settings.json` so every new project names the jump marketplace and plugin (each person runs `claude plugin install jump-attractors@jump --scope project` once). |
| 1.7.1 | 2026-12-04 | Part Explorer fixes from adopting 1.7.0 in the PLAY Button: it knows the datasheet tags SCALED and PHOTO (and shows any unknown tag as itself, not as SCAN); it hides the scan option for parts with no scan. model-from-mesh and jump-attractor-docs describe part files written by hand from a datasheet model, and the format's limits (no hollow boxes, no lathe shapes). Terminal-block tip: body plus thin barriers, so the screw heads show. |
| 1.7.2 | 2026-12-07 | Fix: the breadboard template had the Arduino Nano's two pin rows swapped (a mirror image of the real board), found on a real Nano in the PLAY Button and confirmed by Arduino's datasheet (A000005, page 9). Seen from above with USB at row 1, D12...TX1 is now on top (column d) and D13/A0-A7/5V on the bottom (column h). The worked example (`make_breadboard_diagram.py`, from the fixed PLAY Button) moved to the a-e half with wires leaving upward, the check line reads 'row 10 column d must be D3, row 12 column h must be 5V', and the template `models.js` 3D board, `fromBoard()` (top-rail edge) and `parts-data.js` holes match it. SKILL.md: check the microcontroller's pin sides against the maker's pinout, seen from above, before laying out. |
| 1.7.3 | 2026-12-07 | Corrects 1.7.2, whose fix was wrong: the Nano's pin rows were never swapped; the BREADBOARD was drawn mirrored. BusBoard's BB400 datasheet: seen from above with row 1 on the left, column J is at the top. The template now draws that true top view (COLUMN_Y j..a top to bottom; 3D BB_COLUMNS j at +y), puts the Nano back in columns g (D12...TX1) and c (D13/A0-A7/5V) with the original check 'row 10 column g = D3, row 12 column c = 5V', and the worked example on the F-J half (now at the top) with wires leaving upward. Rails are right too: 25 holes per rail in 5 groups of 5 at half rows (spots like top-:11.5; none beside rows 6, 12, 18, 24, 30), and per-strip polarity (beside J: - outer, + inner; beside A: - inner, + outer), with - printed black. TO-220 on the F-J half: printed side toward the channel. From the corrected PLAY Button (its History 0.18.0). SKILL.md: draw a true top view checked against the maker's photo, mind rail holes and polarity, then check the microcontroller's pin sides. |
| 1.7.4 | 2026-12-07 | Lessons from Forced Perspective's 13 datasheet part files: `blender_helpers.COLOURS` gains green, red, blue, yellow and orange plastic and aluminium, and an unknown colour name now builds grey with a warning instead of stopping; `build_part.py` warns (and `update_parts.py` shows it) when the built part's size doesn't match what its shapes add up to, since Blender's join can fail silently on shapes that only touch; model-from-mesh and part-model-from-datasheet say to overlap touching shapes by about 0.1 mm and keep fillets under half the thinnest side; model-from-mesh says to fit the scan skill's low-poly .ply (an older export fitted 42% within 1 mm, not 63%). |
| 1.8.0 | 2026-12-07 | Wiring steps improvements from Forced Perspective: `make_wiring_steps.py` draws the lid as its own panel, flipped forward below the box, when parts sit in it; wires run in square routes on their own lanes (along each wall, across the gap to the lid, between boards); finished steps fade as you press Next (`docs.js` marks them `done`); and it prints a wire CUT LIST (Markdown table and totals per colour) with "cut N in" in each step's text, from the wire's path in the pulled-apart 3D view (lid wires: lid flipped forward) +10% for bends, +1 in for stripping, rounded up (settings `EXPLODE`, `BEND_ALLOWANCE`, `STRIP_ALLOWANCE`, `ROUND_TO`, `LANE_START`, `LANE_GAP`). Works for both `VIEW` "top" and "front" and any wall. |
