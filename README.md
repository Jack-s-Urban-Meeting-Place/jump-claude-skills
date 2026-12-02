# JUMP Claude skills

Shared [Claude Code](https://claude.com/claude-code) skills for the team at
[Jack's Urban Meeting Place (JUMP)](https://jumpboise.org/) in Boise.

Right now there's one: **JUMP Attractor docs** (`jump-attractor-docs`). It teaches Claude to make the
full documentation package we use for our interactive exhibits ("JUMP Attractors"), first made for the
PLAY Button:

1. A plain-language **README** with a big download button and numbered build steps.
2. **AGENTS.md** hand-off notes with a History table, so the next person (or AI) can pick it up.
3. A numbered **parts list (BOM)** with DigiKey part numbers, and a CSV you can upload to DigiKey's cart.
4. A numbered **wiring diagram**. The same numbers appear on every part in every file.
5. An exact **breadboard layout** with a click-through, step-by-step build page.
6. An interactive **3D assembly viewer** (hover any part for its name and part number, pull it apart,
   see through it), plus an `index.html` that opens it. If the project has a CAD file (.step), the
   viewer can show the real design, down to every screw, with a name for each piece.
7. A **Location** button in the viewer: a 3D map of the JUMP campus block with a pin showing where the
   exhibit is.

It also carries **JUMP's house rules** for every project: MIT license, beginner-readable code, plain
language, the JUMP logo on every page, and checks before anything goes on GitHub. You can read them in
[house-rules.md](plugins/jump-attractors/skills/jump-attractor-docs/references/house-rules.md).

## To install

Pick the one that matches how you use Claude.

### A. Claude Code (desktop app Code tab, or the terminal): easiest

[![Download the skill (zip)](images/download-button.svg)](https://github.com/Jack-s-Urban-Meeting-Place/jump-claude-skills/archive/refs/heads/main.zip)

1. Click the green button above. You get `jump-claude-skills-main.zip` (about 0.3 MB).
2. Unzip it. **Windows:** right-click the zip → **Extract All…** → **Extract**. **Mac:** double-click it.
3. Open the unzipped folder and run the installer:
   - **Windows:** double-click **`install-windows.bat`**. If Windows shows "Windows protected your PC",
     click **More info** → **Run anyway**.
   - **Mac:** right-click **`install-mac.command`** → **Open** → **Open**.
4. Start a **new** Claude Code session. Try: *"Make the PLAY Button style docs for this project."*

> **Tip:** on Windows, double-clicking a zip only peeks inside it, and the installer can't find the
> skill from there. Extract it first (step 2).

To update later, download again and run the installer again.

### B. Claude Code, as a plugin (gets updates automatically)

Type these two lines into Claude Code, one at a time:

```
/plugin marketplace add Jack-s-Urban-Meeting-Place/jump-claude-skills
```

```
/plugin install jump-attractors@jump
```

Then start a new session. (Use A or B, not both, or you'll have two copies of the skill.)

### C. Claude on the web, or the Claude desktop app's Chat tab

1. Download [`downloads/jump-attractor-docs.zip`](downloads/jump-attractor-docs.zip) (click it, then
   the download icon on the right). **Don't unzip this one.**
2. In Claude, go to **Settings → Capabilities → Skills** and click **Upload skill**. Choose the zip.
3. Start a new chat and ask for "PLAY Button style docs".

Chat can write the README, BOM, wiring diagram and code, but the 3D viewer and breadboard checks work
best in Claude Code, which can run them and take screenshots.

## How to use it

Just describe your exhibit and ask. For example:

- *"We're making a pressure-pad floor game with an Arduino Uno. Make the JUMP Attractor docs."*
- *"Make a DigiKey parts list and wiring diagram for this, PLAY Button style."*
- *"Set this up like the PLAY Button."*

Claude will ask for measurements and photos, then build the package one piece at a time. Expect a few
rounds: designs change midway, and the skill tells Claude to update every file when they do.

## What's in this repo

| File / folder | What it is |
|---|---|
| `plugins/jump-attractors/skills/jump-attractor-docs/` | **The skill itself.** `SKILL.md` is the instructions Claude reads; `references/` has the house rules and deeper how-tos; `assets/` has the page templates, logo and breadboard generator. |
| `install-windows.bat`, `install-mac.command` | Copy the skill into your Claude Code skills folder (option A). |
| `.claude-plugin/marketplace.json`, `plugins/jump-attractors/.claude-plugin/plugin.json` | Let Claude Code install it as a plugin (option B). |
| `downloads/jump-attractor-docs.zip` | Ready-made zip for claude.ai (option C). Rebuilt by `make_skill_zip.py`. |
| `AGENTS.md` | Notes for whoever (or whichever AI) changes this repo next. |

## Changing the skill

Edit the files in the skill folder, then run `python make_skill_zip.py` so the claude.ai zip matches,
bump `version` in both `.json` files, and add a line to the History in `AGENTS.md`.
New JUMP skills are welcome: add each one as a new folder under `plugins/jump-attractors/skills/`.

## License and credit

Free and open source under the [MIT License](LICENSE).
Built with Claude Code 2.1.317 (model: Claude Opus 5.5).
