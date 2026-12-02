// models.js (made from the skill's models-from-cad.js template)
// ---------------------------------------------------------------------------
// Builds the 3D model of the exhibit from its real CAD file, instead of from
// simple shapes like the plain models.js template does.
//
// How it fits together:
//   1. The CAD assembly (a .step / .stp file) is turned into step-model-data.js
//      by step-converter.html. That file holds every solid's shape, name, colour
//      and the group it's in, but knows nothing about our parts list.
//   2. This file turns that data back into 3D shapes and decides, for every solid:
//        - which BOM part it belongs to (partId, from parts-data.js)  -> PART_RULES
//        - what to call it when you point at it (its sub-part name)    -> NICE_NAMES
//        - whether it fades in x-ray mode (an outer case or cover)     -> CASE_GROUPS
//        - how far it slides out with the "Pull apart" slider           -> EXPLODE
//
// Viewer axes, in INCHES: +y is up, +x is to the right, +z points toward the
// visitor. CAD files are usually in millimetres, often with z up, so every point
// is turned with cadToViewer() below.
//
// (Template from the jump-attractor-docs skill. Rename it to models.js. The
// settings below are filled in with the Laser Cube mount as a worked example:
// replace them with your own CAD file's group names and your parts-data.js ids.)
// ---------------------------------------------------------------------------

