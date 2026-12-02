// step-converter.js
// ---------------------------------------------------------------------------
// Turns a CAD file (.step / .stp) into step-model-data.js, the file the 3D viewer
// loads. Used by step-converter.html (open it, choose the .step file, save the result).
//
// Why a converter: web browsers can't read STEP files, and a page opened by
// double-clicking can't load other files anyway. So we read the STEP once with
// OpenCascade (the free CAD engine many CAD programs use, here as occt-import-js),
// turn every solid into triangles, and save them as plain numbers in a .js file.
//
// What's kept for each solid: the name it has in the CAD file (shown when you point
// at it), which top-level group it's in (e.g. "Panel Bolts"), the assemblies it sits
// in, its colour, and its shape. Positions are squeezed into whole numbers (16-bit)
// inside each solid's own box, which keeps the file small but still accurate to a
// few hundredths of a mm.
//
// The saved file looks like: const STEP_MODEL = { file, paths, solids }
//   paths   every different assembly path, stored once (lists of names, outermost first)
//   solids  one entry per solid: { group, name, path (a number in paths), color [r,g,b],
//           min, max (its box in mm), pos (packed positions), idx (triangles), big }
//
// (Template from the jump-attractor-docs skill: copy it as-is. First used for the
// Laser Cube mount, 2026-12-02.)
// ---------------------------------------------------------------------------

/** How finely curved surfaces are cut into triangles. Smaller = smoother but bigger file. */
const STEP_DETAIL = {
  linearUnit: "millimeter",
  linearDeflectionType: "bounding_box_ratio",
  linearDeflection: 0.002,   // edge error as a share of each solid's size (0.002 = 0.2 %)
  angularDeflection: 0.6,    // radians between neighbouring triangles on curves
};

const OCCT_URL = "https://cdn.jsdelivr.net/npm/occt-import-js@0.0.23/dist/";

/** Loads the CAD engine (needs internet once, like three.js does). */
async function loadOcct() {
  if (typeof occtimportjs === "undefined") throw new Error("The CAD reader didn't load. Check the internet connection.");
  return occtimportjs({ locateFile: function (file) { return OCCT_URL + file; } });
}

