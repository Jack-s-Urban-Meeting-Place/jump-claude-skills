// part-models.js
// ---------------------------------------------------------------------------
// Puts REAL part models (STL files made by the part-model-from-datasheet skill)
// into the 3D viewer, instead of simple boxes and cylinders.
//
// Three files work together:
//   part-models-data.js  the shapes, packed from models/*-mm.stl by pack_for_viewer.py
//                        (made by a script: never edit it by hand)
//   part-layout.js       WHERE each part goes and which way it faces. You edit this.
//                        check_fit.py reads the same file, so the fit check and the
//                        viewer can never disagree.
//   this file            reads both and adds the parts to the scene (copy it as-is)
//
// models.js calls PartModels.placeAll(groups, PART_LOOKS) in its build().
// If part-models-data.js or part-layout.js isn't loaded, nothing happens, so
// projects without part models aren't affected.
//
// "turn" says which STL axis becomes which viewer axis, written as the viewer's
// "x,y,z": for example "X,Z,-Y" means viewer x = STL X, viewer y (up) = STL Z,
// viewer z = minus STL Y. Part models are in millimetres; the viewer is in inches.
// ---------------------------------------------------------------------------

const PartModels = (function () {
  const MM = 1 / 25.4;   // millimetres -> inches

  function unpack(text, Type) {   // base64 text -> typed array (packed by pack_for_viewer.py)
    const bytes = Uint8Array.from(atob(text), function (ch) { return ch.charCodeAt(0); });
    return new Type(bytes.buffer);
  }

  function turnMatrix(spec) {
    const rows = spec.split(",").map(function (s) {
      s = s.trim();
      const row = [0, 0, 0];
      row["XYZ".indexOf(s.replace("-", "").toUpperCase())] = s[0] === "-" ? -1 : 1;
      return row;
    });
    return new THREE.Matrix4().set(...rows[0], 0, ...rows[1], 0, ...rows[2], 0, 0, 0, 0, 1);
  }

  // One part's shape, turned and scaled to inches.
  // paint (optional): function (x, y, z) in STL millimetres -> a colour, asked once per triangle
  // (at its middle). Lets one model show its plastic, metal and board in different colours.
  function geometry(name, turn, paint) {
    const m = PART_MODELS[name];
    const positions = unpack(m.positions, Float32Array), indices = unpack(m.indices, Uint32Array);
    const corners = new Float32Array(indices.length * 3);   // one corner per triangle point: crisp edges
    indices.forEach(function (p, i) { corners.set(positions.subarray(p * 3, p * 3 + 3), i * 3); });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(corners, 3));
    if (paint) {
      const colours = new Float32Array(corners.length), c = new THREE.Color();
      for (let i = 0; i < corners.length; i += 9) {
        const mid = [0, 1, 2].map(function (k) { return (corners[i + k] + corners[i + 3 + k] + corners[i + 6 + k]) / 3; });
        c.set(paint(mid[0], mid[1], mid[2]));
        for (let k = 0; k < 9; k += 3) colours.set([c.r, c.g, c.b], i + k);
      }
      g.setAttribute("color", new THREE.BufferAttribute(colours, 3));
    }
    g.applyMatrix4(turnMatrix(turn || "X,Y,Z")).scale(MM, MM, MM);
    g.computeVertexNormals();
    return g;
  }

  // Add every part in PART_LAYOUT to its explode group.
  // looks = { partId: { color, metalness, roughness, opacity, paint } } from models.js (all optional).
  // An opacity under 0.6 makes the part see-through, like a box or a lid.
  function placeAll(groups, looks) {
    if (typeof PART_MODELS === "undefined" || typeof PART_LAYOUT === "undefined") return [];
    const placed = [];
    PART_LAYOUT.parts.forEach(function (p) {
      if (!PART_MODELS[p.model]) {
        console.warn("part-layout.js: no model called '" + p.model + "' in part-models-data.js (" + p.label + ")");
        return;
      }
      const look = (looks || {})[p.partId] || {};
      const see = look.opacity !== undefined && look.opacity < 1;
      const mat = new THREE.MeshStandardMaterial({
        color: look.paint ? "#ffffff" : (look.color || "#d9d9d6"),
        roughness: look.roughness !== undefined ? look.roughness : 0.55,
        metalness: look.metalness !== undefined ? look.metalness : 0.1,
        vertexColors: !!look.paint,
        transparent: see, opacity: see ? look.opacity : 1, depthWrite: !see,
        side: see ? THREE.DoubleSide : THREE.FrontSide,
      });
      const mesh = new THREE.Mesh(geometry(p.model, p.turn, look.paint), mat);
      mesh.position.set(p.at[0], p.at[1], p.at[2]);
      mesh.userData.partId = p.partId;
      mesh.userData.realModel = p.model;   // which model this is, for anyone inspecting the scene
      if (see) mesh.userData.xray = true;
      (groups[p.group] || Object.values(groups)[0]).add(mesh);
      placed.push(mesh);
    });
    return placed;
  }

  return { MM: MM, turnMatrix: turnMatrix, geometry: geometry, placeAll: placeAll };
})();
