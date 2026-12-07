# Wiring diagram (images/wiring-diagram.svg)

Hand-written SVG, so anyone can edit it as text. No drawing tool or library. The PLAY Button's
`images/wiring-diagram.svg` is the reference; copy its `<style>` block and helpers.

## Conventions

- White background, title top-left, `viewBox` sized to fit (grow the height rather than cramming).
- Wire colors by class: `.touch` orange (sensing), `.sig` blue (control), `.vplus` red (+5 V),
  purple `#8e24aa` for a second supply voltage (+12 V), `.gnd` black. Thicker stroke (5) for
  high-current wires.
- Dots where wires join; a small arc "hop" where wires cross without joining.
- **BOM badges:** a black circle with white number next to every new part:
  `<g class="badge"><circle cx=".." cy=".." r="11"/><text x=".." y="..+4">7</text></g>`.
  Hardware-store parts can use the same badge with "H2".
- A dashed rounded rectangle shows what lives on the breadboard / inside the project box, labeled with
  those parts' badges.
- Existing equipment the project must not wire into (Crestron, building systems) gets a green dashed box
  that says "NO wires connected" or explains how it's connected.
- Short plain-language notes at the bottom (wire gauge, where the fuse goes, which way the diode stripe
  points), then a legend row that includes "# = number in BOM.md".
- When a sub-circuit would need long crossing wires, draw it as its own labeled section ("LED control")
  and use text labels like "from Nano D10" instead of a wire across the page.

## Check it

Render with headless Edge (see verification.md), read the PNG, and fix overlaps, text running off the edge,
and labels sitting on top of wires before showing it.

# Breadboard layout (images/breadboard-layout.svg)

When the build uses a breadboard, also make an exact hole-by-hole layout: the board seen from above, every
row and column labeled, the microcontroller's pins named in place, each resistor, jumper and part drawn in
its actual holes, wires that leave the board labeled with where they go, and a numbered build order.

- Generate it with a script rather than by hand (400 holes): copy `assets/images/make_breadboard_diagram.py`
  into the project's `images/`, change its LAYOUT section (pin names, NANO_ROWS, JUMPERS, RESISTORS, the
  MOSFET/diode positions, OFF_BOARD wires, BUILD_STEPS) and run it. Note in AGENTS.md that the SVG is generated.
- **Pick the microcontroller pins for the layout, not the other way round.** Pins are just numbers in
  the settings file, so choose the ones at the end of the Nano nearest the free rows (on a Nano with its USB
  at row 1: D2–D8 sit at rows 5–11). Then a resistor can reach straight from a pin row into a part's row
  (0.4–0.6" span) and no long jumpers are needed. Put series and pull-down resistors for off-board parts at
  those parts, not on the breadboard. Feed the supply into the rails nearest the high-current parts.
  Count the jumpers and aim for the fewest and shortest; report the before/after.
- Planning rules: draw a true top view (BB400, row 1 on the left: column J at the top, rail holes at half
  rows, - outer and + inner beside J, - inner and + outer beside A: check the maker's photo). Put the Nano
  across the channel (columns g and c: its D12...TX1 row in g, its D13/A0-A7/5V row in c, with USB at
  row 1), give each sub-circuit
  its own block of rows, run pull-downs and returns straight to the nearer rail, and keep any high current
  off the breadboard. Add a "check: row X column Y must be pin Z" line so a mirrored board gets caught.
- Render and look for overlapping labels; move badges and labels into clear space (a short leader line helps).
- Add it to the viewer's header (`#breadboard`) and to the README under Wiring.
- **Interactive in the viewer:** the generator wraps every part in `<g class="bb-part" data-step data-name>`
  (plus a `<title>` for a plain hover label when the SVG is opened on its own) and every build-list step in
  `<g class="bb-step" data-step data-text>`. Give every new part a step number and a plain-language name.
  Wires get an invisible 14 px outline so they're easy to point at. `update_docs.py` packs the SVG into
  `docs-data.js` (INTERACTIVE_SVGS), and the generator runs it after redrawing. The viewer then shows hover
  tooltips and ◀ Back / Next ▶ buttons (and ← → keys) that place the parts one step at a time, highlighting the
  current step on the board and in the list. `?doc=breadboard&step=4` opens a given step (handy for screenshots).
- **Make the 3D breadboard match it exactly.** In models.js, build the box contents from the same hole names
  (`bbHole("i5")`, `bbHole("top-:17.5")`): a canvas texture of the real hole grid, the Nano on its pin rows,
  `axialPart()` for resistors and diodes (flat when the span is at least 0.35", standing with one bent lead
  when shorter), `jumper()` for on-board wires, and `fromBoard()` so outside wires leave from their exact
  hole and run along the board's edge instead of over it. Add a top-down camera button to compare it with
  the 2D layout. The PLAY Button's models.js has all of these helpers to copy.
