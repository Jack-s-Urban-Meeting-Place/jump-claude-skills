---
name: scan-object-from-photos
description: Make a real-size 3D model of an existing object from ordinary phone or camera photos or video (photogrammetry), using JUMP's printed photo mat, a lazy Susan, COLMAP and Blender, then rebuild it as a clean CAD-style model from flat-faced boxes, cylinders, holes and rounded edges, improved with the maker's datasheet or reference photos when they exist. Walks the user through a checklist (print the mat, take three rings of photos, install the software, check the photos, scan, low-poly model, datasheet check, primitive model). Use it whenever the user wants to 3D scan, photo-scan, digitise, measure from photos, or make a 3D model or STL of something they have in hand (a camera, a tool, an exhibit part, a fixture) to design a mount, clamp, case or replacement around, or says "photogrammetry", "COLMAP", "photo mat" or "scan this like the camera".
---

# Scan an object from photos

JUMP builds mounts, clamps and cases around things that already exist: a camera, a sensor, part of an
exhibit. When there's no CAD file, this skill turns photos into a **real-size 3D model**, then into a
**clean model made of simple shapes** with truly flat faces, round holes and rounded edges, with every
size written as a number someone can check and change.

The first one made this way: a Blackmagic camera in a Tilta cage, for the Forced Perspective project
(JUMP shared drive, `MAKE REQUESTS\Forced Prespective`, typo and all; see its README "Scanning the
camera"). 108 photos; the scan matched calipers within 0.01–0.07 in.

Follow the JUMP house rules (plain language, a comment at the top of every file, AGENTS.md history,
commit or push only when asked). They're in `references/house-rules.md` of the `jump-attractor-docs`
skill (same plugin). This skill shares `blender_helpers.py` with the `part-model-from-datasheet` skill,
and uses its datasheet steps in Step 5.

## How to run it: a checklist, one step at a time

Work through the steps **in order**, with the user. Many users are artists or staff who haven't done
this before: say what each step is for, in plain words, and **don't move on until the step's boxes are
ticked**. Show the checklist at the start and tick it off as you go, like this:

```
Scan checklist: <object>
[x] 1. Photo mat printed and checked, lazy Susan ready
[ ] 2. Photos (or videos turned into photos) in scan/photos
[ ] 3. Software installed (COLMAP, Python packages, Blender)
[ ] 4. Photos checked, scanned, low-poly model made
[ ] 5. Datasheet / reference photos found and used (or none exist)
[ ] 6. Clean model from simple shapes, checked against the scan
```

Everything goes in a `scan/` folder in the user's project (create it):

```
scan/
├── photos/                  Step 2: the user puts the photos here
├── photos-upside-down/      Step 2 (optional): second set, object upside down, for the bottom
├── photos-scan/             Step 4: COLMAP's work (1-4 GB, never on GitHub)
├── reference/               Step 5: datasheet pages, seller photos (their copyright, never on GitHub)
└── model/                   Steps 4 and 6: the low-poly model and the clean model (small; fine to keep)
```

Add `scan/photos*/`, `scan/*-scan/` and `scan/reference/` to the project's `.gitignore`. Photos of
the object (and of people or places in the background) are private by default.

The scripts run straight from this skill's `scripts/` folder; point them at the project's `scan/` folder.
`<skill>` below means this skill's folder (for example `~/.claude/skills/scan-object-from-photos`).

---

## Step 1: the photo mat and a lazy Susan

The mat is what makes the model **real size**. It's printed paper with random marks (so the software
never mixes up one side with another) and numbered bullseye targets at exactly known places.

**Ask, and tick off:**
- [ ] **Which mat?** Small: one 11 x 17 in sheet (16 x 9 one-inch squares), for things up to about
      8 in across. Big: two 11 x 17 sheets taped together (20 x 15 squares), for bigger things.
- [ ] **Offer the file.** They're in `<skill>/assets/mats/`: `photo-mat-11x17.pdf` and
      `photo-mat-big-2-sheets-11x17.pdf`. Copy the one they want into the project's `scan/` folder and
      give them the link to open and print. (Also on GitHub: `https://github.com/Jack-s-Urban-Meeting-Place/jump-claude-skills/raw/main/plugins/jump-attractors/skills/scan-object-from-photos/assets/mats/photo-mat-11x17.pdf`.)
- [ ] **Printed at 100% / "Actual size"**, never "Fit to page". Big mat: trim the right sheet on its
      dashed line, line up the grid, tape the seam **from the back** (shiny tape confuses the scan).
- [ ] **Checked with a ruler:** each square exactly 1 inch; the rulers on the mat read 6 in and 100 mm.
      If not, the printer scaled it: print again.
