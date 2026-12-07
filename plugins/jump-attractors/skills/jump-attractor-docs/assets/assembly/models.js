// models.js
// ---------------------------------------------------------------------------
// Builds every 3D part of the project out of simple shapes (boxes, cylinders,
// flat outlines). No 3D files to load: each area of the exhibit is a small
// build function below, so you can change a size by editing a number.
//
// Units are INCHES. The wall is the flat plane z = 0. +z points out of the wall
// toward the visitor, +y is up, +x is to the right.
//
// New parts use their real datasheet sizes. Sizes marked MEASURED come from the
// site. Sizes marked approx are estimates from photos; fix them in SIZE when
// someone measures.
//
// Every shape gets mesh.userData.partId = an id from parts-data.js, which is
// how the viewer knows what you're pointing at.
//
// (Template from the jump-attractor-docs skill. Replace the example build
// functions with the real exhibit; keep the helpers.)
// ---------------------------------------------------------------------------

const Models = (function () {
  // ----- Sizes of the existing exhibit (inches) --------------------------------
  const SIZE = {
    frameW: 30, frameH: 30, frameDepth: 4,   // approx: example frame
  };

  // The project box: Hammond 1591D (real size). Center x, center y, and its back face z.
  const BOX = { x: 0, y: -6, length: 5.9, width: 3.15, height: 1.97, z0: 0.3 };
  const BOX_FLOOR_TOP = BOX.z0 + 0.08;
  const BOX_TOP = BOX.z0 + BOX.height;
  const BREADBOARD_TOP = BOX_FLOOR_TOP + 0.33;            // BB400 is 0.33" thick

  // How far each group of parts slides out in the exploded view (x, y, z in inches).
  // Every group named here is created automatically; wires refer to these names.
  const EXPLODE = {
    frame: [0, 0, 0], box: [0, 0, 4], boxContents: [0, 0, 7],
  };

  const groups = {};   // one THREE.Group per EXPLODE entry
  const wires = [];    // wires are rebuilt whenever the explode slider moves

  // ----- Small helpers -------------------------------------------------------

  function material(color, extra) {
    return new THREE.MeshStandardMaterial(Object.assign(
      { color: color, roughness: 0.55, metalness: 0.1 }, extra || {}));
  }

  // A see-through material (faces, shells, box walls). The viewer lets hovers
  // "pass through" anything with opacity under 0.6, so you can point at parts behind it.
  function seeThrough(color, opacity, extra) {
    return material(color, Object.assign(
      { transparent: true, opacity: opacity, depthWrite: false, side: THREE.DoubleSide }, extra || {}));
  }

  function addMesh(parent, geometry, mat, partId, x, y, z) {
    const mesh = new THREE.Mesh(geometry, mat);
    mesh.position.set(x || 0, y || 0, z || 0);
    mesh.userData.partId = partId;
    parent.add(mesh);
    return mesh;
  }

  // three.js cylinders stand along y; these turn them to lie along z or x.
  function cylinderZ(radius, length, segments) {
    return new THREE.CylinderGeometry(radius, radius, length, segments || 32).rotateX(Math.PI / 2);
  }
  function cylinderX(radius, length, segments) {
    return new THREE.CylinderGeometry(radius, radius, length, segments || 24).rotateZ(Math.PI / 2);
  }

  // Point at a distance and angle (degrees) from the center.
  function polar(radius, degrees) {
    const a = degrees * Math.PI / 180;
    return [radius * Math.cos(a), radius * Math.sin(a)];
  }

  // A flat outline from a list of [x, y] corners (use with ShapeGeometry or ExtrudeGeometry).
  function shapeFromPoints(points) {
    const shape = new THREE.Shape();
    shape.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) shape.lineTo(points[i][0], points[i][1]);
    shape.closePath();
    return shape;
  }

  // A flat ring (washer shape) lying in the wall's plane.
  function ringShape(outerR, innerR) {
    const ring = new THREE.Shape();
    ring.absarc(0, 0, outerR, 0, Math.PI * 2, false);
    const hole = new THREE.Path();
    hole.absarc(0, 0, innerR, 0, Math.PI * 2, true);
    ring.holes.push(hole);
    return ring;
  }

  // ----- The wall --------------------------------------------------------------

  function buildWall(scene) {
    // Only visible from the front, so you can orbit behind and look through it.
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(80, 64), material("#c9c9c2", { roughness: 0.95 }));
    wall.position.set(0, -6, -0.01);
    scene.add(wall);
  }

  // ----- Example: the existing frame (replace with the real exhibit) -----------

  function buildFrame(g) {
    addMesh(g, new THREE.BoxGeometry(SIZE.frameW, SIZE.frameH, 0.25), material("#56645b"), "frame", 0, 0, 0.125);
  }

  // ----- Project box (Hammond 1591D) ---------------------------------------------

  function buildBox(g) {
    const wallMat = function () { return seeThrough("#1a1a1a", 0.4); };
    const t = 0.08, L = BOX.length, W = BOX.width, H = BOX.height;
    const cz = BOX.z0 + H / 2;
    addMesh(g, new THREE.BoxGeometry(L, W, t), wallMat(), "box", BOX.x, BOX.y, BOX.z0 + t / 2);
    addMesh(g, new THREE.BoxGeometry(L, t, H), wallMat(), "box", BOX.x, BOX.y + W / 2 - t / 2, cz);
    addMesh(g, new THREE.BoxGeometry(L, t, H), wallMat(), "box", BOX.x, BOX.y - W / 2 + t / 2, cz);
    addMesh(g, new THREE.BoxGeometry(t, W, H), wallMat(), "box", BOX.x + L / 2 - t / 2, BOX.y, cz);
    addMesh(g, new THREE.BoxGeometry(t, W, H), wallMat(), "box", BOX.x - L / 2 + t / 2, BOX.y, cz);
    addMesh(g, new THREE.BoxGeometry(L, W, t), seeThrough("#1a1a1a", 0.12), "box", BOX.x, BOX.y, BOX.z0 + H - t / 2);
  }

  // ----- Inside the box: the breadboard -------------------------------------
  // Built from the SAME hole map as images/breadboard-layout.svg
  // (make_breadboard_diagram.py), so the 3D board matches it hole for hole.
  // Holes are named like the drawing: "c12" = row 12, column c;
  // "bottom-:17" = the bottom − rail beside row 17. If the layout changes,
  // change it in both places.
  const BB = { x: BOX.x - 0.4, y: BOX.y, length: 3.3, width: 2.1 };   // BB400, real size; rows run along x
  // A true top view (row 1 toward -x) has column J toward +y and A toward -y: BusBoard's datasheet.
  // Rails beside J: - outer, + inner. Rails beside A: - inner, + outer. Rail holes sit half a row along
  // (spots like "top-:11.5"), 25 per rail, none beside rows 6, 12, 18, 24, 30.
  const BB_COLUMNS = { j: 0.55, i: 0.45, h: 0.35, g: 0.25, f: 0.15, e: -0.15, d: -0.25, c: -0.35, b: -0.45, a: -0.55 };
  const BB_RAILS = { "top+": 0.80, "top-": 0.90, "bottom-": -0.80, "bottom+": -0.90 };
  const BB_RAIL_ROWS = [];
  for (let g = 0; g < 5; g++) for (let h = 0; h < 5; h++) BB_RAIL_ROWS.push(g * 6 + h + 1.5);

  function bbRowX(row) { return BB.x + (row - 15.5) * 0.1; }

  // World position of a breadboard hole, at the board's surface (or `lift` above it).
  function bbHole(spot, lift) {
    let row, y;
    if (spot.indexOf(":") >= 0) {
      const p = spot.split(":");
      y = BB_RAILS[p[0]]; row = Number(p[1]);
    } else {
      y = BB_COLUMNS[spot[0]]; row = Number(spot.slice(1));
    }
    return new THREE.Vector3(bbRowX(row), BB.y + y, BREADBOARD_TOP + (lift || 0));
  }

  // The same, as a wire point [group, x, y, z] for defineWires().
  function bbPoint(group, spot, lift) {
    const v = bbHole(spot, lift);
    return [group, v.x, v.y, v.z];
  }

  // The BB400's top: every hole where the drawing has it, rail stripes, row numbers.
  function breadboardTexture() {
    const scale = 200;                                    // pixels per inch
    const canvas = document.createElement("canvas");
    canvas.width = BB.length * scale; canvas.height = BB.width * scale;
    const c = canvas.getContext("2d");
    const px = function (xLocal) { return (xLocal + BB.length / 2) * scale; };
    const py = function (yLocal) { return (BB.width / 2 - yLocal) * scale; };
    c.fillStyle = "#f7f7f4"; c.fillRect(0, 0, canvas.width, canvas.height);
    c.fillStyle = "#e4e4de"; c.fillRect(0, py(0.08), canvas.width, 0.16 * scale);   // middle channel
    const ends = [px((1 - 15.5) * 0.1) - 10, px((30 - 15.5) * 0.1) + 10];
    [[0.97, "#222"], [0.73, "#d32f2f"], [-0.73, "#222"], [-0.97, "#d32f2f"]].forEach(function (stripe) {
      c.fillStyle = stripe[1]; c.fillRect(ends[0], py(stripe[0]) - 2, ends[1] - ends[0], 4);
    });
    c.fillStyle = "#55554f";
    for (let row = 1; row <= 30; row++) {
      Object.values(BB_COLUMNS).forEach(function (y) { c.fillRect(px((row - 15.5) * 0.1) - 4, py(y) - 4, 8, 8); });
    }
    BB_RAIL_ROWS.forEach(function (row) {
      Object.values(BB_RAILS).forEach(function (y) { c.fillRect(px((row - 15.5) * 0.1) - 4, py(y) - 4, 8, 8); });
    });
    c.fillStyle = "#888"; c.font = "16px Segoe UI, Arial"; c.textAlign = "center";
    [1, 5, 10, 15, 20, 25, 30].forEach(function (row) { c.fillText(String(row), px((row - 15.5) * 0.1), py(0.66)); });
    return new THREE.CanvasTexture(canvas);
  }

  // A thin rod from one point to another (resistor and diode leads).
  function addRod(g, partId, from, to, radius, mat) {
    const length = from.distanceTo(to);
    const mesh = addMesh(g, new THREE.CylinderGeometry(radius, radius, length, 8), mat, partId);
    mesh.position.copy(from).add(to).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), to.clone().sub(from).normalize());
    return mesh;
  }

  // A 1/4 W resistor (or a diode, with stripe = true) between two holes. Long spans lie flat;
  // short ones (like a pull-down to the rail) stand up with one lead bent over, as people build them.
  function axialPart(g, partId, fromSpot, toSpot, bodyColor, bands, stripe) {
    const lead = material("#bbb", { metalness: 0.6 });
    const a = bbHole(fromSpot), b = bbHole(toSpot);
    const span = a.distanceTo(b);
    let bodyFrom, bodyTo;
    if (span >= 0.35) {
      const lift = 0.1;
      const a2 = a.clone().setZ(a.z + lift), b2 = b.clone().setZ(b.z + lift);
      addRod(g, partId, a, a2, 0.012, lead); addRod(g, partId, b, b2, 0.012, lead); addRod(g, partId, a2, b2, 0.012, lead);
      const dir = b2.clone().sub(a2).normalize(), mid = a2.clone().add(b2).multiplyScalar(0.5);
      bodyFrom = mid.clone().addScaledVector(dir, -0.12); bodyTo = mid.clone().addScaledVector(dir, 0.12);
    } else {
      const top = a.clone().setZ(a.z + 0.38), over = b.clone().setZ(b.z + 0.38);
      addRod(g, partId, a, top, 0.012, lead); addRod(g, partId, top, over, 0.012, lead); addRod(g, partId, over, b, 0.012, lead);
      bodyFrom = a.clone().setZ(a.z + 0.06); bodyTo = a.clone().setZ(a.z + 0.3);
    }
    addRod(g, partId, bodyFrom, bodyTo, 0.05, material(bodyColor));
    const dir = bodyTo.clone().sub(bodyFrom).normalize();
    (bands || []).forEach(function (color, i) {
      const at = bodyFrom.clone().addScaledVector(dir, 0.05 + i * 0.045);
      addRod(g, partId, at, at.clone().addScaledVector(dir, 0.02), 0.053, material(color));
    });
    if (stripe) {                    // diode stripe at the "to" end (the + side)
      const at = bodyTo.clone().addScaledVector(dir, -0.05);
      addRod(g, partId, at, at.clone().addScaledVector(dir, 0.035), 0.053, material("#d7d9db", { metalness: 0.6 }));
    }
  }

  // A jumper wire (#14): straight up out of each hole, across, and down.
  function jumper(g, fromSpot, toSpot, color) {
    const a = bbHole(fromSpot), b = bbHole(toSpot);
    const curve = new THREE.CatmullRomCurve3([a, bbHole(fromSpot, 0.1), bbHole(toSpot, 0.1), b], false, "centripetal");
    addMesh(g, new THREE.TubeGeometry(curve, 24, 0.025, 6, false), material(color), "wire");
  }

  // EXAMPLE: the PLAY Button's breadboard. Replace with this project's layout, using exactly
  // the same hole names as images/make_breadboard_diagram.py.
  function buildBoxContents(g) {
    // #12 BB400 breadboard, 3.3" x 2.1" x 0.33"
    const white = material("#f7f7f4");
    const top = material("#ffffff", { map: breadboardTexture() });
    const bbMaterials = [white, white.clone(), white.clone(), white.clone(), top, white.clone()];
    const bb = new THREE.Mesh(new THREE.BoxGeometry(BB.length, BB.width, 0.33), bbMaterials);
    bb.position.set(BB.x, BB.y, BOX_FLOOR_TOP + 0.165);
    bb.userData.partId = "breadboard";
    g.add(bb);

    // Step 1. N: Arduino Nano, pins in columns g and c, rows 1-15, USB end past row 1.
    // Seen from above with the USB end at row 1, its D12...TX1 row is in column g (the F-J half, +y)
    // and its D13/A0-A7/5V row in column c (Arduino's datasheet A000005, page 9). The board is drawn
    // as a true top view (BusBoard's BB400 datasheet): with row 1 toward -x, column J is toward +y.
    // Its board is 1.7" long: about 0.2" past row 1 (USB end) and 0.1" past row 15.
    const nanoY = BB.y + (BB_COLUMNS.g + BB_COLUMNS.c) / 2;
    const nanoX = (bbRowX(1) - 0.2 + bbRowX(15) + 0.1) / 2;
    const pcbZ = BREADBOARD_TOP + 0.13;
    addMesh(g, new THREE.BoxGeometry(1.7, 0.7, 0.06), material("#1565c0"), "nano", nanoX, nanoY, pcbZ);
    addMesh(g, new THREE.BoxGeometry(0.32, 0.3, 0.16), material("#cfd3d6", { metalness: 0.6 }), "nano",
      bbRowX(1) - 0.12, nanoY, pcbZ + 0.11);
    addMesh(g, new THREE.BoxGeometry(0.3, 0.3, 0.05), material("#111"), "nano", bbRowX(9), nanoY, pcbZ + 0.055);
    for (const column of ["g", "c"]) {           // the two rows of header pins, in the holes
      addMesh(g, new THREE.BoxGeometry(1.5, 0.1, 0.1), material("#222"), "nano",
        bbRowX(8), BB.y + BB_COLUMNS[column], BREADBOARD_TOP + 0.05);
    }

    // Steps 2-3: power jumpers. Rail holes sit half a row along, so rail spots end in .5.
    jumper(g, "a12", "bottom+:11.5", "#d32f2f");       // Nano 5V (c12) -> bottom + rail (outer)
    jumper(g, "j12", "top-:11.5", "#222");              // Nano GND (g12) -> top - rail (outer)
    jumper(g, "top+:21.5", "bottom+:21.5", "#d32f2f");   // top + rail <-> bottom + rail

    // Step 4: 1 MΩ touch resistor, D8 to D4 (brown-black-green).
    axialPart(g, "r1m", "i5", "i9", "#d8c49a", ["#6d3b1f", "#111", "#2e8b3a", "#c9a227"]);
    // Step 5: the LED MOSFET's gate parts: 220 Ω from D3 (i10) to row 17, and a 10 kΩ pull-down from
    // the D3 row (j10) to the top - rail. The gate wire leaves from j17.
    axialPart(g, "r220", "i10", "i17", "#d8c49a", ["#c62828", "#c62828", "#6d3b1f", "#c9a227"]);
    axialPart(g, "r10k", "j10", "top-:10.5", "#d8c49a", ["#6d3b1f", "#111", "#ef6c00", "#c9a227"]);
    // Step 6: 220 Ω from D2 to the magnet MOSFET's gate row (red-red-brown).
    axialPart(g, "r220", "h11", "h18", "#d8c49a", ["#c62828", "#c62828", "#6d3b1f", "#c9a227"]);

    // Step 7: #2 magnet MOSFET (TO-220): legs in f18 (G), f19 (D), f20 (S), printed side toward the
    // middle channel and the metal tab toward the J side, so G-D-S run in increasing rows.
    // (Row 18, not 17: it's 4 rows wide and must clear the Nano's end.)
    const fetX = bbRowX(19), fetY = BB.y + BB_COLUMNS.f, bodyZ = BREADBOARD_TOP + 0.3;
    addMesh(g, new THREE.BoxGeometry(0.4, 0.18, 0.36), material("#151515"), "mosfet", fetX, fetY, bodyZ);
    addMesh(g, new THREE.BoxGeometry(0.4, 0.05, 0.5), material("#c9ccd0", { metalness: 0.6 }), "mosfet",
      fetX, fetY + 0.115, bodyZ + 0.07);
    for (const row of [18, 19, 20]) {
      const leg = bbHole("f" + row);
      addMesh(g, cylinderZ(0.015, 0.12, 6), material("#bbb", { metalness: 0.6 }), "mosfet", leg.x, leg.y, leg.z + 0.06);
    }

    // Step 8: 10 kΩ gate pull-down to the top - rail (brown-black-orange), and the source jumper.
    axialPart(g, "r10k", "j18", "top-:17.5", "#d8c49a", ["#6d3b1f", "#111", "#ef6c00", "#c9a227"]);
    jumper(g, "j20", "top-:20.5", "#222");

    // Step 9: #3 diode, plain end in the drain row (j19), striped end in the top + rail (the inner one).
    axialPart(g, "diode", "j19", "top+:19.5", "#151515", null, true);
  }

  // ----- Wires: rebuilt when the explode slider moves -------------------------
  // Each point is [group it moves with, x, y, z]. Add shrinkAt: 0..1 for a
  // heat-shrink sleeve at that point along the wire.

  // Route a wire the way a person would: up out of its hole, across to the board's near (top-rail, +y)
  // edge, along that edge, and out past one end of the board, so wires never cover the board itself.
  // (The example's parts are all on the F-J half, at the top in a true top view, so its wires leave
  // over the top rails.)
  // end: +1 = out past row 30, -1 = out past row 1 (the USB end). lane: keeps neighbouring wires apart.
  function fromBoard(spot, end, lane) {
    const h = bbHole(spot);
    const edgeY = BB.y + BB.width / 2 + 0.12 + lane * 0.07;
    const endX = end > 0 ? bbRowX(30) + 0.3 + lane * 0.07 : bbRowX(1) - 0.45 - lane * 0.07;
    return [
      ["boxContents", h.x, h.y, h.z], ["boxContents", h.x, h.y, h.z + 0.12],
      ["boxContents", h.x, edgeY, h.z + 0.12 + lane * 0.02], ["boxContents", endX, edgeY, h.z + 0.15 + lane * 0.02],
      ["boxContents", endX, edgeY - 0.4, h.z + 0.6],
    ];
  }

  // EXAMPLE wires. Every wire that leaves the breadboard starts at its exact hole via fromBoard().
  // Where a placed part is (its "at" in part-layout.js), so labels and wires can follow the parts.
  function placed(label) {
    const p = PART_LAYOUT.parts.find(function (part) { return part.label === label; });
    if (!p) throw new Error("part-layout.js has no part called '" + label + "'");
    return p.at;
  }

  function defineWires() {
    // With a "Wiring steps" page, every wire inside the box comes from wiring-data.js
    // (images/make_wiring_steps.py): the same list draws the steps, so they always agree.
    // Its junction (lever connector) spot is WIRING_DATA.junction.at, for the shape that marks it.
    const fromWiringSteps = (typeof WIRING_DATA !== "undefined" ? WIRING_DATA.wires : []).map(function (w) {
      return { part: "wire", color: w.color, radius: w.radius, points: w.points };
    });
    return [
      ...fromWiringSteps,
      { part: "wire", color: "#e08a00", radius: 0.05, shrinkAt: 0.9, points: [
        ...fromBoard("j9", -1, 0), ["box", BOX.x - 2.6, BOX.y + 0.6, BOX_TOP + 0.3], ["frame", 2, 4, 3]] },
    ];
  }

  function updateWires(amount) {
    for (const wire of wires) {
      const pts = wire.def.points.map(function (p) {
        const offset = EXPLODE[p[0]];
        return new THREE.Vector3(p[1] + offset[0] * amount, p[2] + offset[1] * amount, p[3] + offset[2] * amount);
      });
      const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
      wire.mesh.geometry.dispose();
      wire.mesh.geometry = new THREE.TubeGeometry(curve, 120, wire.def.radius, 8, false);
      if (wire.shrink) {
        wire.shrink.position.copy(curve.getPointAt(wire.def.shrinkAt));
        wire.shrink.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), curve.getTangentAt(wire.def.shrinkAt));
      }
    }
  }

  function buildWires(scene) {
    for (const def of defineWires()) {
      const mesh = addMesh(scene, new THREE.BufferGeometry(), material(def.color, { roughness: 0.6 }), def.part);
      mesh.userData.isWire = true;
      let shrink = null;
      if (def.shrinkAt) {
        shrink = addMesh(scene, new THREE.CylinderGeometry(def.radius * 1.9, def.radius * 1.9, 0.5, 12),
          material("#303030", { roughness: 0.8 }), "shrink");
      }
      wires.push({ def: def, mesh: mesh, shrink: shrink });
    }
  }

  // ----- Real part models (optional) -------------------------------------------
  // When the parts have real 3D models (part-model-from-datasheet skill), list where each
  // goes in part-layout.js and uncomment its two <script> lines in index.html: part-models.js
  // then adds them in build() below. Remove a part's simple-shape version from the build
  // functions above once its real model is in. Looks are optional, by part id:
  //   color / metalness / roughness, opacity under 0.6 for see-through (boxes, lids), and
  //   paint: function (x, y, z) in the STL's millimetres -> colour, to colour one model in pieces.
  const PART_LOOKS = {
    example: { color: "#b9bec4", metalness: 0.5, roughness: 0.4 },
  };

  // ----- Put it all together ---------------------------------------------------

  function build(scene) {
    for (const name of Object.keys(EXPLODE)) {
      groups[name] = new THREE.Group();
      groups[name].userData.explodeGroup = name;
      scene.add(groups[name]);
    }
    buildWall(scene);
    buildFrame(groups.frame);
    buildBox(groups.box);
    buildBoxContents(groups.boxContents);
    if (typeof PartModels !== "undefined") PartModels.placeAll(groups, PART_LOOKS);   // real part models, if any
    buildWires(scene);
    setExplode(0);
  }

  // amount: 0 = assembled, 1 = fully exploded.
  function setExplode(amount) {
    for (const name of Object.keys(EXPLODE)) {
      const o = EXPLODE[name];
      groups[name].position.set(o[0] * amount, o[1] * amount, o[2] * amount);
    }
    updateWires(amount);
  }

  return { build: build, setExplode: setExplode, groups: groups, SIZE: SIZE,
           helpers: { polar: polar, cylinderX: cylinderX, cylinderZ: cylinderZ, shapeFromPoints: shapeFromPoints, ringShape: ringShape } };
})();
