// part-explorer.js
// ---------------------------------------------------------------------------
// The Part Explorer page: shows each modelled part as its simple shapes (boxes,
// cylinders, holes), lets you click a shape and type real measurements, and
// saves the part file back. Copy it as-is (from the model-from-mesh skill).
//
// The parts come from part-primitives-data.js (update_parts.py packs every
// models/<name>-primitives.json, plus its scan). Sizes are millimetres, Z up,
// the same as the part file; the page can show them in inches.
//
// Saving: Edge and Chrome can write straight into the project's models folder
// (you pick the folder once; the browser asks permission). Other browsers
// download the edited part file instead: put it in models/ in place of the old one.
// After saving, run update_parts.py to rebuild the STL and this page's data.
//
// Web address options (handy for screenshots): ?part=<name>&select=<shape id>&units=mm
// ---------------------------------------------------------------------------

(function () {
  const viewEl = document.getElementById("view");
  if (typeof THREE === "undefined" || !THREE.OrbitControls) {
    viewEl.innerHTML = '<p class="load-error">The 3D library could not load. This page needs an internet connection once.</p>';
    return;
  }
  if (typeof PART_PRIMITIVES === "undefined" || !Object.keys(PART_PRIMITIVES.parts).length) {
    viewEl.innerHTML = '<p class="load-error">No parts yet. Run <code>update_parts.py models</code> ' +
      "(model-from-mesh skill) to make <code>part-primitives-data.js</code>, then reload.</p>";
    return;
  }

  // ----- Settings ------------------------------------------------------------------
  const COLOURS = { box: "#c9ced6", cylinder: "#9fb3c8", hole: "#d84a3a", selected: "#ffb300", scan: "#7a8a80" };
  // Where a number comes from. SCAN, CALIPER and GUESS for scanned parts; DRAWING, SCALED and PHOTO are the
  // part-model-from-datasheet tags (written on the drawing; measured off it; measured on a product photo).
  const TAGS = ["SCAN", "CALIPER", "DRAWING", "SCALED", "PHOTO", "GUESS"];
  const NEW_CYLINDER = { diameter: 6.35, length: 19.05 };   // mm: a 1/4 in x 3/4 in pin, when you add one

  const params = new URLSearchParams(location.search);
  let units = params.get("units") || remembered("units") || "in";
  const partNames = Object.keys(PART_PRIMITIVES.parts);
  let partName = partNames.includes(params.get("part")) ? params.get("part") : partNames[0];
  let part = null;              // the part being edited (a copy of its part file)
  let selected = null;          // the selected shape's id
  let undo = [];                // earlier versions of the part, for Undo
  let dirty = false;            // changed since the last save
  let folder = null;            // the models folder, once picked (Edge/Chrome)

  function remembered(key) { try { return localStorage.getItem("part-explorer-" + key); } catch (e) { return null; } }
  function remember(key, value) { try { localStorage.setItem("part-explorer-" + key, value); } catch (e) { /* fine */ } }

  // ----- Units: the part file is in mm; the page can show inches ----------------------
  const toShown = function (mm) { return units === "in" ? mm / 25.4 : mm; };
  const fromShown = function (v) { return units === "in" ? v * 25.4 : v; };
  const shownText = function (mm) { return toShown(mm).toFixed(units === "in" ? 3 : 2); };

  // ----- Scene ------------------------------------------------------------------------
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#e9eee6");
  const camera = new THREE.PerspectiveCamera(35, 1, 0.5, 20000);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  viewEl.appendChild(renderer.domElement);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a80, 0.85));
  const sun = new THREE.DirectionalLight(0xffffff, 0.8);
  sun.position.set(200, 400, 300);
  scene.add(sun);
  const controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  // The part file is Z up; three.js is Y up. One turned group holds everything.
  const root = new THREE.Group();
  root.rotation.x = -Math.PI / 2;
  scene.add(root);
  let meshes = [];              // one per shape, with userData.id
  let scanMesh = null;

  function unpack(text, Type) {
    const bytes = Uint8Array.from(atob(text), function (ch) { return ch.charCodeAt(0); });
    return new Type(bytes.buffer);
  }

  function material(colour, opacity) {
    const see = opacity < 1;
    return new THREE.MeshStandardMaterial({ color: colour, roughness: 0.6, metalness: 0.1, transparent: see,
      opacity: opacity, depthWrite: !see, side: see ? THREE.DoubleSide : THREE.FrontSide });
  }

  // One shape as a three.js mesh, in the part file's millimetres.
  function shapeMesh(s) {
    const seeThrough = document.getElementById("seeThrough").checked;
    let geometry, colour = COLOURS[s.type], opacity = seeThrough ? 0.45 : 1;
    if (s.type === "box") {
      geometry = new THREE.BoxGeometry(s.size[0], s.size[1], s.size[2]);
      geometry.translate(s.centre[0], s.centre[1], s.centre[2]);
    } else {
      // Cylinders and holes: from the base, along the axis, for the length.
      geometry = new THREE.CylinderGeometry(s.diameter / 2, s.diameter / 2, s.length, 48);   // stands along Y
      if (s.axis === "x") geometry.rotateZ(-Math.PI / 2);
      if (s.axis === "z") geometry.rotateX(Math.PI / 2);
      const k = "xyz".indexOf(s.axis);
      const middle = s.base.slice();
      middle[k] += s.direction * s.length / 2;
      geometry.translate(middle[0], middle[1], middle[2]);
      if (s.type === "hole") opacity = 0.55;
    }
    const mesh = new THREE.Mesh(geometry, material(s.id === selected ? COLOURS.selected : colour, opacity));
    if (s.type === "hole") mesh.renderOrder = 2;
    mesh.userData.id = s.id;
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 30),
      new THREE.LineBasicMaterial({ color: s.id === selected ? "#8a5a00" : "#55606a" }));
    mesh.add(edges);
    return mesh;
  }

  function drawShapes() {
    meshes.forEach(function (m) { root.remove(m); m.geometry.dispose(); });
    meshes = part.shapes.map(shapeMesh);
    meshes.forEach(function (m) { root.add(m); });
  }

  function drawScan() {
    if (scanMesh) { root.remove(scanMesh); scanMesh.geometry.dispose(); scanMesh = null; }
    const scan = PART_PRIMITIVES.parts[partName].scan;
    if (!scan || !document.getElementById("showScan").checked) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(unpack(scan.positions, Float32Array), 3));
    g.setIndex(new THREE.BufferAttribute(unpack(scan.indices, Uint32Array), 1));
    g.computeVertexNormals();
    scanMesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: COLOURS.scan, transparent: true, opacity: 0.22,
      depthWrite: false, side: THREE.DoubleSide }));
    scanMesh.renderOrder = 3;
    root.add(scanMesh);
  }

  function frameCamera() {
    const box = new THREE.Box3();
    meshes.forEach(function (m) { box.expandByObject(m); });
    const size = box.getSize(new THREE.Vector3()).length() || 50;
    const middle = box.getCenter(new THREE.Vector3());
    controls.target.copy(middle);
    camera.position.copy(middle).add(new THREE.Vector3(0.9, 0.7, 1.1).multiplyScalar(size * 1.1));
    camera.near = size / 100;
    camera.far = size * 50;
    camera.updateProjectionMatrix();
  }

  function resize() {
    const w = viewEl.clientWidth, h = viewEl.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(viewEl);

  (function frame() {
    controls.update();
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  })();

  // ----- Pointing and clicking ---------------------------------------------------------
  const tooltip = document.getElementById("tooltip");
  const raycaster = new THREE.Raycaster(), mouse = new THREE.Vector2();
  function shapeUnder(event) {
    const rect = renderer.domElement.getBoundingClientRect();
    mouse.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(mouse, camera);
    const hit = raycaster.intersectObjects(meshes, false)[0];
    return hit ? shapeById(hit.object.userData.id) : null;
  }
  renderer.domElement.addEventListener("pointermove", function (event) {
    const s = shapeUnder(event);
    if (!s) { tooltip.hidden = true; return; }
    tooltip.textContent = s.name + " (" + s.type + ")";
    tooltip.style.left = (event.clientX + 14) + "px";
    tooltip.style.top = (event.clientY + 14) + "px";
    tooltip.hidden = false;
  });
  renderer.domElement.addEventListener("pointerleave", function () { tooltip.hidden = true; });
  let downAt = null;
  renderer.domElement.addEventListener("pointerdown", function (e) { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", function (e) {
    if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;   // a drag, not a click
    const s = shapeUnder(e);
    select(s ? s.id : null);
  });

  function shapeById(id) { return part.shapes.find(function (s) { return s.id === id; }); }

  // ----- Changing the part --------------------------------------------------------------
  function change(fn) {
    undo.push(JSON.stringify(part));
    fn();
    dirty = true;
    drawShapes();
    drawLists();
    drawEditor();
    setStatus("Not saved yet.", false);
  }

  // A number someone typed is a measurement: tag it CALIPER unless it already says DRAWING.
  function measured(tags, key, index) {
    const now = index === undefined ? tags[key] : tags[key][index];
    const next = now === "DRAWING" ? "DRAWING" : "CALIPER";
    if (index === undefined) tags[key] = next; else tags[key][index] = next;
  }

  function nextId(type) {
    let n = 1;
    while (shapeById(type + " " + n)) n++;
    return type + " " + n;
  }

  function convert(s, type) {
    // box -> cylinder/hole: along the box's longest side, as wide as its narrower sides.
    if (s.type === "box" && type !== "box") {
      // Along the way it sticks out of the part (fit_primitives.py notes it), from the face it grows
      // out of; otherwise along its longest side.
      const out = s.sticks_out || "+" + "xyz"[s.size.indexOf(Math.max.apply(null, s.size))];
      const k = "xyz".indexOf(out[1]), direction = out[0] === "-" ? -1 : 1;
      const base = s.centre.slice();
      base[k] -= direction * s.size[k] / 2;
      const others = s.size.filter(function (_, i) { return i !== k; });
      let length = s.size[k];
      if (s.sticks_out) {          // its box reached 1 mm into the part to join it: start at the face instead
        base[k] += direction * 1.0;
        length -= 1.0;
      }
      return { id: nextId(type), type: type, name: s.name, axis: "xyz"[k], direction: direction, base: base,
               diameter: Math.min.apply(null, others), length: length, attached: true,
               tags: { diameter: "GUESS", length: "GUESS", base: "GUESS" } };
    }
    if (s.type !== "box" && type === "box") {
      const k = "xyz".indexOf(s.axis);
      const centre = s.base.slice();
      centre[k] += s.direction * s.length / 2;
      const size = [s.diameter, s.diameter, s.diameter];
      size[k] = s.length;
      return { id: nextId("box"), type: "box", name: s.name, centre: centre, size: size, fillets: {},
               tags: { size: ["GUESS", "GUESS", "GUESS"], centre: "GUESS", fillets: "GUESS" } };
    }
    const copy = JSON.parse(JSON.stringify(s));     // cylinder <-> hole: same numbers
    copy.type = type;
    copy.id = nextId(type);
    return copy;
  }

  // ----- The lists on the left ---------------------------------------------------------
  function drawLists() {
    const partList = document.getElementById("partList");
    partList.innerHTML = "";
    partNames.forEach(function (name) {
      const b = document.createElement("button");
      b.textContent = name;
      b.className = name === partName ? "active" : "";
      b.onclick = function () { if (name !== partName && confirmLeave()) openPart(name); };
      partList.appendChild(b);
    });
    const shapeList = document.getElementById("shapeList");
    shapeList.innerHTML = "";
    part.shapes.forEach(function (s) {
      const b = document.createElement("button");
      b.innerHTML = '<span class="kind ' + s.type + '"></span>' + escapeHtml(s.name);
      b.className = s.id === selected ? "active" : "";
      b.onclick = function () { select(s.id); };
      shapeList.appendChild(b);
    });
  }

  function escapeHtml(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }

  // ----- The editor on the right -------------------------------------------------------
  function numberRow(label, mm, onSet, tagSelect) {
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = "<label>" + label + "</label>";
    const input = document.createElement("input");
    input.type = "number";
    input.step = units === "in" ? "0.001" : "0.01";
    input.value = shownText(mm);
    input.onchange = function () {
      const v = parseFloat(input.value);
      if (!isNaN(v)) onSet(fromShown(v));
    };
    row.appendChild(input);
    const unit = document.createElement("span");
    unit.className = "unit";
    unit.textContent = units;
    row.appendChild(unit);
    if (tagSelect) row.appendChild(tagSelect);
    return row;
  }

  function tagSelect(tags, key, index) {
    const sel = document.createElement("select");
    const now = index === undefined ? tags[key] : tags[key][index];
    sel.className = "tag " + now;
    sel.title = "Where this number comes from";
    // A tag this page doesn't know is shown as itself, not swapped for another one.
    (TAGS.indexOf(now) >= 0 || !now ? TAGS : TAGS.concat([now])).forEach(function (t) {
      const o = document.createElement("option");
      o.value = o.textContent = t;
      o.selected = t === now;
      sel.appendChild(o);
    });
    sel.onchange = function () {
      change(function () { if (index === undefined) tags[key] = sel.value; else tags[key][index] = sel.value; });
    };
    return sel;
  }

  function drawEditor() {
    const ed = document.getElementById("editor");
    ed.innerHTML = "";
    const s = selected ? shapeById(selected) : null;
    const top = document.createElement("div");
    top.innerHTML = "<h2>" + escapeHtml(part.part) + "</h2>";
    ed.appendChild(top);
    if (!s) {
      const p = document.createElement("p");
      p.className = "note";
      p.textContent = "Click a shape in the picture or the list to change its sizes. " +
        "Type what your calipers say; the model changes as you type.";
      ed.appendChild(p);
    } else {
      const nameRow = document.createElement("div");
      nameRow.className = "row";
      nameRow.innerHTML = "<label>Name</label>";
      const name = document.createElement("input");
      name.type = "text";
      name.value = s.name;
      name.onchange = function () { change(function () { s.name = name.value.trim() || s.name; }); };
      nameRow.appendChild(name);
      ed.appendChild(nameRow);

      const typeRow = document.createElement("div");
      typeRow.className = "row";
      typeRow.innerHTML = "<label>Shape</label>";
      const type = document.createElement("select");
      ["box", "cylinder", "hole"].forEach(function (t) {
        const o = document.createElement("option");
        o.value = t;
        o.textContent = { box: "box", cylinder: "cylinder (adds)", hole: "round hole (cuts)" }[t];
        o.selected = t === s.type;
        type.appendChild(o);
      });
      type.onchange = function () {
        change(function () {
          const i = part.shapes.indexOf(s);
          part.shapes[i] = convert(s, type.value);
          selected = part.shapes[i].id;
        });
      };
      typeRow.appendChild(type);
      ed.appendChild(typeRow);

      if (s.type === "box") boxEditor(ed, s); else roundEditor(ed, s);

      const actions = document.createElement("div");
      actions.className = "buttons";
      const del = button("Delete this shape", "danger", function () {
        change(function () { part.shapes.splice(part.shapes.indexOf(s), 1); selected = null; });
      });
      actions.appendChild(del);
      ed.appendChild(actions);
    }

    const add = document.createElement("div");
    add.className = "buttons";
    add.appendChild(button("Add a cylinder", "", function () { addShape("cylinder"); }));
    add.appendChild(button("Add a hole", "", function () { addShape("hole"); }));
    add.appendChild(button("Add a box", "", function () { addShape("box"); }));
    ed.appendChild(add);

    const file = document.createElement("div");
    file.className = "buttons";
    const save = button(window.showDirectoryPicker ? "Save to the models folder" : "Save (download the part file)", "main", savePart);
    save.disabled = !dirty;
    file.appendChild(save);
    const back = button("Undo", "", function () {
      if (!undo.length) return;
      part = JSON.parse(undo.pop());
      if (selected && !shapeById(selected)) selected = null;
      dirty = true;
      drawShapes(); drawLists(); drawEditor();
    });
    back.disabled = !undo.length;
    file.appendChild(back);
    if (window.showDirectoryPicker) file.appendChild(button("Load the latest from the folder", "", loadFromFolder));
    ed.appendChild(file);

    const status = document.createElement("div");
    status.id = "status";
    ed.appendChild(status);
    setStatus(statusText, statusSaved);

    const note = document.createElement("p");
    note.className = "note";
    note.innerHTML = "Tags say where each number comes from: SCAN (the photo scan, about 1 mm), CALIPER (measured " +
      "on the real part), DRAWING (written on the maker's drawing), SCALED (measured off the drawing's picture, about " +
      "0.3 mm), PHOTO (measured on a product photo) or GUESS. Typing a number tags it CALIPER. Rounded edges aren't " +
      "drawn here; the STL has them.";
    ed.appendChild(note);
  }

  function boxEditor(ed, s) {
    const names = ["Width (X)", "Depth (Y)", "Height (Z)"];
    const anchors = s._anchor || (s._anchor = ["middle", "middle", "low"]);
    for (let k = 0; k < 3; k++) {
      ed.appendChild(numberRow(names[k], s.size[k], function (v) {
        change(function () {
          const old = s.size[k];
          s.size[k] = Math.max(0.1, v);
          // Keep the chosen side where it is while the size changes.
          if (anchors[k] === "low") s.centre[k] += (s.size[k] - old) / 2;
          if (anchors[k] === "high") s.centre[k] -= (s.size[k] - old) / 2;
          measured(s.tags, "size", k);
        });
      }, tagSelect(s.tags, "size", k)));
      const keep = document.createElement("div");
      keep.className = "row";
      keep.innerHTML = '<label class="note">keeps</label>';
      const sel = document.createElement("select");
      [["low", ["left side", "back side", "bottom"][k]], ["middle", "middle"], ["high", ["right side", "front side", "top"][k]]]
        .forEach(function (a) {
          const o = document.createElement("option");
          o.value = a[0];
          o.textContent = a[1];
          o.selected = anchors[k] === a[0];
          sel.appendChild(o);
        });
      sel.onchange = function () { anchors[k] = sel.value; };
      keep.appendChild(sel);
      ed.appendChild(keep);
    }
    const c = document.createElement("details");
    c.innerHTML = "<summary>Where it is (middle)</summary>";
    ["X", "Y", "Z"].forEach(function (axis, k) {
      c.appendChild(numberRow("Middle " + axis, s.centre[k], function (v) {
        change(function () { s.centre[k] = v; measured(s.tags, "centre"); });
      }, k === 0 ? tagSelect(s.tags, "centre") : null));
    });
    ed.appendChild(c);
    const edges = Object.keys(s.fillets || {});
    const f = document.createElement("details");
    f.innerHTML = "<summary>Rounded edges (" + edges.length + ")</summary>";
    const all = edges.length ? edges.reduce(function (a, e) { return a + s.fillets[e]; }, 0) / edges.length : 0;
    f.appendChild(numberRow("All of them", all, function (v) {
      change(function () {
        if (!edges.length && v > 0) {    // none yet: round the four upright edges
          ["-X-Y", "-X+Y", "+X-Y", "+X+Y"].forEach(function (e) { s.fillets[e] = v; });
        } else edges.forEach(function (e) { if (v > 0) s.fillets[e] = v; else delete s.fillets[e]; });
        measured(s.tags, "fillets");
      });
    }, tagSelect(s.tags, "fillets")));
    edges.forEach(function (e) {
      f.appendChild(numberRow("Edge " + e, s.fillets[e], function (v) {
        change(function () { if (v > 0) s.fillets[e] = v; else delete s.fillets[e]; measured(s.tags, "fillets"); });
      }));
    });
    ed.appendChild(f);
  }

  function roundEditor(ed, s) {
    ed.appendChild(numberRow("Diameter", s.diameter, function (v) {
      change(function () { s.diameter = Math.max(0.1, v); measured(s.tags, "diameter"); });
    }, tagSelect(s.tags, "diameter")));
    ed.appendChild(numberRow(s.type === "hole" ? "Depth" : "Length", s.length, function (v) {
      change(function () { s.length = Math.max(0.1, v); measured(s.tags, "length"); });   // the base stays put
    }, tagSelect(s.tags, "length")));
    const dir = document.createElement("div");
    dir.className = "row";
    dir.innerHTML = "<label>Points</label>";
    const sel = document.createElement("select");
    ["+x", "-x", "+y", "-y", "+z", "-z"].forEach(function (d) {
      const o = document.createElement("option");
      o.value = d;
      o.textContent = { "+x": "right (+X)", "-x": "left (-X)", "+y": "back (+Y)", "-y": "front (-Y)", "+z": "up (+Z)", "-z": "down (-Z)" }[d];
      o.selected = d === (s.direction > 0 ? "+" : "-") + s.axis;
      sel.appendChild(o);
    });
    sel.onchange = function () { change(function () { s.axis = sel.value[1]; s.direction = sel.value[0] === "+" ? 1 : -1; }); };
    dir.appendChild(sel);
    ed.appendChild(dir);
    const where = document.createElement("details");
    where.innerHTML = "<summary>Where its base is (the end that stays put)</summary>";
    ["X", "Y", "Z"].forEach(function (axis, k) {
      where.appendChild(numberRow("Base " + axis, s.base[k], function (v) {
        change(function () { s.base[k] = v; measured(s.tags, "base"); });
      }, k === 0 ? tagSelect(s.tags, "base") : null));
    });
    ed.appendChild(where);
  }

  function button(text, kind, fn) {
    const b = document.createElement("button");
    b.className = "btn " + kind;
    b.textContent = text;
    b.onclick = fn;
    return b;
  }

  function addShape(type) {
    change(function () {
      const near = selected ? shapeById(selected) : null;
      const at = near ? (near.centre || near.base).slice() : [0, 0, 0];
      let s;
      if (type === "box") {
        s = { id: nextId("box"), type: "box", name: "new box", centre: at, size: [10, 10, 10], fillets: {},
              tags: { size: ["GUESS", "GUESS", "GUESS"], centre: "GUESS", fillets: "GUESS" } };
      } else {
        s = { id: nextId(type), type: type, name: "new " + type, axis: "x", direction: 1, base: at,
              diameter: NEW_CYLINDER.diameter, length: NEW_CYLINDER.length, attached: true,
              tags: { diameter: "GUESS", length: "GUESS", base: "GUESS" } };
      }
      part.shapes.push(s);
      selected = s.id;
    });
  }

  function select(id) {
    selected = id;
    drawShapes();
    drawLists();
    drawEditor();
  }

  // ----- Saving ----------------------------------------------------------------------------
  // The same layout fit_primitives.py writes: one shape per line, so the file reads like a list.
  function partText(p) {
    const head = {};
    Object.keys(p).forEach(function (k) { if (k !== "shapes") head[k] = p[k]; });
    const shapes = p.shapes.map(function (s) {
      const copy = {};
      Object.keys(s).forEach(function (k) { if (k[0] !== "_") copy[k] = s[k]; });    // _anchor is the page's own
      ["centre", "size", "base"].forEach(function (k) { if (copy[k]) copy[k] = copy[k].map(round2); });
      ["diameter", "length"].forEach(function (k) { if (copy[k] !== undefined) copy[k] = round2(copy[k]); });
      return "    " + JSON.stringify(copy);
    });
    return JSON.stringify(head, null, 2).slice(0, -2) + ',\n  "shapes": [\n' + shapes.join(",\n") + "\n  ]\n}\n";
  }
  function round2(v) { return Math.round(v * 100) / 100; }

  let statusText = "", statusSaved = false;
  function setStatus(text, saved) {
    statusText = text; statusSaved = saved;
    const el = document.getElementById("status");
    if (!el) return;
    el.innerHTML = text || "No changes yet.";
    el.className = saved ? "saved" : "";
  }

  const fileName = function () { return PART_PRIMITIVES.parts[partName].file; };
  const rebuildHint = function () {
    return "To rebuild the STL and this page, run <code>python update_parts.py " + PART_PRIMITIVES.folder +
      "</code> (model-from-mesh skill), or ask Claude to.";
  };

  async function savePart() {
    const text = partText(part);
    if (window.showDirectoryPicker) {
      try {
        if (!folder) folder = await window.showDirectoryPicker({ id: "jump-models", mode: "readwrite" });
        let handle;
        try {
          handle = await folder.getFileHandle(fileName());
        } catch (e) {
          if (!confirm(fileName() + " isn't in the folder you picked. Make a new one there?\n" +
                       "(Choose Cancel, then pick the project's " + PART_PRIMITIVES.folder + " folder instead.)")) {
            folder = null;
            return;
          }
          handle = await folder.getFileHandle(fileName(), { create: true });
        }
        const writer = await handle.createWritable();
        await writer.write(text);
        await writer.close();
        dirty = false;
        undo = [];
        drawEditor();
        setStatus("Saved " + escapeHtml(folder.name + "/" + fileName()) + ". " + rebuildHint(), true);
        return;
      } catch (e) {
        if (e.name === "AbortError") return;          // the person closed the folder picker
        console.warn("Saving to the folder didn't work, downloading instead:", e);
      }
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    a.download = fileName();
    a.click();
    dirty = false;
    drawEditor();
    setStatus("Downloaded " + escapeHtml(fileName()) + ". Put it in the project's <b>" + PART_PRIMITIVES.folder +
      "</b> folder in place of the old one. " + rebuildHint(), true);
  }

  async function loadFromFolder() {
    try {
      if (!folder) folder = await window.showDirectoryPicker({ id: "jump-models", mode: "readwrite" });
      const file = await (await folder.getFileHandle(fileName())).getFile();
      const latest = JSON.parse(await file.text());
      if (dirty && !confirm("Throw away the changes you haven't saved?")) return;
      part = latest;
      undo = [];
      dirty = false;
      selected = null;
      drawShapes(); drawLists(); drawEditor();
      setStatus("Loaded the latest " + escapeHtml(fileName()) + " from " + escapeHtml(folder.name) + ".", true);
    } catch (e) {
      if (e.name !== "AbortError") setStatus("Couldn't read " + escapeHtml(fileName()) + " from that folder.", false);
    }
  }

  function confirmLeave() { return !dirty || confirm("You have changes that aren't saved. Leave them?"); }
  window.addEventListener("beforeunload", function (e) { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

  // ----- Start ---------------------------------------------------------------------------
  function openPart(name) {
    partName = name;
    part = JSON.parse(JSON.stringify(PART_PRIMITIVES.parts[name].part));
    selected = null;
    undo = [];
    dirty = false;
    statusText = "";
    // Parts written from a datasheet have no scan: don't offer to show one.
    document.getElementById("showScan").parentElement.hidden = !PART_PRIMITIVES.parts[name].scan;
    drawShapes();
    drawScan();
    drawLists();
    drawEditor();
    frameCamera();
  }

  const unitsEl = document.getElementById("units");
  unitsEl.value = units;
  unitsEl.onchange = function () { units = unitsEl.value; remember("units", units); drawEditor(); };
  document.getElementById("showScan").onchange = drawScan;
  document.getElementById("seeThrough").onchange = drawShapes;

  // For Claude and other scripts that drive the page: read the part as it is now.
  window.PartExplorer = { part: function () { return JSON.parse(JSON.stringify(part)); },
                          text: function () { return partText(part); }, select: select };

  resize();
  openPart(partName);
  if (params.get("select")) select(params.get("select"));
})();