- [ ] **Flat and stiff:** taped to foam board or card, so it can't curl.
- [ ] **A lazy Susan** (a turntable for the kitchen, about $15) is strongly suggested: tape the mat
      on it and turn **the whole mat** between photos. 18 in across suits the small mat; the big mat
      needs a 24 in one or a board on top. No lazy Susan? Turn the mat by hand on a table, or walk
      around it. **Never move the object on the mat** between photos.
- [ ] **The object is taped down** on the middle of the mat (removable tape, out of sight underneath).

## Step 2: taking the photos

Show the user the two guide pictures (open them or copy them into `scan/`):
`<skill>/assets/photo-guide-rings.png` (where the camera goes) and
`<skill>/assets/photo-guide-examples.png` (what the photos look like from each height and turn).

**Create the folder `scan/photos/` and tell the user its full path**: that's where the photos go
(copy them off the phone, or AirDrop / USB / OneDrive into it).

Explain, in plain words:
- **Three rings, about 45-50 photos in all.** Low (about 15 degrees up, almost level with the object):
  16 photos, turning the lazy Susan about 22 degrees (1/16 of a turn) each time. Middle (about 35
  degrees up): 16 more. High (about 60 degrees, looking down): 12 more, a 1/12 turn each time.
- **Fill the picture** with the object and some mat around it. Some photos should show the mat's edges
  and targets; close-ups of details are good extras.
- **Soft, even light**: daylight from a window on a cloudy day, or two lamps bounced off walls. No
  harsh shadows, no flash. Hold the phone still or lean on something; blurry photos get thrown away.