const Models = (function () {
  // ========================= SETTINGS: change these ===========================

  const CAD_UNITS_TO_INCHES = 1 / 25.4;   // the converter always saves millimetres

  // Which way is "up" in the CAD file? Most CAD programs (SolidWorks, Fusion, Onshape)
  // use z up; some use y up. Turn the model until it stands upright and faces you.
  // Use a turn (swap two axes and flip one sign), never a plain swap: a plain swap
  // is a mirror image, and screw threads and text would come out backwards.
  function cadToViewer(x, y, z) {
    const s = CAD_UNITS_TO_INCHES;
    return [-x * s, z * s, y * s];       // z up in CAD (Laser Cube). For y up use: [x * s, y * s, z * s]
  }

  // ----- Which BOM part each solid belongs to ---------------------------------
  // Keys are the TOP-LEVEL group names in the CAD file (the first level under the
  // whole assembly). The value is a part id from parts-data.js, or a function of
  // the solid's own CAD name, for a group that holds several BOM parts.
  // Don't know the group names yet? Leave this empty, open the viewer, and press
  // F12: the Console lists every group with its solid count and example names.
  const PART_RULES = {
    // Example (Laser Cube mount): one group, one part...
    "7.5W Ultra": "lasercube",
    "AL Panel": "panel",
    "Beam": "beam",
    // ...and one group split into two parts by the solid's name (McMaster numbers here).
    "AL Panel Bolts": function (name) { return /98687A134/.test(name) ? "panelWashers" : "thumbScrews"; },
  };

  // Where solids go that no rule above claims. "" = leave them out (and list them
  // in the Console so you can add a rule). Set it to a part id to show them anyway.
  const DEFAULT_PART = "";

  // ----- How far each part slides out with "Pull apart" (inches, x y z) -------
  // One entry per part id. Parts not listed here stay put.
  // Example (Laser Cube): the mount stacks up from the beam, so things move up and out.
  const EXPLODE = {
    beam: [0, 0, 0],
    panel: [0, -2.5, 0], panelWashers: [0, -4.5, 0], thumbScrews: [0, -6, 0],
    lasercube: [0, 10, 0],
  };

  // ----- How parts look ---------------------------------------------------------
  // Colours come from the CAD file. Change shine per part here (0 = matte paint or
  // wood, higher = bare metal). Parts not listed use LOOK_DEFAULT.
  const LOOK_DEFAULT = { roughness: 0.5, metalness: 0.25 };
  const LOOK = {
    beam: { roughness: 0.8, metalness: 0 },   // example: the painted steel beam
  };

  // ----- See-through outer case in x-ray mode ---------------------------------
  // For a bought device with a CAD model (a projector, a speaker, a controller box),
  // the solids nearly as big as the whole device in at least two directions are its
  // outer case. Name the device's top-level CAD group here and those pieces fade in
  // x-ray mode, so you can see the boards and parts inside. [] = none.
  // (A whole BOM part that should fade, like a cover plate, goes in XRAY_PARTS in
  // viewer.js instead.)
  const CASE_GROUPS = ["7.5W Ultra"];
  const CASE_SHARE = 0.7;   // "nearly as big" = more than 70 % of the device's size

  // ----- Friendlier names for what you point at ------------------------------
  // The tooltip shows the BOM part's name, then the exact piece under the pointer,
  // e.g. "Galvo scanner › S107-496853". CAD names are often codes or another
  // language; put better names here. Keys match the START of the CAD name.
  // "" hides a name (use it when the BOM name already says it).
  const NICE_NAMES = [
    // Examples (Laser Cube: many of its CAD names are Chinese words in pinyin).
    ["LC_GAL", "Galvo scanner (the mirrors that steer the beam)"],
    ["5W_ESP32", "ESP32 control board"],
    ["XIAKETI", "Lower case"],
    ["HEX_SOCKET", "Screw"],
  ];
  // CAD names that say nothing useful on their own (ASM0004, PRT0033, S107-496853…).
  // These are skipped when building the tooltip's sub-part name.
  const MEANINGLESS = /^(ASM\d+|PRT\d+|Part\d+|Body\d+|S\d+(-\d+)?|\d+|)(_ASM)*$/i;

  // ======================= end of settings ===================================

  /** A CAD name -> a friendly name, or "" when it says nothing useful. */
  function niceName(cadName) {
    const found = NICE_NAMES.find(function (pair) { return cadName.indexOf(pair[0]) === 0; });
    if (found) return found[1];
    // McMaster-Carr parts are named "<number>_<description>" (e.g. 92545A159_Knurled-Head
    // Thumb Screw): show the description and keep the number for ordering.
    const mcmaster = /^(\d{3,5}[A-Z]\d{2,4})_(.*)$/.exec(cadName);
    if (mcmaster) return mcmaster[2].replace(/ \(\d+\)$/, "") + " (McMaster " + mcmaster[1] + ")";
    return MEANINGLESS.test(cadName) ? "" : cadName;
  }

  /** "Galvo scanner › S107-496853": the nearest named assembly, then the piece itself. */
  function subPartName(solid) {
    if (solid.name === solid.group) return "";   // a one-piece part: the BOM name says it all
    const path = STEP_MODEL.paths[solid.path] || [];
    let assembly = "";
    for (let i = path.length - 1; i >= 0 && !assembly; i--) assembly = niceName(path[i]);
    const own = niceName(solid.name);
    if (own && assembly && own !== assembly) return assembly + " › " + own;
    return own || (assembly ? assembly + " › " + (solid.name || "part") : solid.name);
  }

  /** Which part id a solid belongs to, following PART_RULES. */
  function partIdOf(solid) {
    const rule = PART_RULES[solid.group];
    const id = typeof rule === "function" ? rule(solid.name) : rule;
    return id || DEFAULT_PART;
  }

  // ----- Turning the packed data back into shapes ------------------------------

  function fromBase64(text, ArrayType) {
    const raw = atob(text);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return new ArrayType(bytes.buffer);
  }

  // The converter stored each corner as a whole number from -32768 to 32767 inside
  // the solid's own box (min..max); this undoes that, then turns it into viewer inches.
  function geometryOf(solid) {
    const packed = fromBase64(solid.pos, Int16Array);
    const positions = new Float32Array(packed.length);
    for (let k = 0; k < packed.length; k += 3) {
      const cad = [0, 1, 2].map(function (j) {
        return solid.min[j] + ((packed[k + j] + 32768) / 65535) * (solid.max[j] - solid.min[j]);
      });
      const v = cadToViewer(cad[0], cad[1], cad[2]);
      positions[k] = v[0]; positions[k + 1] = v[1]; positions[k + 2] = v[2];
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geometry.setIndex(new THREE.BufferAttribute(fromBase64(solid.idx, solid.big ? Uint32Array : Uint16Array), 1));
    geometry.computeVertexNormals();
    geometry.computeBoundingBox();
    return geometry;
  }

  // Materials are shared by solids of the same colour within one BOM part (a bought
  // device can have hundreds of pieces in a few colours). Never across parts: the
  // viewer lights up a part by changing its materials, and that must not light up
  // other parts too.
  const materials = {};
  function materialFor(color, partId) {
    const key = partId + ":" + color.join(",");
    if (!materials[key]) {
      const look = LOOK[partId] || LOOK_DEFAULT;
      materials[key] = new THREE.MeshStandardMaterial({
        color: new THREE.Color(color[0] / 255, color[1] / 255, color[2] / 255),
        roughness: look.roughness, metalness: look.metalness,
        side: THREE.DoubleSide,   // CAD faces sometimes point the wrong way; draw both sides
      });
    }
    return materials[key];
  }

  // The outer case of each CASE_GROUPS device: its solids nearly as big as the whole
  // device in at least two directions.
  function findCaseSolids(solids) {
    const found = new Set();
    CASE_GROUPS.forEach(function (groupName) {
      const inGroup = solids.filter(function (s) { return s.group === groupName; });
      const box = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
      inGroup.forEach(function (s) {
        for (let j = 0; j < 3; j++) { box.min[j] = Math.min(box.min[j], s.min[j]); box.max[j] = Math.max(box.max[j], s.max[j]); }
      });
      inGroup.forEach(function (s) {
        let big = 0;
        for (let j = 0; j < 3; j++) if ((s.max[j] - s.min[j]) > CASE_SHARE * (box.max[j] - box.min[j])) big++;
        if (big >= 2) found.add(s);
      });
    });
    return found;
  }

  /** Lists the CAD file's top-level groups in the Console, to help write PART_RULES. */
  function reportGroups(solids, unclaimed) {
    const byGroup = {};
    solids.forEach(function (s) {
      const g = byGroup[s.group] = byGroup[s.group] || { solids: 0, examples: [] };
      g.solids++;
      if (g.examples.length < 3 && s.name && g.examples.indexOf(s.name) < 0) g.examples.push(s.name);
    });
    console.info("CAD groups in " + STEP_MODEL.file + " (use these names in PART_RULES):");
    console.table(byGroup);
    if (unclaimed.size) console.warn("No BOM part for these CAD groups, so they aren't shown: " + Array.from(unclaimed).join(", "));
  }

  // ----- Put it all together ---------------------------------------------------

  const groups = {};   // one THREE.Group per part id; "Pull apart" moves these

  function groupFor(scene, partId) {
    if (!groups[partId]) {
      groups[partId] = new THREE.Group();
      groups[partId].userData.explodeGroup = partId;
      scene.add(groups[partId]);
    }
    return groups[partId];
  }

  function build(scene) {
    if (typeof STEP_MODEL === "undefined") {
      console.warn("step-model-data.js is missing: open step-converter.html to make it.");
      return;
    }
    const solids = STEP_MODEL.solids;
    const caseSolids = findCaseSolids(solids);
    const unclaimed = new Set();

    solids.forEach(function (solid) {
      const partId = partIdOf(solid);
      if (!partId) { unclaimed.add(solid.group || "(no group)"); return; }
      const isCase = caseSolids.has(solid);
      // Case pieces get their own material: x-ray fades it, and only it.
      const shared = materialFor(solid.color, partId);
      const mesh = new THREE.Mesh(geometryOf(solid), isCase ? shared.clone() : shared);
      mesh.userData.partId = partId;
      mesh.userData.subName = subPartName(solid);   // shown under the part name when you point at it
      mesh.userData.cadName = solid.name;           // shown in the details panel when you click
      if (isCase) mesh.userData.xray = true;        // viewer.js fades these in x-ray mode
      groupFor(scene, partId).add(mesh);
    });

    reportGroups(solids, unclaimed);
    setExplode(0);
  }

  // amount: 0 = assembled, 1 = fully pulled apart.
  function setExplode(amount) {
    for (const name of Object.keys(groups)) {
      const o = EXPLODE[name] || [0, 0, 0];
      groups[name].position.set(o[0] * amount, o[1] * amount, o[2] * amount);
    }
  }

  return { build: build, setExplode: setExplode, groups: groups };
})();
