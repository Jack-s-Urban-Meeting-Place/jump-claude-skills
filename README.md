# JUMP Claude skills

Shared [Claude Code](https://claude.com/claude-code) skills for the team at
[Jack's Urban Meeting Place (JUMP)](https://jumpboise.org/) in Boise.

There are four, and they come as one package: the installers below, or the plugin, add them all.

- **JUMP Attractor docs** (`jump-attractor-docs`): the full documentation package for an exhibit.
- **Part model from datasheet** (`part-model-from-datasheet`): an accurate 3D model of a bought part.
- **Scan an object from photos** (`scan-object-from-photos`): a real-size 3D model of something you
  have in hand, from phone photos or video.
- **Model from mesh** (`model-from-mesh`): turns a lumpy scan into a clean part made of boxes,
  cylinders, holes and rounded edges, with a **Part Explorer** page for fixing sizes with calipers.

### JUMP Attractor docs

It teaches Claude to make the full documentation package we use for our interactive exhibits ("JUMP
Attractors"), first made for the PLAY Button:

1. A plain-language **README** with a big download button and numbered build steps.
2. **AGENTS.md** hand-off notes with a History table, so the next person (or AI) can pick it up.
3. A numbered **parts list (BOM)** with DigiKey part numbers, and a CSV you can upload to DigiKey's cart.
4. A numbered **wiring diagram**. The same numbers appear on every part in every file.
5. A click-through, **step-by-step build page**: an exact breadboard layout, or for builds without a
   breadboard (screw-terminal boards, perfboard, panel jacks) a "Wiring steps" page drawn from one wire
   list, with the same wires in 3D.
6. An interactive **3D assembly viewer** (hover any part for its name and part number, pull it apart,
   see through it), plus an `index.html` that opens it. If the project has a CAD file (.step), the
   viewer can show the real design, down to every screw, with a name for each piece. If the parts have
   real 3D models (next skill), it shows those and checks that nothing hits anything.
7. A **Location** button in the viewer: a 3D map of the JUMP campus block with a pin showing where the
   exhibit is.

It also carries **JUMP's house rules** for every project: MIT license, beginner-readable code, plain
language, the JUMP logo on every page, and checks before anything goes on GitHub. You can read them in
[house-rules.md](plugins/jump-attractors/skills/jump-attractor-docs/references/house-rules.md).

### Part model from datasheet

Makers rarely publish 3D files for small parts, and a model built from a shop page's three box sizes
gets the important things wrong (where the holes are, which end moves, where the wires leave). This
skill teaches Claude to:

1. Find every part's datasheet and download them all after **one** yes from you.
2. Read the dimension drawing, even when the PDF is only a scanned picture.
3. Build the part in Blender from simple shapes, with every size labelled by where it came from
   (written on the drawing, measured off it, measured on a photo, or a guess to check with calipers).
4. Check the model against the seller's product photos with a red outline.
5. Save an STL (millimetres) for Fusion or other CAD, plus a picture of its views.
6. Put the models in the JUMP Attractor 3D viewer and **check the fit**: it finds parts that would hit
   each other in a box before anyone drills or prints.

It was first used on all 14 bought parts of the Forced Perspective project. It needs
[Blender](https://www.blender.org/download/) (free) and Python on the computer.

### Scan an object from photos

For things that have no 3D file at all: a camera in its cage, a tool, part of an exhibit. Claude walks
you through a checklist:

1. **Print the photo mat** (included) and tape it to a lazy Susan. Its random marks and numbered
   targets make the model come out at real size.
2. **Take three rings of photos** (low, middle, high; about 45 in all), with example pictures to follow,
   **or film three slow turns** and let Claude pick the sharpest frames. Claude makes a folder for them.
3. **Install the free software** (COLMAP and Blender); a check script says what's missing.
4. **Check the photos and scan:** blurry or missing shots are caught first, then COLMAP builds the
   model and the mat sets its real size. You get a light model (.glb, .stl) and pictures.
5. **Find the datasheet or reference photos**, if the object is a product, to correct the sizes.
6. **Rebuild it from simple shapes** (the next skill).

It needs Python, Blender and [COLMAP](https://github.com/colmap/colmap/releases) (free), and an NVIDIA
graphics card for the detailed scan step.

### Model from mesh, and the Part Explorer

Scans are lumpy. This skill rebuilds one the way a person would in CAD: boxes with truly flat faces
and rounded edges, cylinders (a lens's rings become steps), knobs and pins that stick out, and round
holes. Every size goes in one part file as a named number, tagged with where it came from (the scan,
calipers, the maker's drawing, or a guess).

The **Part Explorer** page shows each part in 3D with its scan faintly behind. Click a shape and type
what your calipers say, for example turn a lumpy knob into a clean 1/4 in pin 3/4 in long. The model
changes as you type, and **Save** writes the part file back (in Edge or Chrome, straight into the
project's folder). One command then rebuilds the STL.

### Every JUMP project gets them all

New JUMP projects get a `.claude/settings.json` that names this package. The first time you open such a
project in Claude Code, say yes to trusting the folder, then run once:

```
claude plugin install jump-attractors@jump --scope project
```

To get new versions automatically, type `/plugin` in Claude Code, open **Marketplaces**, pick **jump**
and turn on auto-update.

## To install

Pick the one that matches how you use Claude.

### A. Claude Code (desktop app Code tab, or the terminal): easiest

[![Download the skills (zip)](images/download-button.svg)](https://github.com/Jack-s-Urban-Meeting-Place/jump-claude-skills/archive/refs/heads/main.zip)

1. Click the green button above. You get `jump-claude-skills-main.zip` (about 7 MB).
2. Unzip it. **Windows:** right-click the zip → **Extract All…** → **Extract**. **Mac:** double-click it.
3. Open the unzipped folder and run the installer:
   - **Windows:** double-click **`install-windows.bat`**. If Windows shows "Windows protected your PC",
     click **More info** → **Run anyway**.
   - **Mac:** right-click **`install-mac.command`** → **Open** → **Open**.
4. Start a **new** Claude Code session. Try: *"Make the PLAY Button style docs for this project."*

> **Tip:** on Windows, double-clicking a zip only peeks inside it, and the installer can't find the
> skills from there. Extract it first (step 2).

To update later, download again and run the installer again.

### B. Claude Code, as a plugin (gets updates automatically)

Type these two lines into Claude Code, one at a time:

```
/plugin marketplace add Jack-s-Urban-Meeting-Place/jump-claude-skills
```

```
/plugin install jump-attractors@jump
```

Then start a new session. (Use A or B, not both, or you'll have two copies of each skill.)

### C. Claude on the web, or the Claude desktop app's Chat tab

1. Download the skill you want (click it, then the download icon on the right). **Don't unzip it.**
   - [`downloads/jump-attractor-docs.zip`](downloads/jump-attractor-docs.zip)
   - [`downloads/part-model-from-datasheet.zip`](downloads/part-model-from-datasheet.zip)
   - [`downloads/scan-object-from-photos.zip`](downloads/scan-object-from-photos.zip)
   - [`downloads/model-from-mesh.zip`](downloads/model-from-mesh.zip)
2. In Claude, go to **Settings → Capabilities → Skills** and click **Upload skill**. Choose the zip.
   Do it once for each zip.
3. Start a new chat and ask for "PLAY Button style docs".

Chat can write the README, BOM, wiring diagram and code, but the 3D viewer, breadboard checks and
part models work best in Claude Code, which can run Blender and the scripts and take screenshots.

## How to use it

Just describe your exhibit and ask. For example:

- *"We're making a pressure-pad floor game with an Arduino Uno. Make the JUMP Attractor docs."*
- *"Make a DigiKey parts list and wiring diagram for this, PLAY Button style."*
- *"Set this up like the PLAY Button."*
- *"Make a 3D model of the SparkFun ROB-11015 solenoid I can design a mount around."*
- *"Model every part in the BOM and check they all fit in the Hammond box."*
- *"Help me photo-scan this camera so I can design a clamp for it."*
- *"Turn this scan into clean shapes, and give me the Part Explorer so I can fix the sizes."*

Claude will ask for measurements and photos, then build the package one piece at a time. Expect a few
rounds: designs change midway, and the skill tells Claude to update every file when they do.

## What's in this repo

| File / folder | What it is |
|---|---|
| `plugins/jump-attractors/skills/jump-attractor-docs/` | **The docs skill.** `SKILL.md` is the instructions Claude reads; `references/` has the house rules and deeper how-tos; `assets/` has the page templates, logo and breadboard generator. |
| `plugins/jump-attractors/skills/model-from-mesh/` | **The clean-model skill.** `SKILL.md`; `scripts/` fits, builds and compares part files; `assets/` has the Part Explorer page. |
| `plugins/jump-attractors/skills/scan-object-from-photos/` | **The photo scan skill.** `SKILL.md` (the 6-step checklist); `assets/` has the photo mats to print and the photo guide pictures; `scripts/` has the setup and photo checks, the COLMAP scan, the low-poly model and the simple-shapes rebuild. |
| `plugins/jump-attractors/skills/part-model-from-datasheet/` | **The part model skill.** `SKILL.md`; `scripts/` has the Blender helpers, datasheet downloader, measuring, photo check, viewer packer and fit check; `examples/` has the worked solenoid. |
| `install-windows.bat`, `install-mac.command` | Copy every skill into your Claude Code skills folder (option A). |
| `.claude-plugin/marketplace.json`, `plugins/jump-attractors/.claude-plugin/plugin.json` | Let Claude Code install it as a plugin (option B). |
| `downloads/*.zip` | Ready-made zips for claude.ai, one per skill (option C). Rebuilt by `make_skill_zip.py`. |
| `AGENTS.md` | Notes for whoever (or whichever AI) changes this repo next. |

## Changing a skill

Edit the files in the skill folder, then run `python make_skill_zip.py` so the claude.ai zips match,
bump `version` in both `.json` files, and add a line to the History in `AGENTS.md`.
New JUMP skills are welcome: add each one as a new folder under `plugins/jump-attractors/skills/`.

## License and credit

Free and open source under the [MIT License](LICENSE).
Built with Claude Code 2.1.317 (model: Claude Opus 5.5).
