// campus.js
// ---------------------------------------------------------------------------
// The "Location" page: a 3D map of the JUMP campus block (9th to 11th St,
// Myrtle to Front St) with a pin showing where this exhibit is.
//
// The buildings, lawns and paths come from campus-data.js (made from
// OpenStreetMap by make_campus_data.py). Where the pin goes is set in
// parts-data.js (EXHIBIT_LOCATION), so this file is the same for every
// project: copy it as-is.
//
// docs.js calls JumpCampus.mount(element) when the Location button is
// pressed. Mouse: drag to spin, scroll to zoom, right-drag to slide, point at
// a building for its name, click the ground to read its x/y (for moving the pin).
// Positions are in feet: x = east, y = north, from the middle of the JUMP building.
// ---------------------------------------------------------------------------

window.JumpCampus = (function () {
  // ----- Settings you might want to change -----
  const FLOOR_HEIGHT_FT = 15;     // how high each floor of JUMP is, for pins on upper floors
  const PIN_HEIGHT_FT = 45;       // how far the pin's head floats above the spot
  const COLORS = {
    sky: "#e6eef0", ground: "#d9ddd2", block: "#e8e4da", street: "#5d6166", streetLine: "#f4f1e6",
    path: "#f6f3ea", grass: "#9cc98a", flowerbed: "#7fae63", playground: "#e8c27a", pitch: "#86bf6e",
    parking: "#b5b8b2", building: "#f2f0ea", jump: "#4fb374", pin: "#ffb300",
    leaves: "#5f9a4a", trunk: "#7a5a3c",
  };
  const VIEWS = {   // camera position and the point it looks at, in feet ([east, up, south])
    angle:  { camera: [520, 420, 620], target: [40, 0, -60] },
    top:    { camera: [40, 1150, -59], target: [40, 0, -60] },
    street: { camera: [-420, 28, 320], target: [-40, 30, 0] },   // across Myrtle St, looking at JUMP's front
  };
  const CURB_INSET_FT = 26;       // street corners are mid-street; the sidewalk starts about this far in

  let current = null;   // the map on screen now, so it can be cleaned up when the page changes

  // Map feet (east, north, up) -> three.js (x, y = up, z = south).
  function toScene(x, y, up) { return new THREE.Vector3(x, up || 0, -y); }

  // ----- Small builders -----

  function flatShape(points, color, height, lift) {
    const shape = new THREE.Shape(points.map(function (p) { return new THREE.Vector2(p[0], p[1]); }));
    const geometry = height
      ? new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false })
      : new THREE.ShapeGeometry(shape);
    geometry.rotateX(-Math.PI / 2);   // lie the shape on the ground, extruded upward
    const material = new THREE.MeshLambertMaterial({ color: color, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.y = lift || 0;
    return mesh;
  }

  // A flat strip (street or path) along a line, with round joints so the corners have no gaps.
  function ribbon(points, width, color, lift) {
    const group = new THREE.Group();
    const material = new THREE.MeshLambertMaterial({ color: color });
    for (let i = 0; i < points.length; i++) {
      const joint = new THREE.Mesh(new THREE.CircleGeometry(width / 2, 16), material);
      joint.rotation.x = -Math.PI / 2;
      joint.position.copy(toScene(points[i][0], points[i][1], lift));
      group.add(joint);
      if (i === 0) continue;
      const a = points[i - 1], b = points[i];
      const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const strip = new THREE.Mesh(new THREE.PlaneGeometry(length, width), material);
      strip.rotation.order = "YXZ";
      strip.rotation.set(-Math.PI / 2, Math.atan2(b[1] - a[1], b[0] - a[0]), 0);
      strip.position.copy(toScene((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, lift));
      group.add(strip);
    }
    return group;
  }

  // ----- Measured roofs -----
  // A measured roof (from make_campus_data.py --lidar) is a grid of heights in feet, one per
  // square, with the grid turned to follow the streets. 0 = not part of the building.

  // The lowest roof height (ignoring the odd low square at the edges), where the plain walls stop.
  function lowestRoof(roof) {
    const heights = roof.h.filter(function (h) { return h > 0; }).sort(function (a, b) { return a - b; });
    return heights.length ? heights[Math.floor(heights.length * 0.05)] : 0;
  }

  // One shape for the whole roof: a flat top on every square above `base`, and a wall wherever
  // a square is taller than the one next to it.
  function roofGeometry(roof, base) {
    const a = roof.angle * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a), size = roof.cell;
    function height(row, col) {
      if (row < 0 || col < 0 || row >= roof.rows || col >= roof.cols) return 0;
      return roof.h[row * roof.cols + col];
    }
    // Grid corner (col, row) -> three.js position at height `up`.
    function corner(col, row, up) {
      const u = roof.u0 + col * size, v = roof.v0 + row * size;
      return [u * cos - v * sin, up, -(u * sin + v * cos)];
    }
    const positions = [];
    function quad(p1, p2, p3, p4) { positions.push(...p1, ...p2, ...p3, ...p1, ...p3, ...p4); }
    for (let row = 0; row < roof.rows; row++) {
      for (let col = 0; col < roof.cols; col++) {
        const h = height(row, col);
        if (h <= base) continue;
        quad(corner(col, row, h), corner(col + 1, row, h), corner(col + 1, row + 1, h), corner(col, row + 1, h));
        // Walls down to each lower neighbour (or to the plain walls' top).
        [[0, -1, col, row, col + 1, row], [0, 1, col + 1, row + 1, col, row + 1],
         [-1, 0, col, row + 1, col, row], [1, 0, col + 1, row, col + 1, row + 1]].forEach(function (s) {
          const below = Math.max(base, height(row + s[1], col + s[0]));
          if (below >= h) return;
          quad(corner(s[2], s[3], below), corner(s[4], s[5], below), corner(s[4], s[5], h), corner(s[2], s[3], h));
        });
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.computeVertexNormals();
    return geometry;
  }

  // Move each edge of a 4-sided (or any convex) outline inward by `feet`, and find the new corners.
  function inset(points, feet) {
    const n = points.length;
    let area = 0;   // which way the outline goes round decides which side is "inward"
    for (let i = 0; i < n; i++) area += points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1];
    const turn = area > 0 ? 1 : -1;
    const lines = points.map(function (a, i) {
      const b = points[(i + 1) % n];
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const nx = -(b[1] - a[1]) / len * turn, ny = (b[0] - a[0]) / len * turn;
      return [[a[0] + nx * feet, a[1] + ny * feet], [b[0] + nx * feet, b[1] + ny * feet]];
    });
    return lines.map(function (line, i) {
      const prev = lines[(i + n - 1) % n];
      const [p1, p2] = prev, [p3, p4] = line;
      const d = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0]);
      const t = ((p1[0] - p3[0]) * (p3[1] - p4[1]) - (p1[1] - p3[1]) * (p3[0] - p4[0])) / d;
      return [p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])];
    });
  }

  // Text that floats in the scene. worldWidth = how wide it is in feet (0 = same size on screen).
  function label(text, options) {
    options = options || {};
    const canvas = document.createElement("canvas");
    const c = canvas.getContext("2d");
    const font = "bold 44px Segoe UI, Arial, sans-serif";
    c.font = font;
    canvas.width = Math.ceil(c.measureText(text).width) + 36;
    canvas.height = 68;
    c.font = font;
    c.fillStyle = options.background || "rgba(20, 30, 22, 0.82)";
    c.beginPath();
    c.roundRect ? c.roundRect(0, 0, canvas.width, canvas.height, 18) : c.rect(0, 0, canvas.width, canvas.height);
    c.fill();
    c.fillStyle = options.color || "#fff";
    c.textBaseline = "middle";
    c.fillText(text, 18, 36);
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
      map: new THREE.CanvasTexture(canvas), depthTest: !options.onTop, sizeAttenuation: !options.screenSize }));
    const aspect = canvas.width / canvas.height;
    if (options.screenSize) sprite.scale.set(0.034 * aspect, 0.034, 1);
    else sprite.scale.set((options.worldHeight || 22) * aspect, options.worldHeight || 22, 1);
    if (options.onTop) sprite.renderOrder = 20;
    return sprite;
  }

  // ----- The page -----

  function mount(container) {
    unmount();
    if (typeof THREE === "undefined" || !THREE.OrbitControls) {
      container.innerHTML = '<p class="load-error">The 3D library could not load. This page needs an internet connection.</p>';
      return;
    }
    if (typeof CAMPUS_DATA === "undefined") {
      container.innerHTML = '<div class="doc"><h1>Campus map missing</h1><p>The page couldn\'t find ' +
        "<code>assembly/campus-data.js</code>. Copy it from the jump-attractor-docs skill.</p></div>";
      return;
    }
    const pin = (typeof EXHIBIT_LOCATION !== "undefined") ? EXHIBIT_LOCATION : null;

    container.innerHTML =
      '<div class="campus"><div class="campus-map"></div><div class="campus-panel">' +
      '<h2>Where it is</h2><div class="campus-where"></div>' +
      '<div class="views campus-views">' +
      '<button data-cview="angle">Whole block</button><button data-cview="top">From above</button>' +
      '<button data-cview="street">From across Myrtle St</button>' + (pin ? '<button data-cview="pin">Zoom to the exhibit</button>' : "") +
      '</div><label class="campus-check"><input type="checkbox" class="campus-seethrough"> See through the JUMP building</label>' +
      '<div class="campus-info"><p class="hint">Point at a building for its name. Click the ground to see its position.</p></div>' +
      '<p class="note">The block between 9th, 11th, Myrtle and Front St. ' +
      (CAMPUS_DATA.lidar
        ? "Building heights, roof shapes and trees were measured by a USGS laser scan (lidar) flown " + CAMPUS_DATA.lidar.date + ". "
        : "Building heights are estimates (set in <code>make_campus_data.py</code>). ") +
      "There is no 3D model of the inside of JUMP yet.<br>" +
      'Map data © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>' +
      (CAMPUS_DATA.lidar ? '; heights: <a href="https://www.usgs.gov/3d-elevation-program" target="_blank" rel="noopener">USGS 3DEP</a>' : "") + ".</p>" +
      "</div></div>";
    const mapEl = container.querySelector(".campus-map");
    const infoEl = container.querySelector(".campus-info");
    const whereEl = container.querySelector(".campus-where");

    // ----- Scene, camera, lights -----
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(COLORS.sky);
    const camera = new THREE.PerspectiveCamera(40, 1, 2, 8000);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mapEl.appendChild(renderer.domElement);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x9a9a90, 0.55));
    const sun = new THREE.DirectionalLight(0xffffff, 0.6);
    sun.position.set(300, 600, 250);   // afternoon sun from the south-west
    scene.add(sun);
    const controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.minDistance = 30;
    controls.maxDistance = 2500;
    controls.maxPolarAngle = Math.PI / 2 - 0.02;   // don't go under the ground

    // ----- The ground, the block, streets, lawns and paths -----
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000), new THREE.MeshLambertMaterial({ color: COLORS.ground }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.5;
    scene.add(ground);

    CAMPUS_DATA.streets.forEach(function (street) {
      scene.add(ribbon(street.points, street.width, COLORS.street, 0));
    });
    scene.add(flatShape(inset(CAMPUS_DATA.block, CURB_INSET_FT), COLORS.block, 0.6, 0));   // sidewalk-height block
    CAMPUS_DATA.areas.forEach(function (area) {
      scene.add(flatShape(area.points, COLORS[area.kind] || COLORS.grass, 0, 0.8));
    });
    CAMPUS_DATA.paths.forEach(function (path) {
      scene.add(ribbon(path.points, path.width, COLORS.path, 0.9));
    });

    // Names of the four streets around the block, in the middle of each side.
    const corners = CAMPUS_DATA.block, streetNames = CAMPUS_DATA.block_streets || [];
    corners.forEach(function (corner, i) {
      if (!streetNames[i]) return;
      const before = corners[(i + corners.length - 1) % corners.length];
      const sign = label(streetNames[i].replace(/^(West|South) /, ""), { worldHeight: 20 });
      sign.position.copy(toScene((before[0] + corner[0]) / 2, (before[1] + corner[1]) / 2, 14));
      scene.add(sign);
    });

    // North arrow beyond the block's north corner.
    const north = label("N ↑", { worldHeight: 26, background: "rgba(31, 138, 76, 0.9)" });
    const top = CAMPUS_DATA.block.reduce(function (a, b) { return b[1] > a[1] ? b : a; });
    north.position.copy(toScene(top[0], top[1] + 90, 16));
    scene.add(north);

    // ----- Buildings -----
    const buildings = [];
    let jumpBuilding = null;
    CAMPUS_DATA.buildings.forEach(function (b) {
      const isJump = b.name === "JUMP";
      // Measured buildings: crisp walls up to the lowest roof, then the measured roof shape on top.
      const base = b.roof ? lowestRoof(b.roof) : b.height;
      const mesh = flatShape(b.points, isJump ? COLORS.jump : COLORS.building, base, 0.7);
      mesh.userData.building = b;
      scene.add(mesh);
      const edges = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, 30),
        new THREE.LineBasicMaterial({ color: isJump ? "#0f4d2a" : "#9a9a92" }));
      edges.position.copy(mesh.position);
      scene.add(edges);
      buildings.push(mesh);
      if (b.roof) {
        const roof = new THREE.Mesh(roofGeometry(b.roof, base), mesh.material);   // same material: hover and see-through work on both
        roof.position.y = 0.7;
        roof.userData.building = b;
        scene.add(roof);
        buildings.push(roof);
      }
      if (isJump) jumpBuilding = mesh;
      if (b.name) {
        const tag = label(b.name === "JUMP" ? "JUMP" : b.name, { worldHeight: isJump ? 26 : 18,
          background: isJump ? "rgba(31, 138, 76, 0.92)" : undefined });
        const middle = b.points.reduce(function (s, p) { return [s[0] + p[0] / b.points.length, s[1] + p[1] / b.points.length]; }, [0, 0]);
        tag.position.copy(toScene(middle[0], middle[1], b.height + 20));
        scene.add(tag);
      }
    });

    // ----- Trees (found in the lidar scan) -----
    const trunkMaterial = new THREE.MeshLambertMaterial({ color: COLORS.trunk });
    const leafMaterial = new THREE.MeshLambertMaterial({ color: COLORS.leaves, flatShading: true });
    (CAMPUS_DATA.trees || []).forEach(function (tree) {
      const crown = Math.min(tree.radius, tree.height * 0.45);
      const leaves = new THREE.Mesh(new THREE.IcosahedronGeometry(crown, 1), leafMaterial);
      leaves.position.copy(toScene(tree.point[0], tree.point[1], tree.height - crown));
      const trunkHeight = Math.max(2, tree.height - crown * 1.6);
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 1.1, trunkHeight, 6), trunkMaterial);
      trunk.position.copy(toScene(tree.point[0], tree.point[1], trunkHeight / 2));
      scene.add(leaves, trunk);
    });

    const seeThrough = container.querySelector(".campus-seethrough");
    function applySeeThrough() {
      if (!jumpBuilding) return;
      jumpBuilding.material.transparent = seeThrough.checked;
      jumpBuilding.material.opacity = seeThrough.checked ? 0.28 : 1;
      jumpBuilding.material.depthWrite = !seeThrough.checked;
    }
    seeThrough.addEventListener("change", applySeeThrough);

    // ----- The exhibit pin -----
    let pinSpot = null;
    if (pin) {
      const up = ((pin.floor || 1) - 1) * FLOOR_HEIGHT_FT + 1;
      pinSpot = toScene(pin.x, pin.y, up);
      const pinMaterial = new THREE.MeshBasicMaterial({ color: COLORS.pin, depthTest: false });
      const dot = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, 1.5, 24), pinMaterial);
      dot.position.copy(pinSpot);
      const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, PIN_HEIGHT_FT, 8), pinMaterial);
      stick.position.copy(pinSpot).add(new THREE.Vector3(0, PIN_HEIGHT_FT / 2, 0));
      const head = new THREE.Mesh(new THREE.SphereGeometry(6, 20, 14), pinMaterial);
      head.position.copy(pinSpot).add(new THREE.Vector3(0, PIN_HEIGHT_FT, 0));
      [dot, stick, head].forEach(function (m) { m.renderOrder = 15; scene.add(m); });   // drawn on top, seen through walls
      const sign = label("★ " + pin.name, { screenSize: true, onTop: true, background: "rgba(178, 106, 0, 0.95)" });
      sign.position.copy(pinSpot).add(new THREE.Vector3(0, PIN_HEIGHT_FT + 16, 0));
      scene.add(sign);
      whereEl.innerHTML = "<p><b>" + pin.name + "</b><br>" + (pin.building || "JUMP") +
        (pin.floor ? ", floor " + pin.floor : "") + "</p>" + (pin.where ? "<p>" + pin.where + "</p>" : "");
      seeThrough.checked = (pin.building || "JUMP") === "JUMP" && new URLSearchParams(location.search).get("seethrough") !== "0";
      applySeeThrough();
    } else {
      whereEl.innerHTML = '<p class="hint">No spot set yet. Add <code>EXHIBIT_LOCATION</code> to ' +
        "<code>parts-data.js</code> (click the ground here to find its x and y).</p>";
    }

    // ----- Camera moves -----
    let flight = null;
    function flyTo(name, instant) {
      let view = VIEWS[name];
      if (name === "pin" && pinSpot) {
        view = { camera: [pinSpot.x + 260, pinSpot.y + 230, pinSpot.z + 320], target: [pinSpot.x, pinSpot.y, pinSpot.z] };
      }
      if (!view) view = VIEWS.angle;
      const endCam = new THREE.Vector3().fromArray(view.camera), endTarget = new THREE.Vector3().fromArray(view.target);
      if (instant) { camera.position.copy(endCam); controls.target.copy(endTarget); controls.update(); return; }
      flight = { t: 0, fromCam: camera.position.clone(), fromTarget: controls.target.clone(), toCam: endCam, toTarget: endTarget };
    }
    container.querySelectorAll("[data-cview]").forEach(function (button) {
      button.addEventListener("click", function () { flyTo(button.dataset.cview); });
    });

    // ----- Pointing and clicking -----
    const tooltip = document.getElementById("tooltip");
    const raycaster = new THREE.Raycaster(), mouse = new THREE.Vector2();
    let hovered = null;
    function pointAt(event) {
      const rect = renderer.domElement.getBoundingClientRect();
      mouse.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
      raycaster.setFromCamera(mouse, camera);
    }
    function describe(b) {
      return "<b>" + (b.name || "Building") + "</b>" + (b.address ? "<br>" + b.address : "") +
        '<br><span class="tip-pn">' + (b.estimated ? "About " + b.height + " ft tall (estimate)"
          : b.height + " ft at the highest roof (measured)") + "</span>";
    }
    renderer.domElement.addEventListener("pointermove", function (event) {
      pointAt(event);
      const hit = raycaster.intersectObjects(buildings)[0];
      const b = hit ? hit.object : null;
      if (hovered && hovered !== b) hovered.material.emissive.setHex(0x000000);
      hovered = b;
      if (!tooltip) return;
      if (!b) { tooltip.hidden = true; return; }
      b.material.emissive.setHex(0x333300);
      tooltip.innerHTML = describe(b.userData.building);
      tooltip.style.left = Math.min(event.clientX + 16, window.innerWidth - 260) + "px";
      tooltip.style.top = (event.clientY + 16) + "px";
      tooltip.hidden = false;
    });
    renderer.domElement.addEventListener("pointerleave", function () {
      if (tooltip) tooltip.hidden = true;
      if (hovered) hovered.material.emissive.setHex(0x000000);
      hovered = null;
    });
    // A click (not a drag) on the ground shows its x/y, ready to paste into parts-data.js.
    let downAt = null;
    renderer.domElement.addEventListener("pointerdown", function (event) { downAt = [event.clientX, event.clientY]; });
    renderer.domElement.addEventListener("pointerup", function (event) {
      if (!downAt || Math.hypot(event.clientX - downAt[0], event.clientY - downAt[1]) > 5) return;
      pointAt(event);
      const hitBuilding = raycaster.intersectObjects(buildings)[0];
      if (hitBuilding && !(hitBuilding.object === jumpBuilding && seeThrough.checked)) {
        infoEl.innerHTML = "<p>" + describe(hitBuilding.object.userData.building) + "</p>";
        return;
      }
      const spot = new THREE.Vector3();
      if (!raycaster.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), spot)) return;
      const x = Math.round(spot.x), y = Math.round(-spot.z);
      infoEl.innerHTML = "<p><b>You clicked x = " + x + ", y = " + y + "</b> (feet east and north of the middle of JUMP).</p>" +
        '<p class="hint">To put the pin here, set <code>x: ' + x + ", y: " + y + "</code> in EXHIBIT_LOCATION in parts-data.js.</p>";
    });

    // ----- Size and drawing -----
    function resize() {
      const w = mapEl.clientWidth, h = mapEl.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
    const resizeWatch = new ResizeObserver(resize);
    resizeWatch.observe(mapEl);
    resize();

    const params = new URLSearchParams(location.search);   // e.g. ?doc=location&campus=top
    flyTo(params.get("campus") || (pin ? "pin" : "angle"), true);

    function frame() {
      if (!renderer.domElement.isConnected) { unmount(); return; }   // the page switched away
      if (flight) {
        flight.t = Math.min(1, flight.t + 0.03);
        const s = flight.t * flight.t * (3 - 2 * flight.t);   // ease in and out
        camera.position.lerpVectors(flight.fromCam, flight.toCam, s);
        controls.target.lerpVectors(flight.fromTarget, flight.toTarget, s);
        if (flight.t === 1) flight = null;
      }
      controls.update();
      renderer.render(scene, camera);
      current.frameId = requestAnimationFrame(frame);
    }
    current = { renderer: renderer, resizeWatch: resizeWatch, frameId: 0 };
    frame();
  }

  // Free the 3D drawing surface when the page switches away (browsers allow only a few at once).
  function unmount() {
    if (!current) return;
    cancelAnimationFrame(current.frameId);
    current.resizeWatch.disconnect();
    current.renderer.dispose();
    current.renderer.forceContextLoss();
    current = null;
  }

  return { mount: mount, unmount: unmount };
})();