/** Typed array -> base64 text, in chunks so big arrays don't overflow. */
function toBase64(typedArray) {
  const bytes = new Uint8Array(typedArray.buffer, typedArray.byteOffset, typedArray.byteLength);
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

/**
 * Reads the assembly tree straight from the STEP text: for every part name, the
 * names of the assemblies it sits in (outermost first). The CAD reader flattens
 * sub-assemblies, so without this a tooltip could only say "S107-496853" (a
 * maker's code); with it, it can say which board or assembly that piece belongs to.
 * Returns { partName: ["Top group", "ASM0004_ASM", ...] }.
 */
function stepAssemblyPaths(bytes) {
  const text = new TextDecoder("latin1").decode(bytes);
  const name = {}, formationOf = {}, productOf = {}, parentsOf = {};
  const entity = /#(\d+)\s*=\s*(PRODUCT|PRODUCT_DEFINITION_FORMATION\w*|PRODUCT_DEFINITION|NEXT_ASSEMBLY_USAGE_OCCURRENCE)\s*\(([\s\S]*?)\)\s*;/g;
  let m;
  while ((m = entity.exec(text))) {
    const id = m[1], args = m[3].replace(/\s+/g, " ");
    if (m[2] === "PRODUCT") {
      const q = /^'((?:[^']|'')*)'\s*,\s*'((?:[^']|'')*)'/.exec(args);
      if (q) name[id] = q[2] || q[1];
    } else if (m[2].indexOf("PRODUCT_DEFINITION_FORMATION") === 0) {
      const refs = args.match(/#\d+/g); if (refs) productOf[id] = refs[refs.length - 1].slice(1);
    } else if (m[2] === "PRODUCT_DEFINITION") {
      const ref = /#(\d+)/.exec(args); if (ref) formationOf[id] = ref[1];
    } else {
      const refs = args.match(/#\d+/g);
      if (refs && refs.length >= 2) (parentsOf[refs[1].slice(1)] = parentsOf[refs[1].slice(1)] || []).push(refs[0].slice(1));
    }
  }
  const nameOfDefinition = function (pd) { return name[productOf[formationOf[pd]]] || ""; };
  const paths = {};
  Object.keys(formationOf).forEach(function (pd) {
    const leaf = nameOfDefinition(pd);
    if (!leaf || paths[leaf]) return;
    const path = [];
    for (let p = parentsOf[pd] && parentsOf[pd][0], guard = 0; p && guard < 50; p = parentsOf[p] && parentsOf[p][0], guard++) {
      path.unshift(nameOfDefinition(p));
    }
    paths[leaf] = path.slice(1);   // drop the outermost (the whole assembly)
  });
  return paths;
}

/**
 * Reads the STEP bytes and returns the text of step-model-data.js.
 * `fileName` is only written into the file's header, so people know where it came from.
 */
async function convertStep(bytes, fileName) {
  const occt = await loadOcct();
  const assemblyPaths = stepAssemblyPaths(bytes);
  const pathList = [], pathIndex = {};   // each different path is stored once; solids point to it by number
  function pathNumber(partName) {
    const path = (assemblyPaths[partName] || []).slice(1);   // drop the top group (that's "group" below)
    const key = path.join("\u0001");
    if (!(key in pathIndex)) { pathIndex[key] = pathList.length; pathList.push(path); }
    return pathIndex[key];
  }
  const result = occt.ReadStepFile(bytes, STEP_DETAIL);
  if (!result.success) throw new Error("The CAD reader couldn't read this file.");

  // Which top-level group each solid belongs to: the children of the assembly's root.
  const groupOfMesh = {};
  function collect(node, group) {
    node.meshes.forEach(function (i) { groupOfMesh[i] = group; });
    node.children.forEach(function (child) { collect(child, group); });
  }
  let assembly = result.root;
  while (assembly.children.length === 1 && !assembly.meshes.length) assembly = assembly.children[0];
  assembly.children.forEach(function (child) { collect(child, child.name); });
  assembly.meshes.forEach(function (i) { groupOfMesh[i] = assembly.name; });

  let triangles = 0;
  const solids = result.meshes.map(function (mesh, i) {
    const p = mesh.attributes.position.array;
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let k = 0; k < p.length; k += 3) for (let j = 0; j < 3; j++) {
      if (p[k + j] < min[j]) min[j] = p[k + j];
      if (p[k + j] > max[j]) max[j] = p[k + j];
    }
    const packed = new Int16Array(p.length);
    for (let k = 0; k < p.length; k += 3) for (let j = 0; j < 3; j++) {
      const span = max[j] - min[j] || 1;
      packed[k + j] = Math.round(((p[k + j] - min[j]) / span) * 65535 - 32768);
    }
    const vertexCount = p.length / 3;
    const index = vertexCount < 65536 ? new Uint16Array(mesh.index.array) : new Uint32Array(mesh.index.array);
    triangles += index.length / 3;
    return {
      group: groupOfMesh[i] || "",
      name: mesh.name || "",
      path: pathNumber(mesh.name || ""),   // number in "paths": the assemblies this solid sits in
      color: (mesh.color || [0.7, 0.7, 0.7]).map(function (c) { return Math.round(c * 255); }),
      min: min.map(function (v) { return +v.toFixed(3); }),
      max: max.map(function (v) { return +v.toFixed(3); }),
      pos: toBase64(packed),
      idx: toBase64(index),
      big: index instanceof Uint32Array,
    };
  });

  const header =
    "// step-model-data.js: the CAD model for the 3D viewer, made by step-converter.html.\n" +
    "// Don't edit by hand: change the CAD file and convert it again.\n" +
    "// From: " + fileName + "   Made: " + new Date().toISOString().slice(0, 10) +
    "   Solids: " + solids.length + "   Triangles: " + triangles + "\n" +
    "// Units: millimetres, in the CAD file's own axes (models.js turns them into the viewer's inches).\n";
  return { text: header + "const STEP_MODEL = " + JSON.stringify({ file: fileName, paths: pathList, solids: solids }) + ";\n",
           solids: solids.length, triangles: triangles };
}
