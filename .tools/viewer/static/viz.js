(function () {
  const bundle = window.BUNDLE;
  const bundleName = window.BUNDLE_NAME;
  document.title = `${bundleName} — Карта знаний`;
  document.getElementById("bundle-name").textContent = bundleName;

  const typeLabels = {
    "Segment": "Сегмент",
    "Hypothesis": "Гипотеза",
    "InterviewGuide": "Гайд интервью",
    "InterviewAnalysis": "Анализ интервью",
    "TechTask": "Тех. задача",
    "Backlog": "Бэклог",
    "Research": "Исследование",
    "ProjectDoc": "Проектный док.",
    "HypothesisIndex": "Каталог гипотез",
  };

  const typeSelect = document.getElementById("filter-type");
  for (const t of bundle.types) {
    const opt = document.createElement("option");
    opt.value = t;
    opt.textContent = typeLabels[t] || t;
    typeSelect.appendChild(opt);
  }

  const backlinks = {};
  for (const edge of bundle.edges) {
    const { source, target } = edge.data;
    (backlinks[target] ||= []).push(source);
  }

  const nodeIndex = {};
  for (const n of bundle.nodes) nodeIndex[n.data.id] = n.data;

  if (!bundle.nodes.length || !window.cytoscape) {
    document.querySelector(".controls").style.display = "none";
    const graph = document.getElementById("graph");
    graph.style.overflow = "auto";
    graph.style.padding = "1em";
    graph.textContent = bundle.nodes.length
      ? "Граф недоступен без Cytoscape.js. Откройте документ из списка."
      : "Пока нет заполненных документов. Создайте вики или укажите timestamp в карточках и повторите сборку.";
    for (const { data } of bundle.nodes) {
      const entry = document.createElement("p");
      const button = document.createElement("button");
      button.textContent = data.label;
      button.addEventListener("click", () => showDetail(data.id));
      entry.appendChild(button);
      graph.appendChild(entry);
    }
    return;
  }

  const cy = cytoscape({
    container: document.getElementById("graph"),
    elements: [...bundle.nodes, ...bundle.edges],
    style: [
      {
        selector: "node",
        style: {
          "background-color": "data(color)",
          "label": "data(label)",
          "color": "#0f172a",
          "font-size": 11,
          "text-valign": "bottom",
          "text-margin-y": 4,
          "text-wrap": "wrap",
          "text-max-width": 120,
          "width": "data(size)",
          "height": "data(size)",
          "border-width": 1,
          "border-color": "#0f172a",
        },
      },
      {
        selector: "node:selected",
        style: {
          "border-width": 3,
          "border-color": "#f59e0b",
        },
      },
      {
        selector: "edge",
        style: {
          "width": 1.5,
          "line-color": "#cbd5e1",
          "target-arrow-color": "#cbd5e1",
          "target-arrow-shape": "triangle",
          "curve-style": "bezier",
          "arrow-scale": 0.9,
        },
      },
      {
        selector: "edge:selected",
        style: {
          "line-color": "#f59e0b",
          "target-arrow-color": "#f59e0b",
          "width": 2.5,
        },
      },
      {
        selector: ".dim",
        style: { "opacity": 0.15 },
      },
    ],
    layout: { name: "grid", animate: false, padding: 30 },
    wheelSensitivity: 0.2,
  });

  cy.on("tap", "node", (evt) => showDetail(evt.target.id()));
  cy.on("tap", (evt) => {
    if (evt.target === cy) clearSelection();
  });

  document.getElementById("layout").addEventListener("change", (e) => {
    cy.layout({ name: e.target.value, animate: false, padding: 30 }).run();
  });

  document.getElementById("reset").addEventListener("click", () => {
    cy.fit(null, 30);
    clearSelection();
  });

  document.getElementById("search").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    if (!q) {
      cy.elements().removeClass("dim");
      return;
    }
    cy.nodes().forEach((n) => {
      const d = n.data();
      const hay =
        (d.label || "").toLowerCase() + " " +
        d.id.toLowerCase() + " " +
        (d.tags || []).join(" ").toLowerCase();
      n.toggleClass("dim", !hay.includes(q));
    });
    cy.edges().forEach((edge) => {
      const src = edge.source();
      const tgt = edge.target();
      edge.toggleClass("dim", src.hasClass("dim") || tgt.hasClass("dim"));
    });
  });

  document.getElementById("filter-type").addEventListener("change", (e) => {
    const t = e.target.value;
    if (!t) {
      cy.elements().removeClass("dim");
      return;
    }
    cy.nodes().forEach((n) => {
      n.toggleClass("dim", n.data("type") !== t);
    });
    cy.edges().forEach((edge) => {
      edge.toggleClass("dim", edge.source().hasClass("dim") || edge.target().hasClass("dim"));
    });
  });

  function clearSelection() {
    cy.elements().unselect();
    document.getElementById("detail-empty").hidden = false;
    document.getElementById("detail-content").hidden = true;
  }

  function showDetail(conceptId) {
    const data = nodeIndex[conceptId];
    if (!data) return;
    if (window.cytoscape) {
      cy.elements().unselect();
      cy.getElementById(conceptId).select();
    }

    document.getElementById("detail-empty").hidden = true;
    const content = document.getElementById("detail-content");
    content.hidden = false;

    const chip = document.getElementById("detail-type");
    chip.textContent = typeLabels[data.type] || data.type;
    chip.style.background = data.color;

    document.getElementById("detail-title").textContent = data.label;
    document.getElementById("detail-id").textContent = conceptId;
    document.getElementById("detail-description").textContent = data.description || "—";

    const tagsEl = document.getElementById("detail-tags");
    tagsEl.innerHTML = "";
    if (data.tags && data.tags.length) {
      for (const t of data.tags) {
        const span = document.createElement("span");
        span.className = "tag";
        span.textContent = t;
        tagsEl.appendChild(span);
      }
    } else {
      tagsEl.textContent = "—";
    }

    const body = bundle.bodies[conceptId] || "";
    const bodyEl = document.getElementById("detail-body");
    bodyEl.innerHTML = body; // generated with MarkdownIt, raw HTML disabled
    rewriteInternalLinks(bodyEl, conceptId);

    const bl = backlinks[conceptId] || [];
    const blSection = document.getElementById("detail-backlinks");
    const blList = document.getElementById("backlinks-list");
    blList.innerHTML = "";
    if (bl.length) {
      blSection.hidden = false;
      for (const src of bl) {
        const li = document.createElement("li");
        const a = document.createElement("a");
        a.textContent = nodeIndex[src]?.label || src;
        a.dataset.target = src;
        a.addEventListener("click", () => showDetail(src));
        li.appendChild(a);
        const muted = document.createElement("span");
        muted.className = "muted";
        muted.textContent = ` (${src})`;
        li.appendChild(muted);
        blList.appendChild(li);
      }
    } else {
      blSection.hidden = true;
    }
  }

  function rewriteInternalLinks(root, conceptId) {
    root.querySelectorAll("a[href]").forEach((a) => {
      const href = a.getAttribute("href");
      if (/^https?:\/\//i.test(href)) {
        a.className = "external";
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        return;
      }
      a.removeAttribute("href");
      try {
        const url = new URL(href, "https://wiki.invalid/" + conceptId + ".md");
        if (url.hostname !== "wiki.invalid" || !url.pathname.endsWith(".md")) return;
        const target = decodeURIComponent(url.pathname.slice(1, -3));
        if (!nodeIndex[target]) return;
        a.className = "internal";
        a.href = "#";
        a.addEventListener("click", (e) => {
          e.preventDefault();
          showDetail(target);
        });
      } catch { /* Некорректный адрес остаётся текстом. */ }
    });
  }

  function initPanelResize(cyInstance) {
    const main = document.querySelector("main");
    const handle = document.getElementById("resize-handle");
    const detail = document.getElementById("detail");
    const STORAGE_KEY = "viz-detail-width";
    const MIN_WIDTH = 280;
    const MAX_RATIO = 0.75;

    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) main.style.setProperty("--detail-width", saved);

    handle.addEventListener("mousedown", (e) => {
      e.preventDefault();
      main.classList.add("resizing");
      handle.classList.add("active");
      const startX = e.clientX;
      const startWidth = detail.getBoundingClientRect().width;

      function onMove(ev) {
        const maxWidth = main.clientWidth * MAX_RATIO;
        const newWidth = Math.min(
          Math.max(startWidth + (startX - ev.clientX), MIN_WIDTH),
          maxWidth
        );
        main.style.setProperty("--detail-width", `${newWidth}px`);
        cyInstance.resize();
      }

      function onUp() {
        main.classList.remove("resizing");
        handle.classList.remove("active");
        localStorage.setItem(STORAGE_KEY, main.style.getPropertyValue("--detail-width"));
        document.removeEventListener("mousemove", onMove);
        document.removeEventListener("mouseup", onUp);
        cyInstance.resize();
      }

      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
    });
  }

  function initGraphToggle(cyInstance) {
    const main = document.querySelector("main");
    const btn = document.getElementById("toggle-graph");
    const STORAGE_KEY = "viz-graph-hidden";
    const DETAIL_WIDTH_KEY = "viz-detail-width";
    let savedDetailWidth = null;

    function setGraphHidden(hidden) {
      main.classList.toggle("graph-hidden", hidden);
      btn.textContent = hidden ? "Показать граф" : "Скрыть граф";
      btn.setAttribute("aria-pressed", String(hidden));
      localStorage.setItem(STORAGE_KEY, hidden ? "1" : "0");

      if (hidden) {
        savedDetailWidth = main.style.getPropertyValue("--detail-width");
        main.style.setProperty("--detail-width", "100%");
      } else {
        const restore = savedDetailWidth || localStorage.getItem(DETAIL_WIDTH_KEY);
        if (restore && restore !== "100%") {
          main.style.setProperty("--detail-width", restore);
        } else {
          main.style.removeProperty("--detail-width");
        }
        savedDetailWidth = null;
        requestAnimationFrame(() => cyInstance.resize());
      }
    }

    if (localStorage.getItem(STORAGE_KEY) === "1") {
      setGraphHidden(true);
    }

    btn.addEventListener("click", () => {
      setGraphHidden(main.classList.contains("graph-hidden") ? false : true);
    });
  }

  initPanelResize(cy);
  initGraphToggle(cy);

  const initial =
    bundle.nodes.find((n) => n.data.type === "Segment") ||
    bundle.nodes.find((n) => n.data.type === "ProjectDoc") ||
    bundle.nodes[0];
  if (initial) showDetail(initial.data.id);
})();
