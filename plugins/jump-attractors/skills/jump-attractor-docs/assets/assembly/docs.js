// docs.js
// ---------------------------------------------------------------------------
// Shows the project's other documents in the page's main area, in place of the
// 3D model: the wiring diagram, the parts list (BOM), the build guide (README)
// and the code. The header buttons switch between them; "3D model" goes back.
// "Location" shows the 3D map of the JUMP campus instead (campus.js).
//
// Step-by-step pages (the breadboard layout, or "Wiring steps" for a build on a
// screw-terminal board): any drawing update_docs.py packs into docs-data.js
// (INTERACTIVE_SVGS) gets ◀ Back / Next ▶ buttons and hover names. The drawing's
// own <svg data-title="..." data-step0="..."> sets the page title and step-0 text.
//
// The text comes from docs-data.js, which update_docs.py makes from the real
// files (a page opened from disk isn't allowed to read them directly).
// Markdown is turned into a web page by the "marked" library, and code gets
// colors from "highlight.js". If either can't load, plain text is shown.
// ---------------------------------------------------------------------------

(function () {
  // ----- Settings you might want to change -----
  // Drawings shown straight from their files: [file, title, hint]
  const DRAWINGS = {
    diagram: ["images/wiring-diagram.svg", "Wiring diagram",
      "Black circles with numbers are the # column in the parts list. Click the drawing to open it full size."],
    breadboard: ["images/breadboard-layout.svg", "Breadboard layout",
      "Exactly which hole every part and wire goes into, with the build order. Click to open it full size."],
  };
  const TITLES = { model: "3D model", diagram: "Wiring diagram", breadboard: "Breadboard layout", steps: "Wiring steps",
                   bom: "Parts list (BOM)", readme: "Build guide", code: "Code", location: "Location" };

  const docView = document.getElementById("docView");
  const data = (typeof DOCS_DATA !== "undefined") ? DOCS_DATA : null;
  let codeTab = 0;

  function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  // The bar across the top of each document: where it came from, and a way to open the original.
  // live = true for files shown straight from disk (the diagram), which can't go out of date.
  function sourceBar(fileLabel, originalHref, live) {
    const updated = live ? " · always up to date" : (data ? " · copied into this page " + data.updated : "");
    return '<div class="doc-bar"><span>From <b>' + fileLabel + "</b>" + updated + "</span>" +
      '<a href="' + originalHref + '" target="_blank">Open the original file</a></div>';
  }

  function missingData() {
    return '<div class="doc"><h1>Documents not loaded yet</h1><p>The page couldn\'t find ' +
      "<code>docs-data.js</code>. Double-click <code>assembly/update-docs.bat</code> (or run " +
      "<code>python assembly/update_docs.py</code>) and reload this page.</p></div>";
  }

  // ----- Markdown documents (README, BOM) -----

  function renderMarkdown(key) {
    if (!data || !data.docs[key]) return missingData();
    const doc = data.docs[key];
    const html = window.marked ? marked.parse(doc.text) : "<pre>" + escapeHtml(doc.text) + "</pre>";
    return sourceBar(doc.file, "../" + doc.file) + '<article class="doc">' + html + "</article>";
  }

  // Make links and pictures inside a document work from this page's folder,
  // and send links to other project documents to the matching view here.
  function fixLinks() {
    docView.querySelectorAll(".doc img").forEach(function (img) {
      const src = img.getAttribute("src") || "";
      if (!/^(https?:|data:|\.\.\/)/.test(src)) img.setAttribute("src", "../" + src);
    });
    docView.querySelectorAll(".doc a[href]").forEach(function (a) {
      const href = a.getAttribute("href");
      const inPage = { "BOM.md": "bom", "README.md": "readme", "images/wiring-diagram.svg": "diagram", "images/breadboard-layout.svg": "breadboard",
                       "images/wiring-steps.svg": "steps",
                       "index.html": "model", "assembly/index.html": "model" }[href];
      if (inPage) {
        a.setAttribute("href", "#" + inPage);
      } else if (data && data.code.some(function (c) { return c.path === href; })) {
        a.setAttribute("href", "#code");
        a.addEventListener("click", function () {
          codeTab = data.code.findIndex(function (c) { return c.path === href; });
        });
      } else if (/^https?:/.test(href)) {
        a.target = "_blank"; a.rel = "noopener";
      } else if (!href.startsWith("#")) {
        a.setAttribute("href", "../" + href); a.target = "_blank";
      }
    });
    // Tables: let wide ones scroll sideways, and show BOM numbers as the same
    // black badges used in the 3D model and the wiring diagram.
    docView.querySelectorAll(".doc table").forEach(function (table) {
      const wrap = document.createElement("div");
      wrap.className = "table-wrap";
      table.parentNode.insertBefore(wrap, table);
      wrap.appendChild(table);
      const firstHeader = table.querySelector("th");
      if (!firstHeader || firstHeader.textContent.trim() !== "#") return;
      table.querySelectorAll("tbody tr").forEach(function (row) {
        const cell = row.cells[0];
        const text = cell ? cell.textContent.trim() : "";
        if (text && text.length <= 3) {
          cell.innerHTML = '<span class="num' + (text[0] === "H" ? " store" : "") + '">' + text + "</span>";
        }
      });
    });
  }

  // ----- Code -----

  function renderCode() {
    if (!data || !data.code.length) return missingData();
    const file = data.code[Math.min(codeTab, data.code.length - 1)];
    const language = file.name.endsWith(".py") ? "python" : "cpp";
    const body = window.hljs ? hljs.highlight(file.text, { language: language }).value : escapeHtml(file.text);
    const tabs = data.code.map(function (c, i) {
      return '<button class="code-tab' + (c === file ? " active" : "") + '" data-tab="' + i + '">' + c.name + "</button>";
    }).join("");
    return sourceBar(file.path, "../" + file.path) +
      '<div class="doc doc-code"><h1>Code</h1>' +
      '<p class="hint">The numbers people change most are in <b>settings.h</b>. Upload with the Arduino IDE after changing anything.</p>' +
      '<div class="code-tabs">' + tabs + '</div><pre class="code"><code class="hljs">' + body + "</code></pre></div>";
  }

  // ----- Wiring diagram -----

  function renderDrawing(name) {
    const file = DRAWINGS[name][0], title = DRAWINGS[name][1], hint = DRAWINGS[name][2];
    return sourceBar(file, "../" + file, true) +
      '<div class="doc doc-wide"><h1>' + title + '</h1><p class="hint">' + hint + '</p>' +
      '<a href="../' + file + '" target="_blank"><img class="diagram" src="../' + file + '" alt="' + title + '"></a></div>';
  }

  // ----- Interactive breadboard: hover names, and build it step by step -----
  // The generator tags every part in the drawing with data-step and data-name,
  // and every line of the build list with data-step and data-text.

  let bbStep = null;            // null = everything shown; 0 = empty board; 1.. = up to that step
  let bbMax = 0;

  // The step-0 sentence, from the drawing's data-step0 (a breadboard drawing doesn't need one).
  let bbStart = "start with an empty BB400 breadboard.";

  function renderBreadboard(name) {
    const svg = data.svgs[name];
    const title = (svg.text.match(/data-title="([^"]*)"/) || [])[1] || TITLES[name] || "Build it step by step";
    bbStart = (svg.text.match(/data-step0="([^"]*)"/) || [])[1] || "start with an empty BB400 breadboard.";
    return sourceBar(svg.file, "../" + svg.file) +
      '<div class="doc doc-wide"><h1>' + title + '</h1>' +
      '<p class="hint">Point at any part to see what it is. Use the arrows (or the ← → keys) to build it one step at a time.</p>' +
      '<div class="bb-controls">' +
      '<button class="bb-btn" data-bb="prev" title="Back one step (← key)">◀ Back</button>' +
      '<div class="bb-status" id="bbStatus"></div>' +
      '<button class="bb-btn" data-bb="next" title="Next step (→ key)">Next ▶</button>' +
      '<button class="bb-btn bb-all" data-bb="all">Show all</button></div>' +
      '<div class="bb-svg">' + svg.text + "</div></div>";
  }

  function setupBreadboard() {
    const root = docView.querySelector(".bb-svg");
    if (!root) return;
    // The drawing's own <title> labels would pop up a second, plainer tooltip; ours replaces them.
    root.querySelectorAll("title").forEach(function (t) { t.remove(); });
    bbMax = 0;
    root.querySelectorAll(".bb-part").forEach(function (p) { bbMax = Math.max(bbMax, Number(p.dataset.step)); });

    const tooltip = document.getElementById("tooltip");
    root.addEventListener("mousemove", function (event) {
      const part = event.target.closest(".bb-part");
      if (!part) { tooltip.hidden = true; return; }
      tooltip.innerHTML = '<span class="tip-num">' + part.dataset.step + "</span> <b>" + part.dataset.name +
        '</b><br><span class="tip-pn">Build step ' + part.dataset.step + " of " + bbMax + "</span>";
      tooltip.style.left = Math.min(event.clientX + 16, window.innerWidth - 260) + "px";
      tooltip.style.top = (event.clientY + 16) + "px";
      tooltip.hidden = false;
    });
    root.addEventListener("mouseleave", function () { tooltip.hidden = true; });

    docView.querySelectorAll("[data-bb]").forEach(function (button) {
      button.addEventListener("click", function () {
        if (button.dataset.bb === "next") stepBreadboard(1);
        else if (button.dataset.bb === "prev") stepBreadboard(-1);
        else { bbStep = null; applyBreadboardStep(); }
      });
    });
    applyBreadboardStep();
  }

  function stepBreadboard(delta) {
    if (bbStep === null) bbStep = delta > 0 ? 0 : bbMax + 1;   // from "show all", start over or go to the end
    bbStep = Math.max(0, Math.min(bbMax, bbStep + delta));
    applyBreadboardStep();
  }

  function applyBreadboardStep() {
    const root = docView.querySelector(".bb-svg");
    if (!root) return;
    root.querySelectorAll(".bb-part, .bb-step").forEach(function (el) {
      const s = Number(el.dataset.step);
      el.classList.toggle("future", bbStep !== null && s > bbStep);
      el.classList.toggle("current", bbStep !== null && s === bbStep);
      el.classList.toggle("done", bbStep !== null && s < bbStep);   // a drawing can fade finished steps (.bb-part.done)
    });
    const status = document.getElementById("bbStatus");
    if (bbStep === null) {
      status.innerHTML = "<b>All " + bbMax + " steps shown.</b> Press <b>Next ▶</b> to build it one step at a time.";
    } else if (bbStep === 0) {
      status.innerHTML = "<b>Step 0 of " + bbMax + ":</b> " + bbStart;
    } else {
      const line = root.querySelector('.bb-step[data-step="' + bbStep + '"]');
      status.innerHTML = "<b>Step " + bbStep + " of " + bbMax + ":</b> " + (line ? line.dataset.text : "");
    }
    docView.querySelector('[data-bb="prev"]').disabled = bbStep === 0;
    docView.querySelector('[data-bb="next"]').disabled = bbStep === bbMax;
  }

  // Arrow keys step through the build while a step-by-step page is open.
  document.addEventListener("keydown", function (event) {
    if (!docView.querySelector(".bb-svg") || document.body.dataset.mode === "model") return;
    if (event.key === "ArrowRight") { stepBreadboard(1); event.preventDefault(); }
    if (event.key === "ArrowLeft") { stepBreadboard(-1); event.preventDefault(); }
  });

  // ----- Switching views -----

  function show(name) {
    if (!TITLES[name]) name = "model";
    document.body.dataset.mode = name;
    document.querySelectorAll("header nav a[data-doc]").forEach(function (a) {
      a.classList.toggle("active", a.dataset.doc === name);
    });
    if (name === "model") { docView.innerHTML = ""; return; }
    document.getElementById("tooltip").hidden = true;
    // Location: the 3D campus map (campus.js) fills the main area.
    if (name === "location") {
      if (window.JumpCampus) JumpCampus.mount(docView);
      else docView.innerHTML = '<div class="doc"><h1>Location map missing</h1><p>Copy <code>campus.js</code> and ' +
        "<code>campus-data.js</code> from the jump-attractor-docs skill into <code>assembly/</code>.</p></div>";
      return;
    }
    if (data && data.svgs && data.svgs[name]) docView.innerHTML = renderBreadboard(name);   // a step-by-step page
    else if (DRAWINGS[name]) docView.innerHTML = renderDrawing(name);
    else if (name === "code") docView.innerHTML = renderCode();
    else docView.innerHTML = renderMarkdown(name);
    fixLinks();
    docView.scrollTop = 0;
    docView.querySelectorAll(".code-tab").forEach(function (button) {
      button.addEventListener("click", function () { codeTab = Number(button.dataset.tab); show("code"); });
    });
    setupBreadboard();
  }

  // The web address remembers the view (#bom, #code ...), so the browser's Back button works
  // and a link can open straight to a document. ?doc=bom works too.
  window.addEventListener("hashchange", function () { show(location.hash.slice(1)); });
  const params = new URLSearchParams(location.search);
  if (params.has("step")) bbStep = Number(params.get("step"));   // e.g. ?doc=steps&step=4
  const start = location.hash.slice(1) || params.get("doc") || "model";
  show(start);
})();
