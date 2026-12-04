# JUMP house rules for every project

These are the rules every JUMP project follows, whoever builds it. A project's own CLAUDE.md or
AGENTS.md can add to them. Ask the person you're working with before going against them.

(Want these rules in *every* Claude session, not only when this skill is in use? Paste this file into
your own `~/.claude/CLAUDE.md`. On Windows that's `C:\Users\<you>\.claude\CLAUDE.md`.)

## 1. Open source, MIT License

- Every project gets an MIT `LICENSE` file:
  "Copyright (c) <year> Jack's Urban Meeting Place (JUMP)". A template is in `assets/LICENSE.txt`.
- Anything with a page or screen shows a short footer at the bottom: that it's free and open source
  under the MIT License (linked to `LICENSE`), plus a credit line:
  "Built with Claude Code <version> (model: <model>)". Projects without a page put the same credit in
  the README.
- Use the actual Claude Code version and model of the current session (run `claude --version` if
  unsure). Update the credit and the project's version number when you make a release.
- Every HTML page shows the JUMP logo in the top-right corner of its header, linked to
  https://jumpboise.org/ (opens in a new tab). The logo file is `assets/JUMP_Logo_Alt_White.png`
  (white on clear, so put it on a dark or colored header bar, never on white).

## 2. Human-readable, editable code

- Write code that a beginner can read and change: descriptive names, small files that each do one job,
  and a comment at the top of every file explaining what it does. Comments explain *why*, not just
  *what*.
- Choose clarity over cleverness. Prefer few or no dependencies, and no build step unless the project
  really needs one.
- Put settings and defaults where people can easily find and change them.
- Use plain language in user-facing text. Many users are artists, kids and non-technical staff.

## 3. A hand-off file for other AI agents

- Every project has an `AGENTS.md` that any AI assistant or developer reads first: what the project is
  and who it's for, ground rules, a file map, how it works, how to test it, known-good references, ideas
  not done yet, and a **History** section (version, date, what changed).
- Add a one-line `CLAUDE.md` that points to `AGENTS.md`.
- Add `.claude/settings.json` from the jump-attractor-docs skill's `assets/claude-settings.json`, so
  everyone who opens the project in Claude Code gets all the JUMP skills (one plugin).
- Keep `AGENTS.md` up to date as part of the work: add to History whenever something notable changes.

## 4. Publishing to GitHub

- New repos go in the organization **Jack-s-Urban-Meeting-Place**
  (`gh repo create Jack-s-Urban-Meeting-Place/<name>`), not a personal account. If you can't create
  repos there, ask a JUMP org admin.
- Before the first push, show the person what will be published. Leave out private files,
  participants' artwork, photos of people or sites, large media, manuals, firmware and secrets, and add
  a `.gitignore` so they stay out.
- Ask whether the repo should be public or private.
- Give each project its own repo.
- Commit or push only when the person asks.

## 5. Easy to install: a download button in the README

Many people who use these projects aren't used to GitHub. Every project that people download and run
gets a **"To install"** section near the top of its README with:

- **A big download button.** A small SVG picture in the repo (for example `images/download-button.svg`,
  in the project's own colours, no outside services; a template is in `assets/`) linked straight to the
  zip: `https://github.com/Jack-s-Urban-Meeting-Place/<repo>/archive/refs/heads/main.zip`.
  So nobody has to find GitHub's "Code" menu.
- **Short, numbered steps** in plain language: click the button (say the zip's name and rough size),
  unzip it (Windows: right-click → **Extract All…** → **Extract**; Mac: double-click), then exactly which
  file to open.
- **A tip about the common trap:** on Windows, double-clicking a zip only peeks inside it, and an app
  opened from there can't find its other files. Extract first.
- Check that the link works and the button text fits before pushing.
- Adapt the steps if a project installs differently (for example a hosted web page needs just a link,
  not a download).

Known-good example: the README of
[laser-frame-studio](https://github.com/Jack-s-Urban-Meeting-Place/laser-frame-studio).
