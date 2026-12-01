# AGENTS.md: jump-claude-skills

Read this first if you're an AI assistant or developer changing this repo.

## What this is and who it's for

A Claude Code plugin marketplace for **JUMP (Jack's Urban Meeting Place)** in Boise. It shares the
`jump-attractor-docs` skill with JUMP staff so anyone can make the documentation package for an
interactive exhibit ("JUMP Attractor"): README with download button, AGENTS.md, numbered DigiKey BOM +
cart CSV, numbered SVG wiring diagram, breadboard trio (exact layout, step-by-step page, matching 3D),
and a three.js assembly viewer. Many users are artists and non-technical staff, so install steps and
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
| `plugins/jump-attractors/skills/jump-attractor-docs/SKILL.md` | The skill instructions |
| `.../jump-attractor-docs/references/` | house-rules.md, bom.md, wiring-diagram.md, verification.md |
| `.../jump-attractor-docs/assets/` | Templates: assembly viewer, top-level index.html, breadboard generator, logo, download button, gitignore, LICENSE |
| `install-windows.bat`, `install-mac.command` | Copy the skill to `~/.claude/skills/` |
| `make_skill_zip.py` → `downloads/jump-attractor-docs.zip` | Zip for claude.ai upload |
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
- README style: https://github.com/Jack-s-Urban-Meeting-Place/laser-frame-studio

## Ideas not done yet

- Publish to the JUMP organization's plugin catalog in claude.ai, so staff can find it without GitHub.
- More skills (exhibit maintenance logs, project write-ups) as new folders under `skills/`.

## History

| Version | Date | What changed |
|---|---|---|
| 1.0.0 | 2026-12-01 | First shareable version. Skill copied from the PLAY Button session; personal paths removed; JUMP house rules bundled as `references/house-rules.md`; installers, plugin marketplace and claude.ai zip added. |