- **Same phone, same zoom (1x), no portrait mode.** JPEG photos: on an iPhone set Settings > Camera >
  Formats > Most Compatible (HEIC photos can't be read). Or film it instead: see "Video instead of
  photos" below.
- **Shiny, black or see-through surfaces don't scan** (a screen, glossy black plastic, glass). That's
  normal: they're filled in later from measurements. A strip of masking tape on a shiny area helps.
- **Bottom too?** If the bottom matters, do a second set with the object upside down (propped at an
  angle is fine, as long as it can't move) into `scan/photos-upside-down/`.
- **Calipers:** ask for 3-5 caliper measurements of important sizes. They're the best check of the scan.

**Video instead of photos** (quicker to take, and works well): put the phone on a stand, start
recording, and turn the lazy Susan slowly once round, about 30 seconds a turn. Do it three times,
with the phone low, in the middle and high: **three videos**, one per ring (and three more upside down
for the bottom). Tips: **4K** at the 1x lens (1080p works but is softer); **lock focus and exposure**
(iPhone: press and hold on the object until "AE/AF LOCK" shows) so they don't drift; soft, bright
light; and **get close**: let the object fill a good part of the picture, with the mat around it. Mat
targets don't have to show in every frame. Then make the photos:
`python <skill>/scripts/frames_from_video.py "<folder of the videos>" scan/photos`
It splits each video into stretches and keeps the sharpest frame of each (40 per video; `--per-video`
changes that), skipping repeats. Put the upside-down videos through it into `scan/photos-upside-down/`.
Keep the videos themselves out of GitHub (they're 250-350 MB each).

- [ ] Photos are in `scan/photos/` (and `scan/photos-upside-down/` if needed)
- [ ] A few caliper measurements written down

## Step 3: the software

Run `python <skill>/scripts/check_setup.py <project>/scan`. It checks everything and says how to get
what's missing:

| Needed | What for | How to get it |
|---|---|---|
| Python 3.9+ with `numpy`, `opencv-python` | every script | `python -m pip install numpy opencv-python` |
| **COLMAP** (free) | turns photos into 3D | Windows: newest CUDA build from https://github.com/colmap/colmap/releases (`colmap-x64-windows-cuda.zip`), unzipped into `~/Tools/` (for example `~/Tools/colmap-4.2.1`). Mac: `brew install colmap` |
| An **NVIDIA graphics card** | COLMAP's detailed (dense) step | Without one, scan on another computer |
| **Blender** 4.5+ (free) | lighter model, .glb/.stl, pictures, the clean model | https://www.blender.org/download/ |
| `pypdfium2` (optional) | reading datasheet drawings in Step 5 | `python -m pip install pypdfium2` |
| Blender **MCP add-on** (optional) | lets Claude open and change models in a running Blender | https://www.blender.org/lab/mcp-server/ ; in Claude, the Blender tools (`mcp__Blender__*`) then work |

**Downloading or installing anything needs the user's yes first**: say what (name, where from, about
how big: COLMAP is about 500 MB) and wait. `find_programs.py` finds COLMAP and Blender in the usual
places; if they're somewhere else, set the `COLMAP` or `BLENDER` environment variable to the program.
Also check whether the Blender MCP tools are available in this session; if they are, offer to show the
models in Blender as you go.

- [ ] `check_setup.py` says "Ready to scan"

## Step 4: check the photos, scan, and make the low-poly model

1. **Look at the photos first** (a bad set wastes an hour of COLMAP):
   `python <skill>/scripts/check_photos.py scan/photos`
   It flags blurry, dark, washed-out, wrong-type, different-size and near-duplicate photos, counts the
   mat targets in each, and makes `scan/photos-check.png`, a contact sheet. **Look at the contact sheet
   yourself** and tell the user what you see: is the whole object covered from all sides and heights?
   Ask them to retake or delete problem photos, then check again.
2. **Scan** (run it in the background; tell the user it takes 20-60 minutes):
   `python <skill>/scripts/scan_photos.py scan/photos` (add `--quality low` for a quick first try).
   It writes `scan/photos-scan/`, then sets the real size from the mat's targets
   (`scan/photos-scan/real-size/`, inches, y up from the mat, x and z across it from square A1). Read
   `scan-report.txt`: how many photos were placed, how many targets were found, how well they fit.
   Fewer than about 90% of photos placed, or fewer than 4 targets: retake (see the report's advice).
3. **Upside-down set** (if there is one): scan it the same way, then join the two:
   `python <skill>/scripts/scan_photos.py scan/photos-upside-down`
   `python <skill>/scripts/merge_scans.py scan/photos-scan scan/photos-upside-down-scan` (about 4 min).
4. **Low-poly model:**
   `python <skill>/scripts/make_low_poly.py scan/photos-scan --name <object> --output scan/model`
   It drops the mat, makes about 40,000 triangles, checks the result stays within 0.06 in of the full
   scan, and saves `<object>.glb` (3D apps), `<object>-mm.stl` (CAD), `<object>.ply` (inches, for
   Step 6) and `<object>-views.png`. **Look at the views picture.** If a shiny area left a hole, fill it
   with `--fill x0,x1,y0,y1,z0,z1` (inches, measured off the scan or with calipers).
5. **Check the size** against the user's caliper measurements and say how close it is.
6. Optional: **mark features** the scan can't show well (a button, threaded holes): the user draws pure
   red or green circles on a copy of one scan photo, then
   `python <skill>/scripts/locate_marks.py scan/photos-scan "<marked photo>" --first-scan`
   prints where each mark is on the model, in inches.

- [ ] Photos checked; scan placed most photos and found the targets
- [ ] Low-poly model made and looked at; size checked against calipers

## Step 5: datasheet and reference photos

The scan is good to about 1 mm. A maker's drawing is better. **If the object is a product** (a camera,
a sensor, a tool, a case), look for its documents, the same way as the `part-model-from-datasheet`
skill's Steps 0 and 1:

- [ ] **Exact model name** (ask the user, or read it off the photos: labels, logos, model numbers).
- [ ] **A real CAD file?** Search the maker's site, GrabCAD and similar for 5 minutes. A maker's STEP
      file beats the scan for everything it covers; use the scan only for what it doesn't (a cage, a
      strap, how things are put together).
- [ ] **Datasheet or manual with a dimension drawing?** List them with name, source and size, ask
      once, download into `scan/reference/` (`get_datasheets.py` from part-model-from-datasheet does
      this). Turn PDF pages into pictures with its `pdf_pages.py` and read every written size.
- [ ] **Reference photos** from the maker or sellers (straight-on product shots are best), saved in
      `scan/reference/`. Its `compare_to_photo.py` lays a model's outline over a straight-on photo.
- [ ] **Compare:** put the scan's sizes (the Step 6 report, or the low-poly model's size) next to the
      drawing's. Say how close they are. A consistent difference in all sizes means the scale is off.

Use what you find in Step 6: where a drawing gives a size, **that** number goes in the clean model,
tagged `DRAWING`. If nothing exists (handmade, custom, old), say so and tick the step.

- [ ] References found and sizes compared, or "none exist" recorded

## Step 6: the clean model from simple shapes (the model-from-mesh skill)

This step is its own skill now, **model-from-mesh** (installed with this one): read its SKILL.md and
follow it. In short:

1. `python <model-from-mesh>/scripts/fit_primitives.py scan/model/<object>.ply --name <object> --output models`
   rebuilds the scan from flat-faced boxes, stepped cylinders, holes, things sticking out (knobs, pins)
   and rounded edges, as the part file `models/<object>-primitives.json`, every size tagged `SCAN`.
