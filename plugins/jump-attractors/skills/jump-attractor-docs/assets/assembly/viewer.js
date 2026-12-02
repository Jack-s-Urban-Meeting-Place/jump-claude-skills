// viewer.js
// ---------------------------------------------------------------------------
// Runs the 3D assembly page: sets up the camera and mouse controls, builds the
// models (models.js), and handles pointing at parts, the parts list, the
// explode slider, and the view buttons. Part names come from parts-data.js.
//
// Works with both kinds of models.js: parts built from simple shapes, or parts
// made from a CAD file (models-from-cad.js). For CAD models it also uses three
// optional tags that models.js puts on a shape (plain-shape models simply don't
// set them, and nothing changes):
//   mesh.userData.subName  the exact piece under the pointer, shown under the part name
//   mesh.userData.cadName  that piece's name in the CAD file, shown when you click it
//   mesh.userData.xray     true = fades in x-ray mode (e.g. a bought device's outer case)
// ---------------------------------------------------------------------------

(function () {
  const viewerEl = document.getElementById("viewer");
  if (typeof THREE === "undefined" || !THREE.OrbitControls) {
    viewerEl.innerHTML = '<p class="load-error">The 3D library could not load. This page needs an internet ' +
      'connection to fetch it. Check the connection and reload.</p>';
    return;
  }

  // ----- Settings you might want to change -----
  const HIGHLIGHT_COLOR = "#ffb300";
  const START_VIEW = "angle";
  const VIEWS = {   // camera position and the point it looks at, in inches
    front: { camera: [0, -3, 62], target: [0, -3, 4] },
    angle: { camera: [42, 14, 62], target: [0, -5, 3] },
    side:  { camera: [62, 2, 10], target: [0, -3, 4] },
  };
  const BADGE_COLORS = { new: "#222", store: "#5f6f52", onhand: "#0b6aa2" };
  const XRAY_OPACITY = 0.1;   // how see-through the button gets in x-ray mode (0 = invisible)

  // ----- Scene, camera, renderer -----
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#e9eee6");
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 500);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  viewerEl.appendChild(renderer.domElement);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a80, 0.85));
  const sun = new THREE.DirectionalLight(0xffffff, 0.9);
  sun.position.set(25, 35, 50);
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0xffffff, 0.35);
  fill.position.set(-30, -10, 30);
  scene.add(fill);

  const controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.minDistance = 2;
  controls.maxDistance = 160;

  Models.build(scene);

  // ----- Find every part's shapes, and remember their original look -----
  const partMeshes = {};          // part id -> list of meshes
  const pickable = [];            // meshes the mouse can point at
  scene.traverse(function (obj) {
    if (!obj.isMesh || !obj.userData.partId) return;
    (partMeshes[obj.userData.partId] = partMeshes[obj.userData.partId] || []).push(obj);
    pickable.push(obj);
    forEachMaterial(obj, function (m) {
      m.userData.base = {
        opacity: m.opacity, transparent: m.transparent, depthWrite: m.depthWrite,
        emissive: m.emissive ? m.emissive.clone() : null, emissiveIntensity: m.emissiveIntensity,
      };
    });
  });

  function forEachMaterial(mesh, fn) {
    (Array.isArray(mesh.material) ? mesh.material : [mesh.material]).forEach(fn);
  }

  function isShown(obj) {
    for (let o = obj; o; o = o.parent) if (!o.visible) return false;
    return true;
  }

  // ----- Numbered badges floating on the parts -----
  const badges = [];
  function makeBadge(text, color) {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 64;
    const c = canvas.getContext("2d");
    c.fillStyle = color; c.strokeStyle = "#fff"; c.lineWidth = 5;
    c.beginPath(); c.arc(32, 32, 27, 0, Math.PI * 2); c.fill(); c.stroke();
    c.fillStyle = "#fff"; c.textAlign = "center"; c.textBaseline = "middle";
    c.font = "bold " + (text.length > 1 ? 24 : 30) + "px Segoe UI, Arial, sans-serif";
    c.fillText(text, 32, 34);
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
      map: new THREE.CanvasTexture(canvas), depthTest: false, sizeAttenuation: false }));
    sprite.scale.set(0.042, 0.042, 1);
    sprite.renderOrder = 10;
    return sprite;
  }
  scene.updateMatrixWorld(true);   // make sure every part is in its final place before measuring
  PARTS.forEach(function (part) {
    if (!part.bom || part.modeled === false || part.id === "wire" || part.id === "shrink") return;
    const meshes = (partMeshes[part.id] || []).filter(function (m) { return !m.userData.isWire && !m.userData.noBadge; });
    if (!meshes.length) return;
    // Put the badge on the part's first shape. (Parts like the 4 collars are spread
    // out, and their combined middle would be empty space.)
    const box = new THREE.Box3().setFromObject(meshes[0]);
    const spot = box.getCenter(new THREE.Vector3());
    spot.z = box.max.z + 0.3;
    let parent = meshes[0].parent;
    while (parent && !parent.userData.explodeGroup && parent !== scene) parent = parent.parent;
    const badge = makeBadge(part.bom, BADGE_COLORS[part.group] || "#222");
    badge.position.copy(parent.worldToLocal(spot));
    badge.userData.partId = part.id;
    parent.add(badge);
    badges.push(badge);
  });

  // ----- Highlighting -----
  let hoveredId = null, selectedId = null, listHoverId = null;
  let lit = new Set();
  function refreshHighlights() {
    const want = new Set([hoveredId, selectedId, listHoverId].filter(Boolean));
    const all = new Set([...lit, ...want]);
    all.forEach(function (id) {
      const on = want.has(id);
      (partMeshes[id] || []).forEach(function (mesh) {
        forEachMaterial(mesh, function (m) {
          if (!m.emissive) return;
          if (on) { m.emissive.set(HIGHLIGHT_COLOR); m.emissiveIntensity = 0.55; }
          else { m.emissive.copy(m.userData.base.emissive); m.emissiveIntensity = m.userData.base.emissiveIntensity; }
        });
      });
    });
    lit = want;
    document.querySelectorAll("#partList li").forEach(function (li) {
      li.classList.toggle("active", want.has(li.dataset.id));
    });
  }

  // ----- Pointing at parts -----
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const tooltip = document.getElementById("tooltip");
  let hoveredMesh = null;   // the exact shape under the pointer (for CAD models: its sub-part name)

  function partUnderPointer(event) {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(pickable, false).filter(function (h) { return isShown(h.object); });
    // See-through things (acrylic, box walls) only count if nothing solid is behind them.
    const solid = hits.find(function (h) {
      const m = Array.isArray(h.object.material) ? h.object.material[0] : h.object.material;
      return !m.transparent || m.opacity >= 0.6;
    });
    const hit = solid || hits[0];
    hoveredMesh = hit ? hit.object : null;
    return hit ? hit.object.userData.partId : null;
  }

  // The store name comes from part.store ("Amazon", "McMaster"…); DigiKey if not given.
  function label(part, mesh) {
    const number = part.bom ? '<span class="tip-num">' + part.bom + "</span> " : "";
    const pn = part.pn ? '<br><span class="tip-pn">' + (part.store || "DigiKey") + " " + part.pn + "</span>" : "";
    const existing = part.group === "existing" ? '<br><span class="tip-pn">existing, don’t change</span>' : "";
    const sub = mesh && mesh.userData.subName && mesh.userData.subName !== part.name
      ? '<br><span class="tip-sub">' + mesh.userData.subName + "</span>" : "";   // CAD models: the exact piece
    return number + "<b>" + part.name + "</b>" + sub + pn + existing;
  }

  renderer.domElement.addEventListener("pointermove", function (event) {
    const id = partUnderPointer(event);
    if (id !== hoveredId) { hoveredId = id; refreshHighlights(); }
    if (id) {
      tooltip.innerHTML = label(partById(id), hoveredMesh);
      tooltip.style.left = Math.min(event.clientX + 16, window.innerWidth - 260) + "px";
      tooltip.style.top = (event.clientY + 16) + "px";
      tooltip.hidden = false;
    } else {
      tooltip.hidden = true;
    }
  });
  renderer.domElement.addEventListener("pointerleave", function () {
    hoveredId = null; tooltip.hidden = true; refreshHighlights();
  });

  // A click (not a drag) selects whatever is under the pointer.
  let downAt = null;
  renderer.domElement.addEventListener("pointerdown", function (e) { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", function (e) {
    if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    const id = partUnderPointer(e);
    select(id, hoveredMesh);
  });

  // ----- Details panel -----
  // `mesh` (optional) is the exact shape that was clicked; CAD models name it.
  const infoEl = document.getElementById("info");
  function select(id, mesh) {
    selectedId = id;
    refreshHighlights();
    if (!id) {
      infoEl.innerHTML = '<p class="hint">Point at any part to see its name. Click it for details.</p>';
      return;
    }
    const p = partById(id);
    const rows = [];
    if (p.bom) rows.push("<dt>BOM #</dt><dd>" + p.bom + "</dd>");
    if (p.pn) rows.push("<dt>" + (p.store || "DigiKey") + '</dt><dd><a href="' + p.url + '" target="_blank" rel="noopener">' + p.pn + "</a></dd>");
    if (p.maker) rows.push("<dt>Maker</dt><dd>" + p.maker + "</dd>");
    if (p.group === "existing") rows.push("<dt>Status</dt><dd>Part of the existing exhibit. Don't change it.</dd>");
    // CAD models: the exact piece that was clicked, with its name in the CAD file.
    if (mesh && mesh.userData.subName && mesh.userData.subName !== p.name) {
      rows.push("<dt>You clicked</dt><dd>" + mesh.userData.subName +
        (mesh.userData.cadName && mesh.userData.subName.indexOf(mesh.userData.cadName) < 0
          ? ' <span class="muted">(CAD: ' + mesh.userData.cadName + ")</span>" : "") + "</dd>");
    }
    infoEl.innerHTML =
      '<h2>' + (p.bom ? '<span class="num">' + p.bom + "</span>" : "") + p.name + "</h2>" +
      "<dl>" + rows.join("") + "</dl>" +
      "<p><b>What it does:</b> " + p.what + "</p>" +
      "<p><b>Where it is:</b> " + p.where + "</p>";
  }

  // ----- Parts list -----
  const GROUP_TITLES = {
    new: "Parts to buy", onhand: "Already on hand",
    store: "Hardware store", existing: "Existing exhibit (don't change)",
  };
  const listEl = document.getElementById("partList");
  Object.keys(GROUP_TITLES).forEach(function (group) {
    const heading = document.createElement("h3");
    heading.textContent = GROUP_TITLES[group];
    listEl.appendChild(heading);
    const ul = document.createElement("ul");
    PARTS.filter(function (p) { return p.group === group; }).forEach(function (p) {
      const li = document.createElement("li");
      li.dataset.id = p.id;
      li.innerHTML = '<span class="num ' + p.group + '">' + (p.bom || "·") + "</span>" + p.name +
        (p.modeled === false ? ' <span class="muted">(not shown in 3D)</span>' : "");
      li.addEventListener("mouseenter", function () { listHoverId = p.id; refreshHighlights(); });
      li.addEventListener("mouseleave", function () { listHoverId = null; refreshHighlights(); });
      li.addEventListener("click", function () {
        select(p.id);
        if (p.modeled !== false) focusOn(p.id);
      });
      ul.appendChild(li);
    });
    listEl.appendChild(ul);
  });

  // ----- Smooth camera moves -----
  let flight = null;
  function flyTo(cameraPos, target) {
    flight = {
      start: performance.now(), fromCam: camera.position.clone(), fromTarget: controls.target.clone(),
      toCam: new THREE.Vector3(...cameraPos), toTarget: new THREE.Vector3(...target),
    };
  }
  function focusOn(id) {
    const meshes = (partMeshes[id] || []).filter(isShown);
    if (!meshes.length) return;
    const box = new THREE.Box3();
    meshes.forEach(function (m) { box.expandByObject(m); });
    const center = box.getCenter(new THREE.Vector3());
    const distance = Math.max(box.getSize(new THREE.Vector3()).length() * 1.4, 5);
    const direction = camera.position.clone().sub(controls.target).normalize();
    const cam = center.clone().add(direction.multiplyScalar(distance));
    flyTo(cam.toArray(), center.toArray());
  }
  document.querySelectorAll("[data-view]").forEach(function (button) {
    button.addEventListener("click", function () {
      const name = button.dataset.view;
      if (name === "breadboard-top") {
        // Straight down onto the breadboard, oriented like images/breadboard-layout.svg.
        const xray = document.getElementById("xray");
        if (!xray.checked) { xray.checked = true; xray.dispatchEvent(new Event("change")); }
        const box = new THREE.Box3();
        (partMeshes.breadboard || []).forEach(function (m) { box.expandByObject(m); });
        const c = box.getCenter(new THREE.Vector3());
        flyTo([c.x, c.y - 0.01, c.z + 5.2], c.toArray());
      } else if (VIEWS[name]) {
        flyTo(VIEWS[name].camera, VIEWS[name].target);
      } else {
        // e.g. data-view="box" or "magnet" flies to that part. Those sit behind the
        // dish and acrylic, so switch on see-through to make them visible.
        const xray = document.getElementById("xray");
        if (!xray.checked) { xray.checked = true; xray.dispatchEvent(new Event("change")); }
        focusOn(name);
      }
    });
  });

  // ----- Controls: explode, existing parts, see-through, labels -----
  document.getElementById("explode").addEventListener("input", function (e) {
    Models.setExplode(e.target.value / 100);
  });

  document.getElementById("showExisting").addEventListener("change", function (e) {
    PARTS.filter(function (p) { return p.group === "existing"; }).forEach(function (p) {
      (partMeshes[p.id] || []).forEach(function (m) { m.visible = e.target.checked; });
    });
  });

  // Parts that turn see-through in x-ray mode. The foil is included because the
  // box now sits right behind it. Single shapes tagged userData.xray in models.js
  // (e.g. a CAD device's outer case) fade too.
  const XRAY_PARTS = ["frame", "dish", "gasket", "shafts", "acrylic", "decal", "foil", "box", "collars"];
  document.getElementById("xray").addEventListener("change", function (e) {
    const fading = new Set();
    XRAY_PARTS.forEach(function (id) { (partMeshes[id] || []).forEach(function (mesh) { fading.add(mesh); }); });
    pickable.forEach(function (mesh) { if (mesh.userData.xray) fading.add(mesh); });
    fading.forEach(function (mesh) {
      forEachMaterial(mesh, function (m) {
        const base = m.userData.base;
        if (e.target.checked) {
          m.transparent = true; m.depthWrite = false; m.opacity = Math.min(base.opacity, XRAY_OPACITY);
        } else {
          m.transparent = base.transparent; m.depthWrite = base.depthWrite; m.opacity = base.opacity;
        }
        m.needsUpdate = true;
      });
    });
  });

  document.getElementById("showLabels").addEventListener("change", function (e) {
    badges.forEach(function (b) { b.visible = e.target.checked; });
  });

  // ----- Size and drawing loop -----
  function resize() {
    const w = viewerEl.clientWidth, h = viewerEl.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(viewerEl);
  resize();

  camera.position.set(...VIEWS[START_VIEW].camera);
  controls.target.set(...VIEWS[START_VIEW].target);
  select(null);

  // Optional settings in the web address, handy for sharing a link to a view, e.g.
  //   index.html?view=box&explode=60&xray=1&select=magnet
  const params = new URLSearchParams(location.search);
  function setControl(id, value) {
    const el = document.getElementById(id);
    if (el.type === "checkbox") el.checked = value; else el.value = value;
    el.dispatchEvent(new Event(el.type === "checkbox" ? "change" : "input"));
  }
  if (params.has("explode")) setControl("explode", Number(params.get("explode")));
  if (params.get("xray") === "1") setControl("xray", true);
  if (params.get("existing") === "0") setControl("showExisting", false);
  if (params.get("labels") === "0") setControl("showLabels", false);
  if (params.has("select")) select(params.get("select"));
  if (params.has("view")) {
    scene.updateMatrixWorld(true);
    const name = params.get("view");
    const button = document.querySelector('[data-view="' + name + '"]');
    if (button) button.click(); else if (VIEWS[name]) flyTo(VIEWS[name].camera, VIEWS[name].target); else focusOn(name);
  }

  function animate(now) {
    requestAnimationFrame(animate);
    if (flight) {
      const t = Math.min((now - flight.start) / 700, 1);
      const ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
      camera.position.lerpVectors(flight.fromCam, flight.toCam, ease);
      controls.target.lerpVectors(flight.fromTarget, flight.toTarget, ease);
      if (t === 1) flight = null;
    }
    controls.update();
    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);
})();