2. `python <model-from-mesh>/scripts/update_parts.py models` builds the STL and the views picture, and
   packs the part for the **Part Explorer** page, where the user clicks a shape and types caliper
   readings (or put Step 5's drawing sizes in, tagged `DRAWING`).
3. `python <model-from-mesh>/scripts/compare_to_scan.py scan/model/<object>.ply models/<object>-primitives-mm.stl`
   shows how close it is. Look at both pictures, improve, rebuild.

- [ ] Clean model built, compared, improved; sizes and their sources reported

## How well it works (tested 2026-12-04)

- **A test part with known sizes** (an 80 x 50 x 25 mm block with 4 mm rounded edges, a 30 mm boss
  and a 10 mm hole, turned 20 degrees, with scan-like noise): found as one box 79.9 x 50.0 x 25.0 mm,
  fillets 3.8-4.3 mm, boss 30.0 mm, hole 10.2 mm. 100% of the scan within 1 mm of the model.
- **The camera in its cage** (the Forced Perspective scan): 82 boxes, a 3-step lens (55.6 / 53.3 /
  55.5 mm, the middle one a real groove) and rounded edges; 63% of the scan within 1 mm, 86% within
  3 mm. The misses are the strap (not a simple shape) and small cage details: a good starting point to
  improve by hand, not a finished model. The handle's small holes were too blurred in the 40,000-
  triangle scan to find; holes like those come from Step 5 or the marked photos.

- **From video** (Laser Cube's camera quick release, 2026-12-04): three 4K videos of about 30 s, one per
  ring, on the big mat. `frames_from_video.py` picked 114 frames in about a minute; COLMAP placed all
  114 (0.76 px error, 20 minutes at medium quality) and found all 10 targets (0.05 in average error).
  Step 6 gave the clamp body as one 32 x 18 x 36 mm block with rounded edges, and its "sticking out" pass
  found the pin, knob and lever as rough boxes (the part was small in the frame and black). In the Part
  Explorer the pin became a clean 0.25 x 0.75 in cylinder from the caliper numbers.

## Lessons (from the camera scan)

- Shiny black surfaces and screens don't scan; fill them from caliper measurements (`--fill`).
- A small part far away in the frame gets little detail. For parts under about 2 in, use the small
  mat and get the phone close enough that the part fills a good share of the picture.
- The big mat's taped seam can lift and scan as flat strips: `make_low_poly.py` drops loose pieces
  lower than 0.25 in.
- Anything that repeats (the same sticker on every side) can fold the model: that's why the mat's
  marks are random. Turn the whole mat between photos, not the object on the mat.
- Three rings of photos (low, middle, high) in soft, even light. A second, upside-down set gives the bottom.
- COLMAP's Poisson trim 10 gave an empty mesh; 5 works (set in `merge_scans.py`).
- On Windows use COLMAP's `bin\colmap.exe`, not `COLMAP.bat`: the .bat breaks on folder names with
  " - " in them (like OneDrive's). `find_programs.py` does this.
- When marking circles on a photo, use each ring's inside outline; circles that touch merge, and rays
  aimed at a hole's centre miss the surface.
- **Never build from Google Maps, Google Earth or Street View imagery**, even screenshots used only as
  reference: their terms forbid it.
- The scan is great for seeing *where* things are. For a tight 3D-printed fit, use caliper or datasheet
  numbers: the Forced Perspective camera mount was finally designed from the camera's own screw holes.
- Joining many rounded boxes one at a time in Blender broke after about 100 joins; the generated script
  joins them all at once with Blender's MANIFOLD solver (Blender 4.5+).

## The files

| File | What it does |
|---|---|
| `assets/mats/photo-mat-11x17.pdf`, `photo-mat-big-2-sheets-11x17.pdf` | The mats to print (and `.svg` versions) |
| `assets/mats/targets.json`, `targets-big.json` | Where each mat's numbered targets are (the real-size step reads these) |
| `assets/photo-guide-rings.png`, `photo-guide-examples.png` | Step 2's pictures: the three rings, and example photos |
| `scripts/check_setup.py` | Step 3: is everything installed? |
| `scripts/find_programs.py` | Finds COLMAP and Blender on any computer |
| `scripts/frames_from_video.py` | Step 2: picks the sharpest frames out of videos, as photos |
| `scripts/check_photos.py` | Step 4: checks the photos, makes a contact sheet |
| `scripts/scan_photos.py`, `set_real_size.py` | Step 4: COLMAP scan, then real size from the mat's targets |
| `scripts/merge_scans.py` | Step 4: joins an upright and an upside-down scan |
| `scripts/locate_marks.py` | Step 4: where red/green circles drawn on a photo are on the model |
| `scripts/make_low_poly.py`, `blender_simplify.py` | Step 4: the light, tidy model and its files (uses model-from-mesh's `mesh_tools.py`) |
| (model-from-mesh skill) | Step 6: the clean model from simple shapes, and the Part Explorer |
| `scripts/make_photo_mat.py`, `make_photo_guide.py` | Remake the mats or the Step 2 pictures (rarely needed) |
